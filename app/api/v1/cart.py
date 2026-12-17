from fastapi import APIRouter, status

from app.api.deps import CurrentUser, SessionDep
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartOut
from app.services.cart import CartService


router = APIRouter(prefix="/cart", tags=["Корзина"])


@router.get("", response_model=CartOut, summary="Получить собственную корзину с актуальными ценами")
async def get_cart(user: CurrentUser, session: SessionDep):
    return await CartService(session).show(user.id)


@router.post("", response_model=CartOut, summary="Создать или получить собственную корзину")
async def create_cart(user: CurrentUser, session: SessionDep):
    await CartService(session).get_or_create(user.id)
    return await CartService(session).show(user.id)


@router.post("/items", response_model=CartOut, status_code=status.HTTP_201_CREATED, summary="Добавить товар")
async def add_item(data: CartItemAdd, user: CurrentUser, session: SessionDep):
    return await CartService(session).add_item(user.id, data.product_id, data.quantity)


@router.patch("/items/{item_id}", response_model=CartOut, summary="Изменить количество товара")
async def update_item(item_id: int, data: CartItemUpdate, user: CurrentUser, session: SessionDep):
    return await CartService(session).update_item(user.id, item_id, data.quantity)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить позицию")
async def delete_item(item_id: int, user: CurrentUser, session: SessionDep):
    await CartService(session).delete_item(user.id, item_id)
