import logging
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.transaction import atomic
from app.models.order import Order
from app.models.payment import Payment
from app.models.user import User
from app.services.exceptions import DomainError
from app.services.order import OrderService


logger = logging.getLogger(__name__)


class PaymentService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, user: User, order_id: int) -> Payment:
        async with atomic(self.session):
            result = await self.session.execute(select(Order).where(Order.id == order_id).with_for_update())
            order = result.scalar_one_or_none()
            if order is None or order.user_id != user.id:
                raise DomainError(404, "Заказ не найден")
            existing = await self.session.scalar(select(Payment).where(Payment.order_id == order_id))
            if existing:
                if existing.status in {"pending", "succeeded"}:
                    return existing
                raise DomainError(409, "Для заказа уже завершён неуспешный платёж")
            if order.status != "awaiting_payment":
                raise DomainError(409, "Заказ недоступен для оплаты")
            payment = Payment(
                provider_payment_id=uuid4(), order_id=order.id, amount=order.total, status="pending"
            )
            self.session.add(payment)
            await self.session.flush()
        logger.info("Создан тестовый платёж id=%s для заказа id=%s", payment.id, order_id)
        return payment

    async def handle_callback(self, provider_payment_id: UUID, callback_status: str) -> Payment:
        async with atomic(self.session):
            payment = await self.session.scalar(
                select(Payment).where(Payment.provider_payment_id == provider_payment_id).with_for_update()
            )
            if payment is None:
                raise DomainError(404, "Платёж не найден")
            if payment.status != "pending":
                if payment.status == callback_status:
                    return payment
                raise DomainError(409, "Платёж уже обработан с другим результатом")
            result = await self.session.execute(
                select(Order)
                .where(Order.id == payment.order_id)
                .with_for_update()
                .options(selectinload(Order.items))
            )
            order = result.scalar_one()
            if order.status != "awaiting_payment":
                raise DomainError(409, "Заказ уже изменил состояние")
            payment.status = callback_status
            if callback_status == "succeeded":
                order.status = "paid"
            else:
                order.status = "cancelled"
                await OrderService(self.session)._restore_stock(order)
            await self.session.flush()
            await self.session.refresh(payment)
        logger.info("Обработан callback платежа id=%s со статусом %s", payment.id, callback_status)
        return payment
