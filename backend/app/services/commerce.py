from datetime import timedelta
import hashlib
import json
import logging
import secrets
from sqlalchemy import select, delete, update
from pydantic import ValidationError
from app.core.exceptions import DomainError
from app.database.session import transaction, SessionLocal
from app.models.entities import ShoppingSession, Cart, CartItem, Product, Inventory, Order, OrderItem, Return, Confirmation, ToolReceipt, now
from app.repositories.catalogue import CatalogueRepository
from app.schemas.tools import SCHEMAS, Confirm, OrderId, ResolveTicket
from app.services.demo_features import DemoFeatures
from app.services.comparison import compare_products
from app.utils.unit_normalizer import normalize_size
from app.core.logging import session_id

log = logging.getLogger('bolsaathi')


def token_hash(token): return hashlib.sha256(token.encode()).hexdigest()


def create_session(factory=SessionLocal):
    token = secrets.token_urlsafe(32)
    with transaction(factory) as db:
        session = ShoppingSession(session_token=token_hash(token))
        db.add(session); db.flush()
        db.add(Cart(session_id=session.id))
    return {'token': token}


def authenticate(db, token, lock=True):
    statement = select(ShoppingSession).where(ShoppingSession.session_token == token_hash(token), ShoppingSession.status == 'active')
    session = db.scalar(statement.with_for_update() if lock else statement)
    if not session: raise DomainError('Your shopping session is unavailable. Start a new session.', 401)
    return session


