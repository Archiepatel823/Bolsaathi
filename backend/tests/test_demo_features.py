import asyncio
import pytest
from sqlalchemy import event, select
from google.genai import types
from app.core.exceptions import DomainError
from app.services.commerce import create_session, dispatch
from app.models.entities import Product, Review, Variant
from app.database.seed import seed
from app.voice.consent import VoiceConsent
from app.voice import tools


def basket(shop, count=1):
    product = shop('search_products', {'query':'Amul milk','size':'500 ml'})['products'][0]
    shop('add_to_cart', {'variant_id':product['variant_id'],'quantity':count})
    return product


def ready(shop):
    shop('set_delivery_details', {'billing_name':'Demo Customer','delivery_address':'12 Demo Street, Pune 411001'})
    shop('apply_coupon', {'code':'AUTO'})
    return shop('place_order')


def test_catalogue_options_reviews_and_idempotent_seed(shop):
    result=shop('search_products',{'query':'aata'})
    assert len(result['options'])==3
    assert all(len(o['variants'])==2 for o in result['options'])
    assert all(o['rating']['count']==3 and o['rating']['demo_count']==3 for o in result['options'])
    seed(shop.factory)
    with shop.factory() as db:
        assert len(db.scalars(select(Product)).all())==24
        assert len(db.scalars(select(Variant)).all())==48
        assert len(db.scalars(select(Review)).all())==72
    p=basket(shop)
    result=shop('submit_review',{'product_id':p['id'],'stars':1,'comment':'My test review'})
    assert result['rating']['count']==4
    result=shop('submit_review',{'product_id':p['id'],'stars':5,'comment':'Updated review'})
    assert result['rating']['count']==4
    assert len([r for r in result['reviews'] if r['mine']])==1
    with pytest.raises(DomainError):shop('submit_review',{'product_id':p['id'],'stars':6})


def test_checkout_missing_fields_fees_and_best_coupon(shop):
    basket(shop,10)
    assert shop('place_order')['checkout_required']
    proposal=ready(shop);quote=proposal['summary']
    assert quote['subtotal']==29000 and quote['shipping']==4000
    assert quote['coupon_code']=='FREESHIP' and quote['discount']==4000 and quote['total']==29000
    assert quote['items'][0]['line_total']==29000 and quote['items'][0]['description']
    with pytest.raises(DomainError):shop('apply_coupon',{'code':'BASKET10'})
    order=shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    assert order['total']==29000 and order['payment_method']=='cash_on_delivery'
    assert order['billing_name']=='Demo Customer'


def test_quote_invalid_after_address_or_coupon_change(shop):
    basket(shop);proposal=ready(shop)
    shop('set_delivery_details',{'billing_name':'Another Name','delivery_address':'Another address, Pune 411001'})
    with pytest.raises(DomainError):shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    proposal=shop('place_order');shop('apply_coupon',{'code':'NONE'})
    with pytest.raises(DomainError):shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)


def test_stages_and_support_access_control(shop):
    basket(shop);proposal=ready(shop)
    order=shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    assert len(order['timeline']['events'])==1
    for stage in ('packed','dispatched','out_for_delivery','delivered'):
        with pytest.raises(DomainError):shop('advance_order_stage',{'order_id':order['id']})
        result=shop('advance_order_stage',{'order_id':order['id']},trusted=True)
        assert result['status']==stage
    assert len(result['timeline']['events'])==5
    with pytest.raises(DomainError):shop('advance_order_stage',{'order_id':order['id']},trusted=True)
    ticket=shop('file_complaint',{'category':'product','description':'The milk packet was damaged.','order_id':order['id']},key='complaint-1')
    duplicate=shop('file_complaint',{'category':'product','description':'The milk packet was damaged.','order_id':order['id']},key='complaint-1')
    assert ticket['id']==duplicate['id']
    other=create_session(shop.factory)['token']
    with pytest.raises(DomainError):dispatch(other,'get_complaint_status',{'ticket_id':ticket['id']},factory=shop.factory)
    with pytest.raises(DomainError):shop('resolve_complaint',{'ticket_id':ticket['id'],'status':'resolved','resolution':'Demo replacement approved.'})
    shop('resolve_complaint',{'ticket_id':ticket['id'],'status':'investigating'},trusted=True)
    resolved=shop('resolve_complaint',{'ticket_id':ticket['id'],'status':'resolved','resolution':'Demo replacement approved. No actual shipment.'},trusted=True)
    assert resolved['status']=='resolved'
    assert shop('get_complaint_status',{'ticket_id':ticket['id']})==resolved


@pytest.mark.parametrize('phrase',['confirm order','order confirm kardo','order confirm kar do','ऑर्डर कन्फर्म कर दो'])
def test_voice_confirmation_requires_new_explicit_input(shop,monkeypatch,phrase):
    basket(shop);proposal=ready(shop);cid=proposal['confirmation_id']
    monkeypatch.setattr(tools,'dispatch',lambda token,name,args,call_id,trusted=False:shop(name,args,call_id,trusted))
    call=types.FunctionCall(id='voice-confirm',name='confirm_order',args={'confirmation_id':cid})
    consent=VoiceConsent();consent.observe(phrase);consent.propose(cid)
    assert not asyncio.run(tools.execute_tool(shop.token,call,consent))['ok']
    consent.reviewed(cid);consent.observe('yes maybe')
    assert not asyncio.run(tools.execute_tool(shop.token,call,consent))['ok']
    consent.reviewed(cid);consent.observe(phrase)
    result=asyncio.run(tools.execute_tool(shop.token,call,consent))
    assert result['ok'] and result['data']['status']=='confirmed'
    assert consent.pending is None


def test_catalogue_query_count_is_bounded(shop):
    statements=[]
    def record(conn,cursor,statement,params,context,many): statements.append(statement)
    event.listen(shop.engine,'before_cursor_execute',record)
    try: assert len(shop('search_products')['products'])==48
    finally:event.remove(shop.engine,'before_cursor_execute',record)
    assert len(statements)<=5  # Independent of product/variant/review count.
