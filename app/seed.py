import asyncio
from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.category import Category
from app.models.product import Product
from app.models.user import User


async def seed() -> None:
    async with SessionLocal() as session:
        async with session.begin():
            admin = await session.scalar(select(User).where(User.email == settings.admin_email.lower()))
            if admin is None:
                session.add(
                    User(
                        name=settings.admin_name,
                        email=settings.admin_email.lower(),
                        password_hash=hash_password(settings.admin_password),
                        role="admin",
                    )
                )
            category = await session.scalar(select(Category).where(Category.name == "Автомобили"))
            if category is None:
                category = Category(name="Автомобили", description="Новые автомобили в наличии и под заказ")
                session.add(category)
                await session.flush()
            products = [
                Product(
                    name="Audi",
                    description="Автомобиль в наличии",
                    image_url="/static/images/audi.jpg",
                    price=Decimal("1000.00"),
                    sku="CAR-AUDI",
                    category_id=category.id,
                    stock=5,
                ),
                Product(
                    name="BMW",
                    description="Автомобиль в наличии",
                    image_url="/static/images/bmw.jpg",
                    price=Decimal("1200.00"),
                    sku="CAR-BMW",
                    category_id=category.id,
                    stock=3,
                ),
                Product(
                    name="VW",
                    description="Автомобиль в наличии",
                    image_url="/static/images/vw.jpg",
                    price=Decimal("900.00"),
                    sku="CAR-VW",
                    category_id=category.id,
                    stock=8,
                ),
                Product(
                    name="Skoda",
                    description="Под заказ",
                    image_url="/static/images/skoda.jpg",
                    price=Decimal("950.00"),
                    sku="CAR-SKODA",
                    category_id=category.id,
                    stock=4,
                ),
            ]
            for product in products:
                if await session.scalar(select(Product).where(Product.sku == product.sku)) is None:
                    session.add(product)
    print(f"Тестовые данные готовы. Администратор: {settings.admin_email}")


if __name__ == "__main__":
    asyncio.run(seed())