class CommerceService(DemoFeatures):
    def __init__(self, db, session):
        self.db, self.session = db, session
        self.catalogue = CatalogueRepository(db)

    def variant(self, identifier):
        v = self.catalogue.variant(identifier)
        if not v or not v.is_active or not v.product.is_active: raise DomainError('Product variant not found.', 404)
        return v

    def product_json(self, v):
        return {'id': v.product.id, 'variant_id': v.id, 'name': v.product.name, 'brand': v.product.brand, 'description': v.product.description,
                'size': f'{v.variant_size} {v.unit}', 'price': v.price, 'stock': v.inventory.available_quantity - v.inventory.reserved_quantity, 'image_url': v.product.image_url,
                'rating': self.rating_summary(v.product_id), 'aliases': v.product.aliases}

    def search_products(self, query='', size=None, cheapest=False):
        words = query.lower().split()
        normalized = normalize_size(size) if size else None
        values = [v for v in self.catalogue.variants() if all(w in f'{v.product.name} {v.product.aliases}'.lower() for w in words)
                  and (normalized is None or normalized == (v.variant_size, v.unit))]
        if cheapest: values.sort(key=lambda v: v.price)
        products = [self.product_json(v) for v in values]
        options = {}
        for p in products:
            options.setdefault(p['id'], {'name': p['name'], 'description': p['description'], 'rating': p['rating'], 'variants': []})['variants'].append({'variant_id': p['variant_id'], 'size': p['size'], 'price': p['price'], 'stock': p['stock']})
        return {'products': products, 'options': list(options.values()), 'comparisons': compare_products(products) if query.strip() else [], 'amount_unit': 'paise', 'currency': 'INR'}

    def get_product_details(self, product_id):
        p = self.db.get(Product, product_id)
        if not p or not p.is_active: raise DomainError('Product not found.', 404)
        return {'products': [self.product_json(v) for v in p.variants if v.is_active]}

    def check_product_availability(self, variant_id): return self.product_json(self.variant(variant_id))

    def cart(self):
        if not hasattr(self, '_cart'): self._cart = self.db.scalar(select(Cart).where(Cart.session_id == self.session.id))
        return self._cart
    def items(self): return self.db.scalars(select(CartItem).where(CartItem.cart_id == self.cart().id).order_by(CartItem.variant_id)).all()

    def get_cart(self):
        from sqlalchemy.orm import joinedload
        from app.models.entities import Variant
        rows = self.items()
        variants = {v.id: v for v in self.db.scalars(select(Variant).options(joinedload(Variant.product), joinedload(Variant.inventory)).where(Variant.id.in_([i.variant_id for i in rows])))} if rows else {}
        if any(not variants[i.variant_id].is_active or not variants[i.variant_id].product.is_active for i in rows):
            raise DomainError('An item in your cart is no longer available. Remove it before checkout.', 409)
        items = [{**self.product_json(variants[i.variant_id]), 'item_id': i.id, 'quantity': i.quantity} for i in rows]
        return {'items': items, 'total': sum(i['price'] * i['quantity'] for i in items), 'currency': 'INR'}

    def add_to_cart(self, variant_id, quantity):
        item = self.db.scalar(select(CartItem).where(CartItem.cart_id == self.cart().id, CartItem.variant_id == variant_id))
        return self._set(variant_id, quantity + (item.quantity if item else 0), item)

    def update_cart(self, variant_id, quantity):
        item = self.db.scalar(select(CartItem).where(CartItem.cart_id == self.cart().id, CartItem.variant_id == variant_id))
        if not item: raise DomainError('This product is not in your cart.', 404)
        return self._set(variant_id, quantity, item)

    def _set(self, variant_id, quantity, item):
        v = self.variant(variant_id)
        if quantity > 99 or quantity > v.inventory.available_quantity - v.inventory.reserved_quantity:
            raise DomainError('Not enough stock for that quantity (maximum 99 packs).', 409)
        if item: item.quantity, item.unit_price = quantity, v.price
        else: self.db.add(CartItem(cart_id=self.cart().id, variant_id=v.id, quantity=quantity, unit_price=v.price))
        self.db.flush()
        return self.get_cart()

    def remove_from_cart(self, variant_id):
        result = self.db.execute(delete(CartItem).where(CartItem.cart_id == self.cart().id, CartItem.variant_id == variant_id))
        if not result.rowcount: raise DomainError('This product is not in your cart.', 404)
        return self.get_cart()

    def clear_cart(self):
        self.db.execute(delete(CartItem).where(CartItem.cart_id == self.cart().id))
        return self.get_cart()

    def order(self, order_id):
        order = self.db.scalar(select(Order).where(Order.id == order_id, Order.session_id == self.session.id))
        if not order: raise DomainError('Order not found.', 404)
        return order

    def track_order(self, order_id):
        o = self.order(order_id)
        return {'id': o.id, 'order_number': o.order_number, 'status': o.status, 'total': o.total_amount, 'created_at': o.created_at.isoformat(), 'simulated': True,
                'billing_name': o.billing_name, 'delivery_address': o.delivery_address, 'payment_method': o.payment_method,
                'subtotal': o.subtotal, 'shipping': o.shipping_amount, 'discount': o.discount_amount, 'extra_charges': 0, 'coupon_code': o.coupon_code,
                'timeline': self.order_timeline(o),
                'items': [{'name': i.product_name_snapshot, 'size': i.variant_snapshot, 'quantity': i.quantity, 'price': i.unit_price} for i in o.items]}

    def get_order_history(self):
        return {'orders': [self.track_order(o.id) for o in self.db.scalars(select(Order).where(Order.session_id == self.session.id).order_by(Order.created_at.desc()))]}

    def propose(self, action, payload):
        c = Confirmation(session_id=self.session.id, action=action, payload=payload, expires_at=now() + timedelta(minutes=5))
        self.db.add(c); self.db.flush()
        return {'confirmation_required': True, 'confirmation_id': c.id, 'action': action, 'summary': payload, 'message': 'Review the details and press Confirm in the app. Nothing has been submitted yet.'}

    def place_order(self):
        quote = self.get_checkout_summary()
        if not quote['items']: raise DomainError('Your cart is empty.', 409)
        if not quote['ready']:
            return {'checkout_required': True, 'summary': quote, 'message': 'Read the itemized summary aloud, collect the missing delivery details and ask which eligible coupon to apply. Use auto if the user asks for the best discount.'}
        result = self.propose('place_order', quote)
        result['message'] = 'Read every item, pack count, description, unit and line price, subtotal, delivery, discount and final total aloud. Then ask for an explicit confirm order or the Confirm button. This is cash on delivery, simulated only.'
        return result

    def confirm_order(self, confirmation_id):
        confirmation = self.db.scalar(select(Confirmation).where(Confirmation.id == confirmation_id, Confirmation.session_id == self.session.id))
        if not confirmation or confirmation.action != 'place_order': raise DomainError('A reviewed order confirmation is required.', 409)
        return self.confirm_action(confirmation_id)

    def cancel_order(self, order_id):
        if self.order(order_id).status not in ('confirmed', 'packed'): raise DomainError('Only orders not yet dispatched can be cancelled.', 409)
        return self.propose('cancel_order', self.track_order(order_id))

    def request_return(self, order_id, reason):
        if self.order(order_id).status != 'delivered': raise DomainError('Returns require a delivered demo order.', 409)
        if self.db.scalar(select(Return).where(Return.order_id == order_id)): raise DomainError('A return already exists for this order.', 409)
        return self.propose('request_return', {'id': order_id, 'reason': reason, 'order_number': self.order(order_id).order_number})

    def get_return_status(self, order_id):
        self.order(order_id)
        r = self.db.scalar(select(Return).where(Return.order_id == order_id))
        if not r: raise DomainError('No return request exists for this order.', 404)
        return {'id': r.id, 'order_id': r.order_id, 'status': r.status, 'reason': r.reason, 'simulated': True, 'actual_refund': False}

    def simulate_delivery(self, order_id):
        o = self.order(order_id)
        if o.status not in ('confirmed', 'packed', 'dispatched', 'out_for_delivery'): raise DomainError('This order cannot be marked delivered.', 409)
        while o.status != 'delivered': self.advance_order_stage(order_id)
        return self.track_order(o.id)

    def confirm_action(self, confirmation_id):
        c = self.db.scalar(select(Confirmation).where(Confirmation.id == confirmation_id, Confirmation.session_id == self.session.id))
        if not c: raise DomainError('Confirmation not found.', 404)
        if c.result is not None: return c.result
        if c.expires_at < now(): raise DomainError('Confirmation expired. Please request the action again.', 409)
        if c.action == 'place_order':
            cart = self.get_checkout_summary()
            if not cart['ready'] or 'subtotal' not in c.payload or self.checkout_fingerprint(cart) != self.checkout_fingerprint(c.payload):
                raise DomainError('Cart, delivery details, coupon or price changed. Review a new order confirmation.', 409)
            for i in cart['items']:
                changed = self.db.execute(update(Inventory).where(Inventory.variant_id == i['variant_id'], Inventory.available_quantity - Inventory.reserved_quantity >= i['quantity']).values(available_quantity=Inventory.available_quantity - i['quantity']))
                if not changed.rowcount: raise DomainError('An item is now out of stock.', 409)
            o = Order(session_id=self.session.id, subtotal=cart['subtotal'], total_amount=cart['total'], billing_name=cart['billing_name'],
                      delivery_address=cart['delivery_address'], shipping_amount=cart['shipping'], discount_amount=cart['discount'], coupon_code=cart['coupon_code'])
            self.db.add(o); self.db.flush()
            for i in cart['items']:
                self.db.add(OrderItem(order_id=o.id, variant_id=i['variant_id'], product_name_snapshot=i['name'], variant_snapshot=i['size'], quantity=i['quantity'], unit_price=i['price'], total_price=i['price'] * i['quantity']))
            self.add_order_event(o, 'confirmed')
            self.draft().delivery_confirmed_at = None
            self.clear_cart(); self.db.flush()
            c.result = self.track_order(o.id)
        elif c.action == 'cancel_order':
            o = self.order(c.payload['id'])
            if o.status not in ('confirmed', 'packed'): raise DomainError('Order is no longer eligible for cancellation.', 409)
            for i in o.items:
                self.db.execute(update(Inventory).where(Inventory.variant_id == i.variant_id).values(available_quantity=Inventory.available_quantity + i.quantity))
            o.status = 'cancelled'; self.db.flush()
            self.add_order_event(o, 'cancelled')
            c.result = self.track_order(o.id)
        else:
            o = self.order(c.payload['id'])
            if o.status != 'delivered' or self.db.scalar(select(Return).where(Return.order_id == o.id)):
                raise DomainError('Order is no longer eligible for a return.', 409)
            self.db.add(Return(order_id=o.id, reason=c.payload['reason'])); self.db.flush()
            c.result = self.get_return_status(o.id)
        return c.result


