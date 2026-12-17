import hmac
from typing import Annotated

from fastapi import APIRouter, Header, status

from app.api.deps import CurrentUser, SessionDep
from app.core.config import settings
from app.schemas.payment import PaymentCreate, PaymentOut, PaymentWebhook
from app.services.exceptions import DomainError
from app.services.payment import PaymentService


router = APIRouter(prefix="/payments", tags=["Платежи"])


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED, summary="Создать тестовый платёж")
async def create_payment(data: PaymentCreate, user: CurrentUser, session: SessionDep):
    return await PaymentService(session).create(user, data.order_id)


@router.post("/webhook", response_model=PaymentOut, summary="Идемпотентный callback тестового провайдера")
async def payment_webhook(
    data: PaymentWebhook,
    session: SessionDep,
    x_webhook_secret: Annotated[str | None, Header()] = None,
):
    if x_webhook_secret is None or not hmac.compare_digest(x_webhook_secret, settings.webhook_secret):
        raise DomainError(401, "Недействительный секрет webhook")
    return await PaymentService(session).handle_callback(data.provider_payment_id, data.status)
