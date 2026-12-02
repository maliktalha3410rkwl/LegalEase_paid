"""Subscription plan & daily quota enforcement for LegalEase PK.

Free plan ('free'):
- Up to 5 AI legal queries per day (AI Legal Assistant + Legal Chatbot)
- Up to 2 Contract Risk Analyzer scans per day

Paid plans ('pro', 'enterprise') and Admin users:
- Unlimited AI queries and Contract Risk Analyzer scans
"""

from datetime import datetime, timezone
from flask import request, session
from flask_login import current_user
from app.extensions import db
from app.models import AuditLog

FREE_DAILY_AI_LIMIT = 5
FREE_DAILY_ANALYZER_LIMIT = 2

AI_QUERY_ACTIONS = ('AI_ASSISTANT_QUERY', 'CHATBOT_QUERY')
ANALYZER_ACTION = 'ANALYZE_CONTRACT'

_GUEST_IP_QUOTA = {}


def is_unlimited_user(user=None) -> bool:
    u = user if user is not None else current_user
    if not u or not getattr(u, 'is_authenticated', False):
        return False
    return getattr(u, 'role', 'user') == 'admin' or getattr(u, 'plan', 'free') in ('pro', 'enterprise')


def get_user_plan_label(user=None) -> str:
    u = user if user is not None else current_user
    if not u or not getattr(u, 'is_authenticated', False):
        return 'free'
    if getattr(u, 'role', 'user') == 'admin':
        return 'enterprise'
    return getattr(u, 'plan', 'free') or 'free'


def _today_utc_start() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def _today_key() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%d')


def _guest_ip_key() -> tuple:
    ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or 'local').split(',')[0].strip()
    return (_today_key(), ip)


def _get_guest_counts() -> dict:
    today = _today_key()
    stored = session.get('free_quota')
    if not isinstance(stored, dict) or stored.get('date') != today:
        stored = {'date': today, 'ai_query': 0, 'contract_analyzer': 0}
        session['free_quota'] = stored
    ip_key = _guest_ip_key()
    ip_counts = _GUEST_IP_QUOTA.get(ip_key)
    if not isinstance(ip_counts, dict):
        ip_counts = {'ai_query': 0, 'contract_analyzer': 0}
        _GUEST_IP_QUOTA[ip_key] = ip_counts
    return {
        'date': today,
        'ai_query': max(int(stored.get('ai_query', 0)), int(ip_counts.get('ai_query', 0))),
        'contract_analyzer': max(int(stored.get('contract_analyzer', 0)), int(ip_counts.get('contract_analyzer', 0))),
    }


def get_quota_status(kind: str, user=None) -> dict:
    """Return quota status for 'ai_query' or 'contract_analyzer'."""
    limit = FREE_DAILY_AI_LIMIT if kind == 'ai_query' else FREE_DAILY_ANALYZER_LIMIT
    if is_unlimited_user(user):
        return {
            'allowed': True,
            'unlimited': True,
            'plan': get_user_plan_label(user),
            'limit': None,
            'used': 0,
            'remaining': None,
        }

    u = user if user is not None else current_user
    if u and getattr(u, 'is_authenticated', False):
        start = _today_utc_start().replace(tzinfo=None)
        query = AuditLog.query.filter(AuditLog.user_id == u.id, AuditLog.created_at >= start)
        if kind == 'ai_query':
            used = query.filter(AuditLog.action.in_(AI_QUERY_ACTIONS)).count()
        else:
            used = query.filter(AuditLog.action == ANALYZER_ACTION).count()
    else:
        counts = _get_guest_counts()
        used = int(counts.get(kind, 0))

    remaining = max(0, limit - used)
    return {
        'allowed': used < limit,
        'unlimited': False,
        'plan': 'free',
        'limit': limit,
        'used': used,
        'remaining': remaining,
    }


def record_quota_usage(kind: str, action_name: str, resource_type: str, details: str = '', user=None):
    """Record a completed AI query or contract scan for quota accounting."""
    u = user if user is not None else current_user
    if u and getattr(u, 'is_authenticated', False):
        try:
            log = AuditLog(
                user_id=u.id,
                action=action_name,
                resource_type=resource_type,
                details=details[:500] if details else None,
            )
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()
    else:
        counts = _get_guest_counts()
        next_val = int(counts.get(kind, 0)) + 1
        counts[kind] = next_val
        session['free_quota'] = counts
        session.modified = True
        ip_key = _guest_ip_key()
        ip_counts = _GUEST_IP_QUOTA.setdefault(ip_key, {'ai_query': 0, 'contract_analyzer': 0})
        ip_counts[kind] = next_val