def dispatch(token, name, arguments, call_id=None, factory=SessionLocal, trusted=False):
    if name == 'confirm_order' and not trusted:
        raise DomainError('Explicit confirmation after the final order summary is required.', 409)
    schemas = {**SCHEMAS, **({'confirm_action': Confirm, 'simulate_delivery': OrderId, 'advance_order_stage': OrderId, 'resolve_complaint': ResolveTicket} if trusted else {})}
    if name not in schemas: raise DomainError('Unknown operation.', 404)
    try: args = schemas[name].model_validate(arguments).model_dump()
    except ValidationError as exc: raise DomainError('Invalid arguments. Check the product, pack count and required fields.', 422) from exc
    fingerprint = hashlib.sha256(json.dumps([name, args], sort_keys=True).encode()).hexdigest()
    with transaction(factory) as db:
        read_only = name in {'search_products', 'get_product_details', 'check_product_availability', 'get_cart', 'get_order_history', 'track_order', 'get_return_status', 'get_product_reviews', 'get_support_tickets', 'get_complaint_status', 'get_eligible_coupons'}
        session = authenticate(db, token, lock=not read_only)
        session_id.set(session.id)
        if call_id:
            receipt = db.scalar(select(ToolReceipt).where(ToolReceipt.session_id == session.id, ToolReceipt.call_id == call_id))
            if receipt:
                if receipt.fingerprint != fingerprint: raise DomainError('Request key was already used for different arguments.', 409)
                return receipt.result
        log.debug('Executing operation=%s', name)
        result = getattr(CommerceService(db, session), name)(**args)
        if call_id: db.add(ToolReceipt(session_id=session.id, call_id=call_id, fingerprint=fingerprint, result=result))
        log.info('Shopping operation succeeded operation=%s', name)
        return result
