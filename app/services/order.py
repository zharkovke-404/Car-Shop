import logging
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.transaction import atomic
from app.models.cart import Cart
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import OrderCreate
from app.services.exceptions import DomainError


logger = logging.getLogger(__name__)

ALLOWED_TRANSITIONS = {
    "new": {"awaiting_payment", "cancelled"},
    "awaiting_payment": {"paid", "processing", "cancelled"},
    "paid": {"processing", "cancelled"},
    "processing": {"shipped", "cancelled"},
    "shipped": {"completed"},
    "completed": set(),
    "cancelled": set(),
}


class OrderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, user: User, data: OrderCreate) -> Order:
        async with atomic(self.session):
            result = await self.session.execute(
                select(Cart)
                .where(Cart.user_id == user.id)
                .with_for_update()
                .options(selectinload(Cart.items))
            )
            cart = result.scalar_one_or_none()
            if cart is None or not cart.items:
                raise DomainError(400, "Корзина пуста")
            product_ids = sorted(item.product_id for item in cart.items)
            products_result = await self.session.execute(
                select(Product)
                .where(Product.id.in_(product_ids))
                .order_by(Product.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            products = {product.id: product for product in products_result.scalars()}
            total = Decimal("0.00")
            snapshots = []
            for item in cart.items:
                product = products.get(item.product_id)
                if product is None or not product.is_active:
                    raise DomainError(400, f"Товар id={item.product_id} больше не доступен")
                if item.quantity > product.stock:
                    raise DomainError(409, f"Недостаточно товара «{product.name}»: доступно {product.stock} шт.")
                total += product.price * item.quantity
                snapshots.append((item, product))
            order = Order(
                user_id=user.id,
                status="awaiting_payment",
                contact_name=data.contact_name,
                phone=data.phone,
                contact_email=str(data.contact_email).lower(),
                delivery_address=data.delivery_address,
                total=total,
            )
            for cart_item, product in snapshots:
                order.items.append(
                    OrderItem(
                        product_id=product.id,
                        product_name=product.name,
                        sku=product.sku,
                        unit_price=product.price,
                        quantity=cart_item.quantity,
                    )
                )
                product.stock -= cart_item.quantity
                await self.session.delete(cart_item)
            self.session.add(order)
            await self.session.flush()
            order_id = order.id
        logger.info("Создан заказ id=%s пользователем id=%s", order_id, user.id)
        return await self.get(order_id, user, is_admin=True)

    async def list(
        self, user: User, *, page: int, size: int, is_admin: bool = False, all_users: bool = False
    ) -> tuple[list[Order], int]:
        filters = [] if is_admin and all_users else [Order.user_id == user.id]
        total = await self.session.scalar(select(func.count()).select_from(Order).where(*filters)) or 0
        result = await self.session.execute(
            select(Order)
            .where(*filters)
            .options(selectinload(Order.items))
            .order_by(Order.created_at.desc(), Order.id.desc())
            .offset((page - 1) * size)
            .limit(size)
        )
        return list(result.scalars()), total

    async def get(self, order_id: int, user: User, is_admin: bool = False) -> Order:
        result = await self.session.execute(
            select(Order).where(Order.id == order_id).options(selectinload(Order.items))
        )
        order = result.scalar_one_or_none()
        if order is None or (not is_admin and order.user_id != user.id):
            raise DomainError(404, "Заказ не найден")
        return order

    async def update_status(self, order_id: int, status: str) -> Order:
        async with atomic(self.session):
            result = await self.session.execute(
                select(Order).where(Order.id == order_id).with_for_update().options(selectinload(Order.items))
            )
            order = result.scalar_one_or_none()
            if order is None:
                raise DomainError(404, "Заказ не найден")
            if status == order.status:
                return order
            if status not in ALLOWED_TRANSITIONS[order.status]:
                raise DomainError(409, f"Переход из {order.status} в {status} запрещён")
            if status == "cancelled":
                await self._restore_stock(order)
            order.status = status
            await self.session.flush()
            await self.session.refresh(order)
        logger.info("Статус заказа id=%s изменён на %s", order_id, status)
        return order

    async def _restore_stock(self, order: Order) -> None:
        product_ids = sorted(item.product_id for item in order.items if item.product_id is not None)
        if not product_ids:
            return
        result = await self.session.execute(
            select(Product)
                .where(Product.id.in_(product_ids))
                .order_by(Product.id)
                .with_for_update()
                .execution_options(populate_existing=True)
        )
        products = {product.id: product for product in result.scalars()}
        for item in order.items:
            if item.product_id in products:
                products[item.product_id].stock += item.quantity
