def test_home_shows_plans_and_customizations(client):
    resp = client.get('/')
    assert resp.status_code == 200
    assert b'Get Started' in resp.data
    assert b'Full Vector RAG' in resp.data
    assert b'PDF / Image Contract Analyzer' in resp.data
    assert b'AI-Assisted Custom Clause Drafting + Streaming' in resp.data
    assert b'Production Hardening' in resp.data


def test_about_shows_customizations(client):
    resp = client.get('/about')
    assert resp.status_code == 200
    assert b'Full Vector RAG' in resp.data
    assert b'Production Hardening' in resp.data


def test_pricing_get_and_demo_checkout(client):
    get_resp = client.get('/pricing')
    assert get_resp.status_code == 200
    assert b'PKR 1,500' in get_resp.data

    post_resp = client.post('/pricing', data={
        'plan_id': 'pro',
        'payment_method': 'jazzcash',
        'full_name': 'Tariq Mehmood',
        'account_ref': '03001234567',
    })
    assert post_resp.status_code == 200
    assert b'LEPK-PRO-2026' in post_resp.data
    assert b'JAZZCASH' in post_resp.data


def test_free_plan_limits_and_paid_upgrade(auth_client, app):
    from app.models import User

    # Free user: 2 contract analyzer scans allowed, 3rd blocked
    sample_contract = 'This Rental Agreement is made between Landlord and Tenant for PKR 50,000 monthly rent.'
    for _ in range(2):
        r = auth_client.post('/analyzer/', data={'contract_text': sample_contract, 'language': 'en'})
        assert r.status_code == 200
        assert b'1 / 2' in r.data or b'0 / 2' in r.data

    r3 = auth_client.post('/analyzer/', data={'contract_text': sample_contract, 'language': 'en'})
    assert r3.status_code == 200
    assert b'Free plan daily limit reached (2/2 contract scans today)' in r3.data

    # Free user: 5 chatbot/AI queries allowed, 6th returns 429
    for _ in range(5):
        c_resp = auth_client.post('/chatbot/message', json={'message': 'What is tenancy notice?', 'language': 'en'})
        assert c_resp.status_code == 200

    c6 = auth_client.post('/chatbot/message', json={'message': 'One more query', 'language': 'en'})
    assert c6.status_code == 429
    assert c6.json['limit_reached'] is True

    # Upgrade to Pro via /pricing checkout
    up_resp = auth_client.post('/pricing', data={
        'plan_id': 'pro',
        'payment_method': 'easypaisa',
        'full_name': 'Tariq Mehmood',
        'account_ref': '03001234567',
    })
    assert up_resp.status_code == 200

    with app.app_context():
        user = User.query.filter_by(email='user@legalease.pk').first()
        assert user.plan == 'pro'

    # Now analyzer and chatbot are unlimited
    r_pro = auth_client.post('/analyzer/', data={'contract_text': sample_contract, 'language': 'en'})
    assert r_pro.status_code == 200
    assert b'Unlimited Scans' in r_pro.data

    c_pro = auth_client.post('/chatbot/message', json={'message': 'Unlimited query check', 'language': 'en'})
    assert c_pro.status_code == 200
    assert c_pro.json['success'] is True


def test_admin_has_unlimited_quota(admin_client):
    resp = admin_client.get('/analyzer/')
    assert resp.status_code == 200
    assert b'Unlimited Scans' in resp.data


def test_guest_analyzer_limit_enforced_across_sessions(client, app):
    from app.services.plan_service import _GUEST_IP_QUOTA
    _GUEST_IP_QUOTA.clear()

    sample_contract = 'This Rental Agreement is made between Landlord and Tenant for PKR 50,000 monthly rent.'
    for _ in range(2):
        r = client.post('/analyzer/', data={'contract_text': sample_contract, 'language': 'en'})
        assert r.status_code == 200

    # Even with a brand-new test client (no cookies), IP quota blocks the 3rd scan
    fresh_client = app.test_client()
    r3 = fresh_client.post('/analyzer/', data={'contract_text': sample_contract, 'language': 'en'})
    assert r3.status_code == 200
    assert b'Daily Free Limit Reached (2/2)' in r3.data
