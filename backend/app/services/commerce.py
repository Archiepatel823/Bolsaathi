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

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(factory=SessionLocal):
    token = secrets.token_urlsafe(32)

    with transaction(factory) as db:
        session = ShoppingSession(session_token=token_hash(token))
        db.add(session)
        db.flush()

        db.add(Cart(session_id=session.id))

    return {"token": token}


def authenticate(db, token, lock=True):
    statement = select(ShoppingSession).where(
        ShoppingSession.session_token == token_hash(token),
        ShoppingSession.status == "active",
    )

    session = db.scalar(
        statement.with_for_update() if lock else statement
    )

    if not session:
        raise DomainError(
            "Your shopping session is unavailable. Start a new session.",
            401,
        )

    return session


class CommerceService(DemoFeatures):
    def __init__(self, db, session):
        self.db = db
        self.session = session
        self.catalogue = CatalogueRepository(db)

    def variant(self, identifier):
        variant = self.catalogue.variant(identifier)

        if (
            not variant
            or not variant.is_active
            or not variant.product.is_active
        ):
            raise DomainError("Product variant not found.", 404)

        return variant

    def product_json(self, variant):
        return {
            "id": variant.product.id,
            "variant_id": variant.id,
            "name": variant.product.name,
            "brand": variant.product.brand,
            "description": variant.product.description,
            "size": f"{variant.variant_size} {variant.unit}",
            "price": variant.price,
            "stock": (
                variant.inventory.available_quantity
                - variant.inventory.reserved_quantity
            ),
            "image_url": variant.product.image_url,
            "rating": self.rating_summary(variant.product_id),
            "aliases": variant.product.aliases,
        }

    def search_products(self, query="", size=None, cheapest=False):
        words = query.lower().split()
        normalized_size = normalize_size(size) if size else None

        variants = [
            variant
            for variant in self.catalogue.variants()
            if all(
                word in f"{variant.product.name} {variant.product.aliases}".lower()
                for word in words
            )
            and (
                normalized_size is None
                or normalized_size == (variant.variant_size, variant.unit)
            )
        ]

        if cheapest:
            variants.sort(key=lambda variant: variant.price)

        products = [
            self.product_json(variant)
            for variant in variants
        ]

        options = {}

        for product in products:
            options.setdefault(
                product["id"],
                {
                    "name": product["name"],
                    "description": product["description"],
                    "rating": product["rating"],
                    "variants": [],
                },
            )["variants"].append(
                {
                    "variant_id": product["variant_id"],
                    "size": product["size"],
                    "price": product["price"],
                    "stock": product["stock"],
                }
            )

        return {
            "products": products,
            "options": list(options.values()),
            "comparisons": compare_products(products) if query.strip() else [],
            "amount_unit": "paise",
            "currency": "INR",
        }

    def get_product_details(self, product_id):
        product = self.db.get(Product, product_id)

        if not product or not product.is_active:
            raise DomainError("Product not found.", 404)

        return {
            "products": [
                self.product_json(variant)
                for variant in product.variants
                if variant.is_active
            ]
        }

    def check_product_availability(self, variant_id):
        return self.product_json(self.variant(variant_id))

    def cart(self):
        if not hasattr(self, "_cart"):
            self._cart = self.db.scalar(
                select(Cart).where(Cart.session_id == self.session.id)
            )

        return self._cart

    def items(self):
        return self.db.scalars(
            select(CartItem)
            .where(CartItem.cart_id == self.cart().id)
            .order_by(CartItem.variant_id)
        ).all()

    def get_cart(self):
        from sqlalchemy.orm import joinedload
        from app.models.entities import Variant

        rows = self.items()

        variants = (
            {
                variant.id: variant
                for variant in self.db.scalars(
                    select(Variant)
                    .options(
                        joinedload(Variant.product),
                        joinedload(Variant.inventory),
                    )
                    .where(
                        Variant.id.in_([item.variant_id for item in rows])
                    )
                )
            }
            if rows
            else {}
        )

        if any(
            not variants[item.variant_id].is_active
            or not variants[item.variant_id].product.is_active
            for item in rows
        ):
            raise DomainError(
                "An item in your cart is no longer available. "
                "Remove it before checkout.",
                409,
            )

        items = [
            {
                **self.product_json(variants[item.variant_id]),
                "item_id": item.id,
                "quantity": item.quantity,
            }
            for item in rows
        ]

        return {
            "items": items,
            "total": sum(
                item["price"] * item["quantity"]
                for item in items
            ),
            "currency": "INR",
        }

    def add_to_cart(self, variant_id, quantity):
        item = self.db.scalar(
            select(CartItem).where(
                CartItem.cart_id == self.cart().id,
                CartItem.variant_id == variant_id,
            )
        )

        current_quantity = item.quantity if item else 0

        return self._set(
            variant_id,
            quantity + current_quantity,
            item,
        )

    def update_cart(self, variant_id, quantity):
        item = self.db.scalar(
            select(CartItem).where(
                CartItem.cart_id == self.cart().id,
                CartItem.variant_id == variant_id,
            )
        )

        if not item:
            raise DomainError("This product is not in your cart.", 404)

        return self._set(variant_id, quantity, item)

    def _set(self, variant_id, quantity, item):
        variant = self.variant(variant_id)

        available_stock = (
            variant.inventory.available_quantity
            - variant.inventory.reserved_quantity
        )

        if quantity > 99 or quantity > available_stock:
            raise DomainError(
                "Not enough stock for that quantity (maximum 99 packs).",
                409,
            )

        if item:
            item.quantity = quantity
            item.unit_price = variant.price
        else:
            self.db.add(
                CartItem(
                    cart_id=self.cart().id,
                    variant_id=variant.id,
                    quantity=quantity,
                    unit_price=variant.price,
                )
            )

        self.db.flush()

        return self.get_cart()

    def remove_from_cart(self, variant_id):
        result = self.db.execute(
            delete(CartItem).where(
                CartItem.cart_id == self.cart().id,
                CartItem.variant_id == variant_id,
            )
        )

        if not result.rowcount:
            raise DomainError("This product is not in your cart.", 404)

        return self.get_cart()

    def clear_cart(self):
        self.db.execute(
            delete(CartItem).where(
                CartItem.cart_id == self.cart().id
            )
        )

        return self.get_cart()

    def order(self, order_id):
        order = self.db.scalar(
            select(Order).where(
                Order.id == order_id,
                Order.session_id == self.session.id,
            )
        )

        if not order:
            raise DomainError("Order not found.", 404)

        return order

    def track_order(self, order_id):
        order = self.order(order_id)

        return {
            "id": order.id,
            "order_number": order.order_number,
            "status": order.status,
            "total": order.total_amount,
            "created_at": order.created_at.isoformat(),
            "simulated": True,
            "billing_name": order.billing_name,
            "delivery_address": order.delivery_address,
            "payment_method": order.payment_method,
            "subtotal": order.subtotal,
            "shipping": order.shipping_amount,
            "discount": order.discount_amount,
            "extra_charges": 0,
            "coupon_code": order.coupon_code,
            "timeline": self.order_timeline(order),
            "items": [
                {
                    "name": item.product_name_snapshot,
                    "size": item.variant_snapshot,
                    "quantity": item.quantity,
                    "price": item.unit_price,
                }
                for item in order.items
            ],
        }

    def get_order_history(self):
        orders = self.db.scalars(
            select(Order)
            .where(Order.session_id == self.session.id)
            .order_by(Order.created_at.desc())
        )

        return {
            "orders": [
                self.track_order(order.id)
                for order in orders
            ]
        }

    def propose(self, action, payload):
        confirmation = Confirmation(
            session_id=self.session.id,
            action=action,
            payload=payload,
            expires_at=now() + timedelta(minutes=5),
        )

        self.db.add(confirmation)
        self.db.flush()

        return {
            "confirmation_required": True,
            "confirmation_id": confirmation.id,
            "action": action,
            "summary": payload,
            "message": (
                "Review the details and press Confirm in the app. "
                "Nothing has been submitted yet."
            ),
        }

    def place_order(self):
        quote = self.get_checkout_summary()

        if not quote["items"]:
            raise DomainError("Your cart is empty.", 409)

        if not quote["ready"]:
            return {
                "checkout_required": True,
                "summary": quote,
                "message": (
                    "Read the itemized summary aloud, collect the missing "
                    "delivery details and ask which eligible coupon to apply. "
                    "Use auto if the user asks for the best discount."
                ),
            }

        result = self.propose("place_order", quote)

        result["message"] = (
            "Read every item, pack count, description, unit and line price, "
            "subtotal, delivery, discount and final total aloud. Then ask "
            "for an explicit confirm order or the Confirm button. "
            "This is cash on delivery, simulated only."
        )

        return result

    def confirm_order(self, confirmation_id):
        confirmation = self.db.scalar(
            select(Confirmation).where(
                Confirmation.id == confirmation_id,
                Confirmation.session_id == self.session.id,
            )
        )

        if not confirmation or confirmation.action != "place_order":
            raise DomainError(
                "A reviewed order confirmation is required.",
                409,
            )

        return self.confirm_action(confirmation_id)

    def cancel_order(self, order_id):
        order = self.order(order_id)

        if order.status not in ("confirmed", "packed"):
            raise DomainError(
                "Only orders not yet dispatched can be cancelled.",
                409,
            )

        return self.propose(
            "cancel_order",
            self.track_order(order_id),
        )

    def request_return(self, order_id, reason):
        order = self.order(order_id)

        if order.status != "delivered":
            raise DomainError(
                "Returns require a delivered demo order.",
                409,
            )

        existing_return = self.db.scalar(
            select(Return).where(Return.order_id == order_id)
        )

        if existing_return:
            raise DomainError(
                "A return already exists for this order.",
                409,
            )

        return self.propose(
            "request_return",
            {
                "id": order_id,
                "reason": reason,
                "order_number": order.order_number,
            },
        )

    def get_return_status(self, order_id):
        self.order(order_id)

        return_request = self.db.scalar(
            select(Return).where(Return.order_id == order_id)
        )

        if not return_request:
            raise DomainError(
                "No return request exists for this order.",
                404,
            )

        return {
            "id": return_request.id,
            "order_id": return_request.order_id,
            "status": return_request.status,
            "reason": return_request.reason,
            "simulated": True,
            "actual_refund": False,
        }

    def simulate_delivery(self, order_id):
        order = self.order(order_id)

        if order.status not in (
            "confirmed",
            "packed",
            "dispatched",
            "out_for_delivery",
        ):
            raise DomainError(
                "This order cannot be marked delivered.",
                409,
            )

        while order.status != "delivered":
            self.advance_order_stage(order_id)

        return self.track_order(order.id)

    def confirm_action(self, confirmation_id):
        confirmation = self.db.scalar(
            select(Confirmation).where(
                Confirmation.id == confirmation_id,
                Confirmation.session_id == self.session.id,
            )
        )

        if not confirmation:
            raise DomainError("Confirmation not found.", 404)

        if confirmation.result is not None:
            return confirmation.result

        if confirmation.expires_at < now():
            raise DomainError(
                "Confirmation expired. Please request the action again.",
                409,
            )

        if confirmation.action == "place_order":
            cart = self.get_checkout_summary()

            if (
                not cart["ready"]
                or "subtotal" not in confirmation.payload
                or self.checkout_fingerprint(cart)
                != self.checkout_fingerprint(confirmation.payload)
            ):
                raise DomainError(
                    "Cart, delivery details, coupon or price changed. "
                    "Review a new order confirmation.",
                    409,
                )

            for item in cart["items"]:
                result = self.db.execute(
                    update(Inventory)
                    .where(
                        Inventory.variant_id == item["variant_id"],
                        Inventory.available_quantity
                        - Inventory.reserved_quantity
                        >= item["quantity"],
                    )
                    .values(
                        available_quantity=(
                            Inventory.available_quantity - item["quantity"]
                        )
                    )
                )

                if not result.rowcount:
                    raise DomainError("An item is now out of stock.", 409)

            order = Order(
                session_id=self.session.id,
                subtotal=cart["subtotal"],
                total_amount=cart["total"],
                billing_name=cart["billing_name"],
                delivery_address=cart["delivery_address"],
                shipping_amount=cart["shipping"],
                discount_amount=cart["discount"],
                coupon_code=cart["coupon_code"],
            )

            self.db.add(order)
            self.db.flush()

            for item in cart["items"]:
                self.db.add(
                    OrderItem(
                        order_id=order.id,
                        variant_id=item["variant_id"],
                        product_name_snapshot=item["name"],
                        variant_snapshot=item["size"],
                        quantity=item["quantity"],
                        unit_price=item["price"],
                        total_price=item["price"] * item["quantity"],
                    )
                )

            self.add_order_event(order, "confirmed")
            self.draft().delivery_confirmed_at = None

            self.clear_cart()
            self.db.flush()

            confirmation.result = self.track_order(order.id)

        elif confirmation.action == "cancel_order":
            order = self.order(confirmation.payload["id"])

            if order.status not in ("confirmed", "packed"):
                raise DomainError(
                    "Order is no longer eligible for cancellation.",
                    409,
                )

            for item in order.items:
                self.db.execute(
                    update(Inventory)
                    .where(Inventory.variant_id == item.variant_id)
                    .values(
                        available_quantity=(
                            Inventory.available_quantity + item.quantity
                        )
                    )
                )

            order.status = "cancelled"
            self.db.flush()

            self.add_order_event(order, "cancelled")
            confirmation.result = self.track_order(order.id)

        else:
            order = self.order(confirmation.payload["id"])

            if (
                order.status != "delivered"
                or self.db.scalar(
                    select(Return).where(Return.order_id == order.id)
                )
            ):
                raise DomainError(
                    "Order is no longer eligible for a return.",
                    409,
                )

            self.db.add(
                Return(
                    order_id=order.id,
                    reason=confirmation.payload["reason"],
                )
            )
            self.db.flush()

            confirmation.result = self.get_return_status(order.id)

        return confirmation.result


