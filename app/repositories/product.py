from decimal import Decimal

from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.product import Product


class ProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list(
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
        query: Select = select(Product).options(selectinload(Product.category))
        if not include_inactive:
            query = query.where(Product.is_active.is_(True))
        if category_id is not None:
            query = query.where(Product.category_id == category_id)
        if min_price is not None:
            query = query.where(Product.price >= min_price)
        if max_price is not None:
            query = query.where(Product.price <= max_price)
        if search:
            pattern = f"%{search.strip()}%"
            query = query.where(or_(Product.name.ilike(pattern), Product.description.ilike(pattern)))
        count_query = select(func.count()).select_from(query.order_by(None).subquery())
        total = await self.session.scalar(count_query) or 0
        sort_column = Product.price if sort_by == "price" else Product.created_at
        sort_expression = sort_column.asc() if order == "asc" else sort_column.desc()
        query = query.order_by(sort_expression, Product.id).offset((page - 1) * size).limit(size)
        result = await self.session.execute(query)
        return list(result.scalars().unique()), total
