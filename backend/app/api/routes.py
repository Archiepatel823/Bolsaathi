from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from app.core.exceptions import DomainError
from app.schemas.tools import Quantity, Empty, ReturnRequest, Confirm, DeliveryDetails, CouponChoice, ReviewInput, Complaint, ResolveTicket
from app.services.commerce import create_session, dispatch

router = APIRouter(prefix='/api/v1')


def credential(authorization: str = Header(default='')):
    if not authorization.startswith('Bearer ') or len(authorization) > 256: raise DomainError('Shopping session required.', 401)
    return authorization[7:]


def request_key(idempotency_key: str | None = Header(default=None, max_length=100)):
    return idempotency_key


@router.post('/sessions', status_code=201)
def session(): return {'data': create_session()}


def run(token, operation, args=None, key=None, trusted=False):
    return {'data': dispatch(token, operation, args or {}, key, trusted=trusted)}


@router.get('/products')
def products(q: str = '', size: str | None = None, cheapest: bool = False, token=Depends(credential)):
    return run(token, 'search_products', {'query': q, 'size': size, 'cheapest': cheapest})


@router.get('/products/{product_id}')
def product(product_id: str, token=Depends(credential)): return run(token, 'get_product_details', {'product_id': product_id})


@router.get('/cart')
def cart(token=Depends(credential)): return run(token, 'get_cart')


@router.post('/cart/items')
def add(body: Quantity, token=Depends(credential), key=Depends(request_key)): return run(token, 'add_to_cart', body.model_dump(), key)


class PackCount(Empty):
    quantity: int = Field(ge=1, le=99)


@router.patch('/cart/items/{variant_id}')
def update(variant_id: str, body: PackCount, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'update_cart', {'variant_id': variant_id, 'quantity': body.quantity}, key)


@router.delete('/cart/items/{variant_id}')
def remove(variant_id: str, token=Depends(credential), key=Depends(request_key)): return run(token, 'remove_from_cart', {'variant_id': variant_id}, key)


@router.delete('/cart')
def clear(token=Depends(credential), key=Depends(request_key)): return run(token, 'clear_cart', key=key)


@router.get('/orders')
def orders(token=Depends(credential)): return run(token, 'get_order_history')


@router.post('/orders', status_code=202)
def place(token=Depends(credential), key=Depends(request_key)): return run(token, 'place_order', key=key)


@router.get('/orders/{order_id}')
def track(order_id: str, token=Depends(credential)): return run(token, 'track_order', {'order_id': order_id})


@router.post('/orders/{order_id}/cancel', status_code=202)
def cancel(order_id: str, token=Depends(credential), key=Depends(request_key)): return run(token, 'cancel_order', {'order_id': order_id}, key)


class Reason(Empty):
    reason: str = Field(min_length=3, max_length=500)


@router.post('/orders/{order_id}/returns', status_code=202)
def returns(order_id: str, body: Reason, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'request_return', {'order_id': order_id, 'reason': body.reason}, key)


@router.get('/orders/{order_id}/returns')
def return_status(order_id: str, token=Depends(credential)): return run(token, 'get_return_status', {'order_id': order_id})


@router.post('/orders/{order_id}/simulate-delivery')
def deliver(order_id: str, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'simulate_delivery', {'order_id': order_id}, key, trusted=True)


@router.post('/confirmations')
def confirm(body: Confirm, token=Depends(credential)):
    return run(token, 'confirm_action', body.model_dump(), trusted=True)


@router.get('/checkout')
def checkout(token=Depends(credential)): return run(token, 'get_checkout_summary')


@router.put('/checkout/delivery')
def delivery_details(body: DeliveryDetails, token=Depends(credential)):
    return run(token, 'set_delivery_details', body.model_dump())


@router.get('/checkout/coupons')
def coupons(token=Depends(credential)): return run(token, 'get_eligible_coupons')


@router.put('/checkout/coupon')
def coupon(body: CouponChoice, token=Depends(credential)):
    return run(token, 'apply_coupon', body.model_dump())


@router.get('/products/{product_id}/reviews')
def reviews(product_id: str, token=Depends(credential)):
    return run(token, 'get_product_reviews', {'product_id': product_id})


class Rating(Empty):
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default='', max_length=1000)


@router.put('/products/{product_id}/reviews')
def review(product_id: str, body: Rating, token=Depends(credential)):
    return run(token, 'submit_review', {'product_id': product_id, **body.model_dump()})


@router.post('/orders/{order_id}/advance-stage')
def advance(order_id: str, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'advance_order_stage', {'order_id': order_id}, key, trusted=True)


@router.get('/support/tickets')
def tickets(token=Depends(credential)): return run(token, 'get_support_tickets')


@router.post('/support/tickets', status_code=201)
def file_ticket(body: Complaint, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'file_complaint', body.model_dump(), key)


@router.get('/support/tickets/{ticket_id}')
def ticket(ticket_id: str, token=Depends(credential)):
    return run(token, 'get_complaint_status', {'ticket_id': ticket_id})


class Resolution(Empty):
    status: str = Field(pattern='^(investigating|resolved)$')
    resolution: str = Field(default='', max_length=2000)


@router.patch('/support/tickets/{ticket_id}')
def resolve(ticket_id: str, body: Resolution, token=Depends(credential), key=Depends(request_key)):
    return run(token, 'resolve_complaint', {'ticket_id': ticket_id, **body.model_dump()}, key, trusted=True)
