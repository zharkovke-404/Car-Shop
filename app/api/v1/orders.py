from math import ceil
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import AdminUser, CurrentUser, SessionDep
from app.schemas.order import OrderCreate, OrderList, OrderOut, OrderStatusUpdate
from app.services.order import OrderService


router = APIRouter(prefix="/orders", tags=["Заказы"])
admin_router = APIRouter(prefix="/admin/orders", tags=["Администрирование: заказы"])


def order_list(items, total: int, page: int, size: int) -> OrderList:
    return OrderList(items=items, total=total, page=page, size=size, pages=ceil(total / size) if total else 0)


@router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED, summary="Оформить заказ из корзины")
async def create_order(data: OrderCreate, user: CurrentUser, session: SessionDep):
    return await OrderService(session).create(user, data)


@router.get("", response_model=OrderList, summary="Список собственных заказов")
async def list_orders(
    user: CurrentUser,
    session: SessionDep,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    items, total = await OrderService(session).list(user, page=page, size=size)
    return order_list(items, total, page, size)


@router.get("/{order_id}", response_model=OrderOut, summary="Детали заказа с проверкой владельца")
async def get_order(order_id: int, user: CurrentUser, session: SessionDep):
    return await OrderService(session).get(order_id, user)


@admin_router.get("", response_model=OrderList, summary="Заказы всех пользователей")
async def admin_list_orders(
    user: AdminUser,
    session: SessionDep,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    items, total = await OrderService(session).list(user, page=page, size=size, is_admin=True, all_users=True)
    return order_list(items, total, page, size)


@admin_router.get("/{order_id}", response_model=OrderOut, summary="Любой заказ")
async def admin_get_order(order_id: int, user: AdminUser, session: SessionDep):
    return await OrderService(session).get(order_id, user, is_admin=True)


@admin_router.patch("/{order_id}/status", response_model=OrderOut, summary="Изменить статус заказа")
async def update_order_status(order_id: int, data: OrderStatusUpdate, _: AdminUser, session: SessionDep):
    return await OrderService(session).update_status(order_id, data.status)
