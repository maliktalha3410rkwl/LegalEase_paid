from flask import Blueprint, render_template, request, flash, g
from flask_login import current_user

from app.extensions import db
from app.models import AuditLog
from app.services.ai_service import ai_service
from app.services.contract_analyzer_service import (
    ContractExtractionError,
    extract_contract_text,
)
from app.services.legal_source_service import OFFICIAL_SOURCES
from app.services.plan_service import get_quota_status, record_quota_usage

analyzer_bp = Blueprint('analyzer', __name__)

CONTRACT_TYPES = [
    ('general', 'General Contract / Agreement'),
    ('tenancy', 'Rental & Tenancy Agreement'),
    ('employment', 'Employment / Offer Contract'),
    ('contracts', 'NDA / Commercial / Freelance Agreement'),
    ('formalities', 'Affidavit / Power of Attorney / Notice'),
]

JURISDICTIONS = [
    ('Pakistan Federal', 'Pakistan Federal (All Provinces)'),
    ('Punjab', 'Punjab (Lahore, Rawalpindi, Faisalabad, etc.)'),
    ('Sindh', 'Sindh (Karachi, Hyderabad, Sukkur, etc.)'),
    ('Khyber Pakhtunkhwa', 'Khyber Pakhtunkhwa (Peshawar, Abbottabad, etc.)'),
    ('Balochistan', 'Balochistan (Quetta, Gwadar, etc.)'),
    ('Islamabad Capital Territory', 'Islamabad Capital Territory (ICT)'),
]


@analyzer_bp.route('/', methods=['GET', 'POST'])
def index():
    """Upload a PDF/DOCX/TXT contract or paste text for AI summary and risk analysis."""
    result = None
    extraction_meta = None
    contract_text_input = ''
    focus_question = ''
    contract_type = 'general'
    jurisdiction = 'Pakistan Federal'
    lang = getattr(g, 'lang', 'en')
    extraction_error = None
    quota_limit_reached = False
    quota = get_quota_status('contract_analyzer')

    if request.method == 'POST':
        contract_type = request.form.get('contract_type', 'general')
        jurisdiction = request.form.get('jurisdiction', 'Pakistan Federal')
        lang = request.form.get('language', getattr(g, 'lang', 'en'))
        focus_question = request.form.get('focus_question', '').strip()[:500]
        contract_text_input = request.form.get('contract_text', '')
        uploaded_file = request.files.get('contract_file')

        if not quota['allowed']:
            quota_limit_reached = True
            extraction_error = 'Free plan daily limit reached (2/2 contract scans today). Upgrade to Pro for unlimited scans.'
            flash(extraction_error, 'warning')
        else:
            try:
                extraction_meta = extract_contract_text(uploaded_file, contract_text_input)
                result = ai_service.analyze_contract(
                    contract_text=extraction_meta['text'],
                    contract_type=contract_type,
                    jurisdiction=jurisdiction,
                    language=lang,
                    focus_question=focus_question,
                )

                if result and result.get('success'):
                    record_quota_usage(
                        'contract_analyzer',
                        'ANALYZE_CONTRACT',
                        'ContractAnalyzer',
                        f"Analyzed {extraction_meta['file_type']} ({extraction_meta['char_count']} chars) in {lang}",
                    )
                    quota = get_quota_status('contract_analyzer')
            except ContractExtractionError as exc:
                extraction_error = str(exc)
                flash(extraction_error, 'warning')

    return render_template(
        'analyzer/index.html',
        result=result,
        extraction_meta=extraction_meta,
        extraction_error=extraction_error,
        contract_text=contract_text_input,
        focus_question=focus_question,
        selected_type=contract_type,
        selected_jurisdiction=jurisdiction,
        selected_lang=lang,
        contract_types=CONTRACT_TYPES,
        jurisdictions=JURISDICTIONS,
        official_sources=OFFICIAL_SOURCES,
        quota=quota,
        quota_limit_reached=quota_limit_reached,
    )