def dispatch(
    token,
    name,
    arguments,
    call_id=None,
    factory=SessionLocal,
    trusted=False,
):
    if name == "confirm_order" and not trusted:
        raise DomainError(
            "Explicit confirmation after the final order summary is required.",
            409,
        )

    schemas = {
        **SCHEMAS,
        **(
            {
                "confirm_action": Confirm,
                "simulate_delivery": OrderId,
                "advance_order_stage": OrderId,
                "resolve_complaint": ResolveTicket,
            }
            if trusted
            else {}
        ),
    }

    if name not in schemas:
        raise DomainError("Unknown operation.", 404)

    try:
        args = schemas[name].model_validate(arguments).model_dump()
    except ValidationError as exc:
        raise DomainError(
            "Invalid arguments. Check the product, pack count and required fields.",
            422,
        ) from exc

    fingerprint = hashlib.sha256(
        json.dumps([name, args], sort_keys=True).encode()
    ).hexdigest()

    with transaction(factory) as db:
        read_only = name in {
            "search_products",
            "get_product_details",
            "check_product_availability",
            "get_cart",
            "get_order_history",
            "track_order",
            "get_return_status",
            "get_product_reviews",
            "get_support_tickets",
            "get_complaint_status",
            "get_eligible_coupons",
        }

        session = authenticate(db, token, lock=not read_only)
        session_id.set(session.id)

        if call_id:
            receipt = db.scalar(
                select(ToolReceipt).where(
                    ToolReceipt.session_id == session.id,
                    ToolReceipt.call_id == call_id,
                )
            )

            if receipt:
                if receipt.fingerprint != fingerprint:
                    raise DomainError(
                        "Request key was already used for different arguments.",
                        409,
                    )

                return receipt.result

        log.debug("Executing operation=%s", name)

        result = getattr(
            CommerceService(db, session),
            name,
        )(**args)

        if call_id:
            db.add(
                ToolReceipt(
                    session_id=session.id,
                    call_id=call_id,
                    fingerprint=fingerprint,
                    result=result,
                )
            )

        log.info("Shopping operation succeeded operation=%s", name)

        return result
