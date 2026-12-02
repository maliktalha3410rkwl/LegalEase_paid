from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import current_user
from app.extensions import db
from app.services.document_service import DOCUMENT_TYPES

main_bp = Blueprint('main', __name__)

PLANS = [
    {
        'id': 'free',
        'name': 'Citizen Free',
        'name_ur': 'شہری مفت پلان',
        'price': 'PKR 0',
        'period': '/ month',
        'badge': 'Starter',
        'featured': False,
        'description': 'Essential Pakistani legal templates and local statutory reference.',
        'features': [
            '12+ standard English & Urdu templates',
            'Local Pakistani statutory knowledge base',
            'Up to 5 AI legal queries per day',
            'Contract Risk Analyzer (2 scans / day)',
            'Markdown & basic draft preview',
        ],
    },
    {
        'id': 'pro',
        'name': 'Pro & Freelancer',
        'name_ur': 'پرو اور فری لانسر',
        'price': 'PKR 1,500',
        'period': '/ month',
        'badge': 'Most Popular',
        'featured': True,
        'description': 'Full AI legal assistant, unlimited contract analysis, and PDF/Word exports.',
        'features': [
            'Unlimited Groq AI Legal Assistant & Chatbot',
            'Unlimited PDF / DOCX / Text Contract Risk Analyzer',
            'Formatted PDF & Word (.docx) Urdu/English exports',
            'Voice Assistant & saved document library',
        ],
    },
    {
        'id': 'enterprise',
        'name': 'Law Firm & Business',
        'name_ur': 'لاء فرم اور بزنس',
        'price': 'PKR 5,500',
        'period': '/ month',
        'badge': 'Teams',
        'featured': False,
        'description': 'Built for chambers, startups, and corporate compliance teams.',
        'features': [
            'Everything in Pro & Freelancer',
            'Custom firm templates & admin controls',
            'Priority AI inference & bulk contract checks',
            'Dedicated audit logs & team role management',
        ],
    },
]

CUSTOMIZATIONS = [
    {
        'number': '01',
        'icon': 'bi-diagram-3',
        'title': 'Full Vector RAG',
        'summary': 'Currently using lightweight statutory keyword grounding; next we will index the complete Pakistan Code and Supreme Court judgments using ChromaDB / FAISS + Embeddings.',
    },
    {
        'number': '02',
        'icon': 'bi-file-earmark-pdf',
        'title': 'PDF / Image Contract Analyzer',
        'summary': 'Live PDF, DOCX, and text contract risk scanning; next we will add OCR for scanned Urdu/English stamp-paper images to flag risky clauses automatically.',
    },
    {
        'number': '03',
        'icon': 'bi-magic',
        'title': 'AI-Assisted Custom Clause Drafting + Streaming',
        'summary': 'Alongside standardized templates, we will add AI-generated custom clauses tailored to case facts with ChatGPT-style token streaming.',
    },
    {
        'number': '04',
        'icon': 'bi-shield-lock',
        'title': 'Production Hardening',
        'summary': 'API rate limiting, bundled Urdu TTF fonts for Linux PDF export, and Whisper-based Urdu voice recognition for production scale.',
    },
]


@main_bp.route('/')
def index():
    return render_template(
        'index.html',
        doc_types=DOCUMENT_TYPES,
        plans=PLANS,
        customizations=CUSTOMIZATIONS,
    )


@main_bp.route('/about')
def about():
    return render_template('about.html', customizations=CUSTOMIZATIONS)


@main_bp.route('/pricing', methods=['GET', 'POST'])
def pricing():
    receipt = None
    selected_plan = request.args.get('plan', 'pro')

    if request.method == 'POST':
        plan_id = request.form.get('plan_id', 'pro').strip()
        payment_method = request.form.get('payment_method', 'jazzcash').strip()
        full_name = request.form.get('full_name', '').strip()
        account_ref = request.form.get('account_ref', '').strip()

        plan_obj = next((p for p in PLANS if p['id'] == plan_id), None)
        if not plan_obj:
            flash('Selected plan was not found.', 'warning')
        elif plan_obj['id'] == 'free':
            return redirect(url_for('auth.register'))
        elif not full_name or not account_ref:
            flash('Please enter your full name and mobile/card reference to continue.', 'warning')
            selected_plan = plan_id
        else:
            if current_user.is_authenticated:
                current_user.plan = plan_obj['id']
                db.session.commit()
            receipt = {
                'plan': plan_obj,
                'payment_method': payment_method.upper(),
                'full_name': full_name,
                'account_ref': account_ref[-4:].rjust(len(account_ref), '*'),
                'reference_id': f"LEPK-{plan_id.upper()}-2026",
            }
            flash(f"Plan upgraded to {plan_obj['name']} ({plan_obj['price']}).", 'success')

    return render_template(
        'pricing.html',
        plans=PLANS,
        selected_plan=selected_plan,
        receipt=receipt,
    )


@main_bp.route('/terms')
def terms():
    return render_template('terms.html')


@main_bp.route('/privacy')
def privacy():
    return render_template('privacy.html')


@main_bp.route('/disclaimer')
def disclaimer():
    return render_template('legal_disclaimer.html')


@main_bp.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        if name and email and message:
            flash('Thank you for contacting LegalEase PK. Our support team has received your message.', 'success')
            return redirect(url_for('main.contact'))
        else:
            flash('Please fill in all required fields.', 'warning')
    return render_template('contact.html')
