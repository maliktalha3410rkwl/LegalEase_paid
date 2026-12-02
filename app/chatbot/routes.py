from datetime import datetime, timezone
from flask import Blueprint, render_template, request, jsonify, abort, g
from flask_login import current_user, login_required
from app.extensions import db
from app.models import ChatConversation, ChatMessage
from app.services.ai_service import ai_service
from app.services.plan_service import get_quota_status, record_quota_usage

chatbot_bp = Blueprint('chatbot', __name__)


@chatbot_bp.route('/')
def index():
    conv_id = request.args.get('c', type=int)
    active_conv = None
    past_conversations = []

    if current_user.is_authenticated:
        past_conversations = ChatConversation.query.filter_by(
            user_id=current_user.id
        ).order_by(ChatConversation.updated_at.desc()).all()

        if conv_id:
            active_conv = ChatConversation.query.filter_by(
                id=conv_id,
                user_id=current_user.id
            ).first()

    return render_template(
        'chatbot/index.html',
        active_conv=active_conv,
        past_conversations=past_conversations
    )


@chatbot_bp.route('/new', methods=['POST'])
@login_required
def new_conversation():
    lang = getattr(g, 'lang', 'en')
    title = "New Legal Consultation" if lang == 'en' else "نئی قانونی گفتگو"
    
    conv = ChatConversation(
        user_id=current_user.id,
        title=title,
        language=lang
    )
    db.session.add(conv)
    db.session.commit()

    return jsonify({
        'success': True,
        'conversation_id': conv.id,
        'title': conv.title
    })


@chatbot_bp.route('/message', methods=['POST'])
def send_message():
    data = request.get_json() or {}
    message_text = data.get('message', '').strip()
    conv_id = data.get('conversation_id')
    language = data.get('language', getattr(g, 'lang', 'en'))

    if not message_text:
        return jsonify({'error': 'Message content cannot be empty.'}), 400

    if len(message_text) > 4000:
        return jsonify({'error': 'Message exceeds permissible length limit of 4000 characters.'}), 400

    quota = get_quota_status('ai_query')
    if not quota['allowed']:
        return jsonify({
            'success': False,
            'limit_reached': True,
            'upgrade_url': '/pricing',
            'error': 'Free plan daily limit reached (5/5 AI queries today). Upgrade to Pro for unlimited access.',
            'quota': quota,
        }), 429

    conv = None
    history = []

    # If logged in, manage persistent conversation
    if current_user.is_authenticated:
        if conv_id:
            conv = ChatConversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
        
        if not conv:
            # Auto-create conversation
            title = message_text[:35] + ('...' if len(message_text) > 35 else '')
            conv = ChatConversation(user_id=current_user.id, title=title, language=language)
            db.session.add(conv)
            db.session.commit()

        # Load existing messages for context
        prior_msgs = ChatMessage.query.filter_by(conversation_id=conv.id).order_by(ChatMessage.created_at.asc()).all()
        for m in prior_msgs:
            history.append({'role': m.role, 'content': m.content})

        # Save user message
        user_msg = ChatMessage(conversation_id=conv.id, role='user', content=message_text)
        db.session.add(user_msg)
        db.session.commit()

    history.append({'role': 'user', 'content': message_text})

    # Call AI service
    ai_resp = ai_service.generate_chat_reply(history, language=language)
    if not ai_resp.get('success'):
        return jsonify({
            'success': False,
            'error': ai_resp.get('error', 'The AI service encountered an error while processing your message.')
        }), 502

    reply_text = ai_resp.get('reply', '')

    # Save assistant message
    if current_user.is_authenticated and conv:
        asst_msg = ChatMessage(conversation_id=conv.id, role='assistant', content=reply_text)
        conv.updated_at = datetime.now(timezone.utc)
        db.session.add(asst_msg)
        db.session.commit()

    record_quota_usage('ai_query', 'CHATBOT_QUERY', 'Chatbot', f"len={len(message_text)}")
    updated_quota = get_quota_status('ai_query')

    return jsonify({
        'success': True,
        'reply': reply_text,
        'provider': ai_resp.get('provider', 'LegalEase PK'),
        'conversation_id': conv.id if conv else None,
        'timestamp': datetime.now().strftime('%I:%M %p'),
        'quota': updated_quota,
    })


@chatbot_bp.route('/delete/<int:conv_id>', methods=['POST'])
@login_required
def delete_conversation(conv_id):
    conv = ChatConversation.query.filter_by(id=conv_id, user_id=current_user.id).first_or_404()
    db.session.delete(conv)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Conversation deleted successfully.'})
