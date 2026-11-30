from concurrent.futures import ThreadPoolExecutor
import pytest
from sqlalchemy import select, update
from app.core.exceptions import DomainError
from app.models.entities import Inventory, Order, Confirmation
from app.services.commerce import dispatch, create_session
from app.utils.unit_normalizer import normalize_size


@pytest.mark.parametrize('expression,expected', [('aadha litre',(500,'ml')),('half litre',(500,'ml')),('500 ml',(500,'ml')),('ek litre',(1000,'ml')),('one litre',(1000,'ml')),('quarter kg',(250,'g')),('aadha kilo',(500,'g')),('half kg',(500,'g')),('one kilo',(1000,'g')),('आधा लीटर',(500,'ml'))])
def test_units(expression,expected): assert normalize_size(expression)==expected


def milk(shop): return shop('search_products', {'query':'Amul milk','size':'aadha litre'})['products'][0]
def add_milk(shop, quantity=2):
    p = milk(shop)
    shop('add_to_cart', {'variant_id':p['variant_id'],'quantity':quantity})
    return p
def prepare(shop):
    shop('set_delivery_details', {'billing_name':'Demo Customer', 'delivery_address':'12 Demo Street, Pune 411001'})
    shop('apply_coupon', {'code':'NONE'})

def checkout(shop):
    prepare(shop)
    proposal = shop('place_order')
    return shop('confirm_action', {'confirmation_id':proposal['confirmation_id']}, trusted=True)


def test_search_and_variant_matching(shop):
    assert len(shop('search_products')['products'])==48
    assert milk(shop)['price']==2900
    assert milk(shop)['size']=='500 ml'
    assert shop('search_products', {'query':'atta','cheapest':True})['products'][0]['brand']=='Fortune'
    assert len(shop('search_products', {'query':'milk','size':'1 litre'})['products']) == 3


def test_cart_and_validation(shop):
    p=add_milk(shop)
    assert shop('get_cart')['total']==5800
    shop('update_cart',{'variant_id':p['variant_id'],'quantity':3})
    assert shop('get_cart')['total']==8700
    for quantity in [0,-1,100,1.5,'2',True]:
        with pytest.raises(DomainError): shop('add_to_cart',{'variant_id':p['variant_id'],'quantity':quantity})
    with pytest.raises(DomainError): shop('add_to_cart',{'variant_id':p['variant_id'],'quantity':49})
    shop('remove_from_cart',{'variant_id':p['variant_id']})
    assert not shop('get_cart')['items']
    with pytest.raises(DomainError): shop('place_order')


def test_confirmation_idempotency_and_cancel(shop):
    p=add_milk(shop)
    prepare(shop); proposal=shop('place_order')
    assert not shop('get_order_history')['orders']
    with pytest.raises(DomainError): shop('confirm_action',{'confirmation_id':proposal['confirmation_id']})
    args={'confirmation_id':proposal['confirmation_id']}
    order=shop('confirm_action',args,trusted=True)
    assert shop('confirm_action',args,trusted=True)==order
    assert order['total']==9800
    assert milk(shop)['stock']==48
    cancel=shop('cancel_order',{'order_id':order['id']})
    assert shop('track_order',{'order_id':order['id']})['status']=='confirmed'
    shop('confirm_action',{'confirmation_id':cancel['confirmation_id']},trusted=True)
    assert milk(shop)['stock']==50
    with pytest.raises(DomainError): shop('cancel_order',{'order_id':order['id']})


def test_stale_cart_and_session_isolation(shop):
    p=add_milk(shop)
    prepare(shop); proposal=shop('place_order')
    other=create_session(shop.factory)['token']
    with pytest.raises(DomainError): dispatch(other,'confirm_action',{'confirmation_id':proposal['confirmation_id']},factory=shop.factory,trusted=True)
    shop('add_to_cart',{'variant_id':p['variant_id'],'quantity':1})
    with pytest.raises(DomainError): shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    assert not shop('get_order_history')['orders']


def test_return_workflow(shop):
    add_milk(shop); order=checkout(shop)
    args={'order_id':order['id'],'reason':'Damaged package'}
    with pytest.raises(DomainError): shop('request_return',args)
    shop('simulate_delivery',{'order_id':order['id']},trusted=True)
    proposal=shop('request_return',args)
    result=shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    assert result['status']=='requested' and result['actual_refund'] is False
    assert shop('get_return_status',{'order_id':order['id']})==result
    with pytest.raises(DomainError): shop('request_return',args)


def test_replayed_tools_and_concurrent_confirm(shop):
    p=milk(shop); args={'variant_id':p['variant_id'],'quantity':1}
    assert shop('add_to_cart',args,'call-1')==shop('add_to_cart',args,'call-1')
    assert shop('get_cart')['items'][0]['quantity']==1
    with pytest.raises(DomainError): shop('add_to_cart',{**args,'quantity':2},'call-1')
    prepare(shop); proposal=shop('place_order')
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True),range(2)))
    assert results[0]==results[1]
    assert len(shop('get_order_history')['orders'])==1


def test_persistence_and_snapshot(shop):
    p=add_milk(shop); order=checkout(shop)
    shop.engine.dispose()
    assert shop('track_order',{'order_id':order['id']})==order
    with shop.factory.begin() as db:
        from app.models.entities import Product, Variant
        db.get(Product,p['id']).name='Changed name'
        db.get(Variant,p['variant_id']).price=9999
    assert shop('track_order',{'order_id':order['id']})['items'][0]['name']=='Amul Milk'
    assert shop('track_order',{'order_id':order['id']})['total']==9800


def test_transaction_rolls_back_insufficient_stock(shop):
    p=add_milk(shop)
    with shop.factory.begin() as db:
        db.execute(update(Inventory).where(Inventory.variant_id==p['variant_id']).values(available_quantity=1))
    prepare(shop); proposal=shop('place_order')
    with pytest.raises(DomainError): shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
    assert shop('get_cart')['items'][0]['quantity']==2
    assert not shop('get_order_history')['orders']


def test_errors_and_expiry(shop):
    from datetime import timedelta
    from app.models.entities import now
    with pytest.raises(DomainError): shop('get_product_details',{'product_id':'missing'})
    with pytest.raises(DomainError): shop('track_order',{'order_id':'missing'})
    with pytest.raises(DomainError): shop('get_cart',{'sql':'DELETE'})
    with pytest.raises(DomainError): normalize_size('do aadha litre')
    add_milk(shop); prepare(shop); proposal=shop('place_order')
    with shop.factory.begin() as db: db.get(Confirmation,proposal['confirmation_id']).expires_at=now()-timedelta(seconds=1)
    with pytest.raises(DomainError): shop('confirm_action',{'confirmation_id':proposal['confirmation_id']},trusted=True)
