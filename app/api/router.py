from fastapi import APIRouter

from app.api.v1 import auth, cart, categories, orders, payments, products, users


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(categories.public_router)
api_router.include_router(categories.admin_router)
api_router.include_router(products.public_router)
api_router.include_router(products.admin_router)
api_router.include_router(cart.router)
api_router.include_router(orders.router)
api_router.include_router(orders.admin_router)
api_router.include_router(payments.router)


@api_router.get("/health", tags=["Служебные"], summary="Проверка доступности API")
async def health() -> dict[str, str]:
    return {"status": "ok"}
