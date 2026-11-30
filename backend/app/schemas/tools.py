from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from app.voice.languages import LANGUAGES


class Empty(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Search(Empty):
    query: str = Field(default='', max_length=120)
    size: str | None = Field(default=None, max_length=50)
    cheapest: bool = False


class ProductId(Empty):
    product_id: str = Field(min_length=1, max_length=64)


class VariantId(Empty):
    variant_id: str = Field(min_length=1, max_length=64)


class Quantity(VariantId):
    quantity: int = Field(ge=1, le=99)


class OrderId(Empty):
    order_id: str = Field(min_length=1, max_length=64)


class ReturnRequest(OrderId):
    reason: str = Field(min_length=3, max_length=500)


class Confirm(Empty):
    confirmation_id: str = Field(min_length=1, max_length=64)


class DeliveryDetails(Empty):
    billing_name: str = Field(min_length=2, max_length=100)
    delivery_address: str = Field(min_length=10, max_length=500)


class CouponChoice(Empty):
    code: str = Field(min_length=1, max_length=30, description='Coupon code, auto for best eligible discount, or none. Ask the user first.')


LanguageLiteral = Literal.__getitem__(tuple(LANGUAGES))


class LanguageChoice(Empty):
    language: LanguageLiteral  # pyright: ignore[reportInvalidTypeForm]
    user_requested_change: bool = Field(default=False, description='True only for an explicit user language request or a clear substantial utterance switching language, never for a brand name or short confirmation.')


class ReviewInput(ProductId):
    stars: int = Field(ge=1, le=5)
    comment: str = Field(default='', max_length=1000)


class Complaint(Empty):
    category: Literal['delivery', 'product', 'payment', 'other']
    description: str = Field(min_length=10, max_length=2000)
    order_id: str | None = Field(default=None, max_length=64)


class TicketId(Empty):
    ticket_id: str = Field(min_length=1, max_length=64)


class ResolveTicket(TicketId):
    status: Literal['investigating', 'resolved']
    resolution: str = Field(default='', max_length=2000)


SCHEMAS = {
    'search_products': Search, 'get_product_details': ProductId,
    'check_product_availability': VariantId, 'add_to_cart': Quantity,
    'update_cart': Quantity, 'remove_from_cart': VariantId, 'get_cart': Empty,
    'clear_cart': Empty, 'place_order': Empty, 'get_order_history': Empty,
    'track_order': OrderId, 'cancel_order': OrderId,
    'request_return': ReturnRequest, 'get_return_status': OrderId,
    'get_checkout_summary': Empty, 'set_delivery_details': DeliveryDetails,
    'get_eligible_coupons': Empty, 'apply_coupon': CouponChoice,
    'confirm_order': Confirm, 'get_product_reviews': ProductId, 'submit_review': ReviewInput,
    'file_complaint': Complaint, 'get_support_tickets': Empty, 'get_complaint_status': TicketId,
    'reuse_saved_delivery': Empty, 'get_language_preference': Empty, 'set_response_language': LanguageChoice,
}
