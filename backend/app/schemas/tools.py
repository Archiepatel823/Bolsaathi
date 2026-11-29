from pydantic import BaseModel, ConfigDict, Field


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


SCHEMAS = {
    'search_products': Search, 'get_product_details': ProductId,
    'check_product_availability': VariantId, 'add_to_cart': Quantity,
    'update_cart': Quantity, 'remove_from_cart': VariantId, 'get_cart': Empty,
    'clear_cart': Empty, 'place_order': Empty, 'get_order_history': Empty,
    'track_order': OrderId, 'cancel_order': OrderId,
    'request_return': ReturnRequest, 'get_return_status': OrderId,
}
