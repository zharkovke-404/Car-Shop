from decimal import Decimal

from pydantic import BaseModel, Field


class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1)


class CartItemOut(BaseModel):
    id: int
    product_id: int
    name: str
    sku: str
    unit_price: Decimal
    quantity: int
    subtotal: Decimal
    is_active: bool
    available_stock: int


class CartOut(BaseModel):
    id: int
    items: list[CartItemOut]
    total: Decimal
