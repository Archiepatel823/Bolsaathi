import pytest
from app.core.exceptions import DomainError
from app.voice.gemini_client import config
from app.services.comparison import compare_products
from test_demo_features import basket, ready
from app.voice.consent import VoiceConsent


@pytest.mark.parametrize('phrase', ['ઓર્ડર કન્ફર્મ કરો', 'ऑर्डर कन्फर्म करा'])
def test_local_confirmation_only_after_review(phrase):
    consent = VoiceConsent()
    consent.propose('quote')
    consent.observe(phrase)
    assert not consent.authorized('quote')
    consent.reviewed('quote')
    consent.observe(phrase)
    assert consent.authorized('quote')
    assert not consent.authorized('other')


def test_saved_address_requires_new_order_agreement(shop):
    basket(shop)
    proposal = ready(shop)
    shop('confirm_action', {'confirmation_id': proposal['confirmation_id']}, trusted=True)
    basket(shop)
    quote = shop('get_checkout_summary')
    assert quote['delivery_confirmation_required']
    assert 'delivery_confirmation' in quote['missing_fields']
    assert shop('apply_coupon', {'code': 'AUTO'})['ready'] is False
    assert shop('place_order')['checkout_required']
    assert shop('reuse_saved_delivery')['ready']
    proposal = shop('place_order')
    shop('set_delivery_details', {'billing_name': 'New Customer', 'delivery_address': '20 New Street, Mumbai 400001'})
    with pytest.raises(DomainError):
        shop('confirm_action', {'confirmation_id': proposal['confirmation_id']}, trusted=True)
    proposal = shop('place_order')
    order = shop('confirm_action', {'confirmation_id': proposal['confirmation_id']}, trusted=True)
    assert order['billing_name'] == 'New Customer'


def test_language_persistence_and_intentional_switch(shop):
    assert shop('set_response_language', {'language': 'Gujarati'})['language'] == 'Gujarati'
    assert shop('set_response_language', {'language': 'Hindi'})['change_applied'] is False
    assert shop('get_language_preference')['language'] == 'Gujarati'
    assert 'Response language: Gujarati' in config(language='Gujarati').system_instruction
    assert shop('set_response_language', {'language': 'Marathi', 'user_requested_change': True})['language'] == 'Marathi'
    assert shop('set_response_language', {'language': 'Nimadi', 'user_requested_change': True})['provider_listed'] is False
    with pytest.raises(DomainError): shop('set_response_language', {'language': 'invented'})


def test_comparison_uses_same_pack_reviews_and_stock(shop):
    result = shop('search_products', {'query': 'aata'})
    assert len(result['comparisons']) == 2
    for group in result['comparisons']:
        assert len(group['options']) == 3
        assert all(o['price'] > 0 and o['rating']['count'] == 3 for o in group['options'])
        assert group['requires_user_choice']
    products = result['products'][:]
    for p in products:
        p['rating'] = {'average': 4.5, 'count': 10}
        p['price'] = 10000
    cheapest = products[0]
    cheapest['price'] = 100
    group = next(g for g in compare_products(products) if g['pack_size'] == cheapest['size'])
    assert group['recommended_variant_id'] == cheapest['variant_id']
    cheapest['stock'] = 0
    group = next(g for g in compare_products(products) if g['pack_size'] == cheapest['size'])
    assert group['recommended_variant_id'] != cheapest['variant_id']
