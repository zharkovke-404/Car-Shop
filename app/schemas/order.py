from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


OrderStatus = Literal["new", "awaiting_payment", "paid", "processing", "shipped", "completed", "cancelled"]


class OrderCreate(BaseModel):
    contact_name: str = Field(min_length=1, max_length=100)
    phone: str = Field(min_length=5, max_length=30, pattern=r"^[0-9+()\- ]+$")
    contact_email: EmailStr
    delivery_address: str = Field(min_length=5, max_length=2000)


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int | None
    product_name: str
    sku: str
    unit_price: Decimal
    quantity: int
    subtotal: Decimal


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: OrderStatus
    contact_name: str
    phone: str
    contact_email: EmailStr
    delivery_address: str
    total: Decimal
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemOut]


class OrderList(BaseModel):
    items: list[OrderOut]
    total: int
    page: int
    size: int
    pages: int
