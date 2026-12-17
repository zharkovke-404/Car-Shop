from fastapi import APIRouter, status

from app.api.deps import AdminUser, SessionDep
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.services.catalog import CatalogService


public_router = APIRouter(prefix="/categories", tags=["Категории"])
admin_router = APIRouter(prefix="/admin/categories", tags=["Администрирование: категории"])


@public_router.get("", response_model=list[CategoryOut], summary="Активные категории")
async def list_categories(session: SessionDep):
    return await CatalogService(session).list_categories()


@admin_router.get("", response_model=list[CategoryOut], summary="Все категории")
async def admin_list_categories(session: SessionDep, _: AdminUser):
    return await CatalogService(session).list_categories(include_inactive=True)


@admin_router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED, summary="Создать категорию")
async def create_category(data: CategoryCreate, session: SessionDep, _: AdminUser):
    return await CatalogService(session).create_category(data)


@admin_router.patch("/{category_id}", response_model=CategoryOut, summary="Изменить категорию")
async def update_category(category_id: int, data: CategoryUpdate, session: SessionDep, _: AdminUser):
    return await CatalogService(session).update_category(category_id, data)


@admin_router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить или деактивировать категорию")
async def delete_category(category_id: int, session: SessionDep, _: AdminUser):
    await CatalogService(session).delete_category(category_id)
