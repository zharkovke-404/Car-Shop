from decimal import Decimal
from math import ceil
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import AdminUser, SessionDep
from app.schemas.product import ProductCreate, ProductList, ProductOut, ProductUpdate, SortField, SortOrder
from app.services.catalog import CatalogService


public_router = APIRouter(prefix="/products", tags=["Каталог"])
admin_router = APIRouter(prefix="/admin/products", tags=["Администрирование: товары"])

Page = Annotated[int, Query(ge=1, description="Номер страницы")]
Size = Annotated[int, Query(ge=1, le=100, description="Количество элементов на странице")]


async def product_list(
    session: SessionDep,
    page: int,
    size: int,
    category_id: int | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    q: str | None,
    sort_by: str,
    order: str,
    include_inactive: bool,
) -> ProductList:
    items, total = await CatalogService(session).list_products(
        page=page,
        size=size,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        search=q,
        sort_by=sort_by,
        order=order,
        include_inactive=include_inactive,
    )
    return ProductList(items=items, total=total, page=page, size=size, pages=ceil(total / size) if total else 0)


@public_router.get("", response_model=ProductList, summary="Каталог с фильтрами, сортировкой и пагинацией")
async def list_products(
    session: SessionDep,
    page: Page = 1,
    size: Size = 20,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    q: Annotated[str | None, Query(max_length=200, description="Поиск по названию и описанию")] = None,
    sort_by: SortField = "created_at",
    order: SortOrder = "desc",
):
    return await product_list(session, page, size, category_id, min_price, max_price, q, sort_by, order, False)


@public_router.get("/{product_id}", response_model=ProductOut, summary="Публичная карточка активного товара")
async def get_product(product_id: int, session: SessionDep):
    return await CatalogService(session).get_product(product_id)


@admin_router.get("", response_model=ProductList, summary="Все товары, включая неактивные")
async def admin_list_products(
    session: SessionDep,
    _: AdminUser,
    page: Page = 1,
    size: Size = 20,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    min_price: Annotated[Decimal | None, Query(ge=0)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0)] = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    sort_by: SortField = "created_at",
    order: SortOrder = "desc",
):
    return await product_list(session, page, size, category_id, min_price, max_price, q, sort_by, order, True)


@admin_router.get("/{product_id}", response_model=ProductOut, summary="Карточка любого товара")
async def admin_get_product(product_id: int, session: SessionDep, _: AdminUser):
    return await CatalogService(session).get_product(product_id, include_inactive=True)


@admin_router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED, summary="Создать товар")
async def create_product(data: ProductCreate, session: SessionDep, _: AdminUser):
    return await CatalogService(session).create_product(data)


@admin_router.patch("/{product_id}", response_model=ProductOut, summary="Изменить товар")
async def update_product(product_id: int, data: ProductUpdate, session: SessionDep, _: AdminUser):
    return await CatalogService(session).update_product(product_id, data)


@admin_router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Деактивировать товар")
async def delete_product(product_id: int, session: SessionDep, _: AdminUser):
    await CatalogService(session).delete_product(product_id)
