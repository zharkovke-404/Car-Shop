from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PaymentCreate(BaseModel):
    order_id: int


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_payment_id: UUID
    order_id: int
    amount: Decimal
    status: Literal["pending", "succeeded", "failed"]
    created_at: datetime
    updated_at: datetime


class PaymentWebhook(BaseModel):
    provider_payment_id: UUID
    status: Literal["succeeded", "failed"]
