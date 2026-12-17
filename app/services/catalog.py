from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.category import Category
from app.models.product import Product
from app.repositories.product import ProductRepository
from app.schemas.category import CategoryCreate, CategoryUpdate
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.exceptions import DomainError


class CatalogService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.products = ProductRepository(session)

    async def list_categories(self, include_inactive: bool = False) -> list[Category]:
        query = select(Category).order_by(Category.name)
        if not include_inactive:
            query = query.where(Category.is_active.is_(True))
        result = await self.session.execute(query)
        return list(result.scalars())

    async def create_category(self, data: CategoryCreate) -> Category:
        category = Category(**data.model_dump())
        self.session.add(category)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Категория с таким названием уже существует") from exc
        await self.session.refresh(category)
        return category

    async def get_category(self, category_id: int) -> Category:
        category = await self.session.get(Category, category_id)
        if category is None:
            raise DomainError(404, "Категория не найдена")
        return category

    async def update_category(self, category_id: int, data: CategoryUpdate) -> Category:
        category = await self.get_category(category_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(category, field, value)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Категория с таким названием уже существует") from exc
        await self.session.refresh(category)
        return category

    async def delete_category(self, category_id: int) -> None:
        category = await self.get_category(category_id)
        product_count = await self.session.scalar(
            select(func.count()).select_from(Product).where(Product.category_id == category_id)
        )
        if product_count:
            category.is_active = False
        else:
            await self.session.delete(category)
        await self.session.commit()

    async def create_product(self, data: ProductCreate) -> Product:
        category = await self.get_category(data.category_id)
        if not category.is_active:
            raise DomainError(400, "Нельзя добавить товар в неактивную категорию")
        product = Product(**data.model_dump())
        self.session.add(product)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Товар с таким SKU уже существует") from exc
        return await self.get_product(product.id, include_inactive=True)

    async def get_product(self, product_id: int, include_inactive: bool = False) -> Product:
        query = select(Product).options(selectinload(Product.category)).where(Product.id == product_id)
        if not include_inactive:
            query = query.where(Product.is_active.is_(True))
        product = (await self.session.execute(query)).scalar_one_or_none()
        if product is None:
            raise DomainError(404, "Товар не найден")
        return product

    async def update_product(self, product_id: int, data: ProductUpdate) -> Product:
        product = await self.get_product(product_id, include_inactive=True)
        changes = data.model_dump(exclude_unset=True)
        if "category_id" in changes:
            await self.get_category(changes["category_id"])
        for field, value in changes.items():
            setattr(product, field, value)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DomainError(409, "Товар с таким SKU уже существует") from exc
        return await self.get_product(product_id, include_inactive=True)

    async def delete_product(self, product_id: int) -> None:
        product = await self.get_product(product_id, include_inactive=True)
        product.is_active = False
        await self.session.commit()

    async def list_products(
        self,
        *,
        page: int,
        size: int,
        category_id: int | None,
        min_price: Decimal | None,
        max_price: Decimal | None,
        search: str | None,
        sort_by: str,
        order: str,
        include_inactive: bool = False,
    ) -> tuple[list[Product], int]:
        if min_price is not None and max_price is not None and min_price > max_price:
            raise DomainError(400, "min_price не может быть больше max_price")
        return await self.products.list(
            page=page,
            size=size,
            category_id=category_id,
            min_price=min_price,
            max_price=max_price,
            search=search,
            sort_by=sort_by,
            order=order,
            include_inactive=include_inactive,
        )
