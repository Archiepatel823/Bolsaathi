from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import String, ForeignKey, UniqueConstraint, CheckConstraint, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def uid(): return uuid4().hex
def now(): return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase): pass


class Identity:
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=uid)


class Times:
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class User(Identity, Times, Base):
    __tablename__ = 'users'
    name: Mapped[str]
    phone: Mapped[str | None]


class Category(Identity, Base):
    __tablename__ = 'categories'
    name: Mapped[str] = mapped_column(unique=True)
    description: Mapped[str] = mapped_column(default='')


class Product(Identity, Times, Base):
    __tablename__ = 'products'
    name: Mapped[str]
    description: Mapped[str]
    category_id: Mapped[str] = mapped_column(ForeignKey('categories.id'), index=True)
    brand: Mapped[str]
    image_url: Mapped[str] = mapped_column(default='')
    aliases: Mapped[str] = mapped_column(default='')
    is_active: Mapped[bool] = mapped_column(default=True)
    variants: Mapped[list['Variant']] = relationship(back_populates='product')


class Variant(Identity, Times, Base):
    __tablename__ = 'product_variants'
    product_id: Mapped[str] = mapped_column(ForeignKey('products.id'), index=True)
    sku: Mapped[str] = mapped_column(unique=True)
    variant_size: Mapped[int]
    unit: Mapped[str]
    price: Mapped[int]  # Integer paise, never floating-point currency.
    is_active: Mapped[bool] = mapped_column(default=True)
    product: Mapped[Product] = relationship(back_populates='variants')
    inventory: Mapped['Inventory'] = relationship(uselist=False)
    __table_args__ = (CheckConstraint('price >= 0 AND variant_size > 0'),)


class Inventory(Identity, Base):
    __tablename__ = 'inventory'
    variant_id: Mapped[str] = mapped_column(ForeignKey('product_variants.id'), unique=True)
    available_quantity: Mapped[int] = mapped_column(default=50)
    reserved_quantity: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)
    __table_args__ = (CheckConstraint('available_quantity >= 0 AND reserved_quantity >= 0'),)


class ShoppingSession(Identity, Times, Base):
    __tablename__ = 'shopping_sessions'
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    session_token: Mapped[str] = mapped_column(unique=True)
    preferred_language: Mapped[str] = mapped_column(default='auto')
    status: Mapped[str] = mapped_column(default='active')


class Cart(Identity, Times, Base):
    __tablename__ = 'carts'
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'), unique=True)
    status: Mapped[str] = mapped_column(default='active')


class CartItem(Identity, Times, Base):
    __tablename__ = 'cart_items'
    cart_id: Mapped[str] = mapped_column(ForeignKey('carts.id'), index=True)
    variant_id: Mapped[str] = mapped_column(ForeignKey('product_variants.id'))
    quantity: Mapped[int]
    unit_price: Mapped[int]
    __table_args__ = (UniqueConstraint('cart_id', 'variant_id'), CheckConstraint('quantity > 0'))


class Order(Identity, Times, Base):
    __tablename__ = 'orders'
    user_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'), index=True)
    order_number: Mapped[str] = mapped_column(unique=True, default=lambda: 'BS-' + uid()[:10].upper())
    status: Mapped[str] = mapped_column(default='confirmed')
    subtotal: Mapped[int]
    total_amount: Mapped[int]
    billing_name: Mapped[str] = mapped_column(default='')
    delivery_address: Mapped[str] = mapped_column(default='')
    payment_method: Mapped[str] = mapped_column(default='cash_on_delivery')
    shipping_amount: Mapped[int] = mapped_column(default=0)
    discount_amount: Mapped[int] = mapped_column(default=0)
    coupon_code: Mapped[str | None]
    items: Mapped[list['OrderItem']] = relationship()


class OrderItem(Identity, Base):
    __tablename__ = 'order_items'
    order_id: Mapped[str] = mapped_column(ForeignKey('orders.id'), index=True)
    variant_id: Mapped[str] = mapped_column(ForeignKey('product_variants.id'))
    product_name_snapshot: Mapped[str]
    variant_snapshot: Mapped[str]
    quantity: Mapped[int]
    unit_price: Mapped[int]
    total_price: Mapped[int]


class Return(Identity, Times, Base):
    __tablename__ = 'returns'
    order_id: Mapped[str] = mapped_column(ForeignKey('orders.id'), unique=True)
    reason: Mapped[str]
    status: Mapped[str] = mapped_column(default='requested')


class Confirmation(Identity, Base):
    __tablename__ = 'confirmations'
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'), index=True)
    action: Mapped[str]
    payload: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime]
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class ToolReceipt(Identity, Base):
    __tablename__ = 'tool_receipts'
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'))
    call_id: Mapped[str]
    fingerprint: Mapped[str]
    result: Mapped[dict] = mapped_column(JSON)
    __table_args__ = (UniqueConstraint('session_id', 'call_id'),)


class CheckoutDraft(Identity, Times, Base):
    __tablename__ = 'checkout_drafts'
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'), unique=True)
    billing_name: Mapped[str] = mapped_column(default='')
    delivery_address: Mapped[str] = mapped_column(default='')
    coupon_choice: Mapped[str | None]
    delivery_confirmed_at: Mapped[datetime | None]


class Review(Identity, Times, Base):
    __tablename__ = 'reviews'
    product_id: Mapped[str] = mapped_column(ForeignKey('products.id'), index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey('shopping_sessions.id'))
    seed_key: Mapped[str | None] = mapped_column(unique=True)
    stars: Mapped[int]
    comment: Mapped[str] = mapped_column(default='')
    is_demo: Mapped[bool] = mapped_column(default=False)
    __table_args__ = (UniqueConstraint('product_id', 'session_id'), CheckConstraint('stars BETWEEN 1 AND 5'))


class OrderEvent(Identity, Base):
    __tablename__ = 'order_events'
    order_id: Mapped[str] = mapped_column(ForeignKey('orders.id'), index=True)
    stage: Mapped[str]
    description: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=now)


class SupportTicket(Identity, Times, Base):
    __tablename__ = 'support_tickets'
    session_id: Mapped[str] = mapped_column(ForeignKey('shopping_sessions.id'), index=True)
    order_id: Mapped[str | None] = mapped_column(ForeignKey('orders.id'))
    reference: Mapped[str] = mapped_column(unique=True, default=lambda: 'HELP-' + uid()[:8].upper())
    category: Mapped[str]
    description: Mapped[str]
    status: Mapped[str] = mapped_column(default='open')
    resolution: Mapped[str] = mapped_column(default='')
