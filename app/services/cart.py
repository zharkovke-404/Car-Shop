from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import Cart, CartItem
from app.models.product import Product
from app.schemas.cart import CartItemOut, CartOut
from app.services.exceptions import DomainError


class CartService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create(self, user_id: int) -> Cart:
        cart = await self._get(user_id)
        if cart is None:
            cart = Cart(user_id=user_id)
            self.session.add(cart)
            await self.session.commit()
            await self.session.refresh(cart)
        return cart

    async def _get(self, user_id: int) -> Cart | None:
        result = await self.session.execute(
            select(Cart)
            .where(Cart.user_id == user_id)
            .options(selectinload(Cart.items).joinedload(CartItem.product))
            .execution_options(populate_existing=True)
        )
        return result.scalar_one_or_none()

    async def show(self, user_id: int) -> CartOut:
        await self.get_or_create(user_id)
        cart = await self._get(user_id)
        items = [
            CartItemOut(
                id=item.id,
                product_id=item.product_id,
                name=item.product.name,
                sku=item.product.sku,
                unit_price=item.product.price,
                quantity=item.quantity,
                subtotal=item.product.price * item.quantity,
                is_active=item.product.is_active,
                available_stock=item.product.stock,
            )
            for item in sorted(cart.items, key=lambda value: value.id)
        ]
        return CartOut(id=cart.id, items=items, total=sum((item.subtotal for item in items), Decimal("0.00")))

    async def add_item(self, user_id: int, product_id: int, quantity: int) -> CartOut:
        cart = await self.get_or_create(user_id)
        product = await self.session.get(Product, product_id)
        if product is None:
            raise DomainError(404, "Товар не найден")
        if not product.is_active:
            raise DomainError(400, "Нельзя добавить неактивный товар")
        result = await self.session.execute(
            select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product_id)
        )
        item = result.scalar_one_or_none()
        new_quantity = quantity + (item.quantity if item else 0)
        if new_quantity > product.stock:
            raise DomainError(400, f"Доступно только {product.stock} шт.")
        if item:
            item.quantity = new_quantity
        else:
            self.session.add(CartItem(cart_id=cart.id, product_id=product_id, quantity=quantity))
        await self.session.commit()
        return await self.show(user_id)

    async def update_item(self, user_id: int, item_id: int, quantity: int) -> CartOut:
        item = await self._owned_item(user_id, item_id)
        if not item.product.is_active:
            raise DomainError(400, "Товар неактивен")
        if quantity > item.product.stock:
            raise DomainError(400, f"Доступно только {item.product.stock} шт.")
        item.quantity = quantity
        await self.session.commit()
        return await self.show(user_id)

    async def delete_item(self, user_id: int, item_id: int) -> None:
        item = await self._owned_item(user_id, item_id)
        await self.session.delete(item)
        await self.session.commit()

    async def _owned_item(self, user_id: int, item_id: int) -> CartItem:
        result = await self.session.execute(
            select(CartItem)
            .join(Cart)
            .where(CartItem.id == item_id, Cart.user_id == user_id)
            .options(selectinload(CartItem.product))
        )
        item = result.scalar_one_or_none()
        if item is None:
            raise DomainError(404, "Позиция корзины не найдена")
        return item
