import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import settings
from app.services.exceptions import DomainError


logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "REST API автосалона: каталог автомобилей, корзина, атомарное оформление заказов "
        "и идемпотентная тестовая оплата. Все защищённые маршруты используют Bearer JWT."
    ),
    openapi_tags=[
        {"name": "Аутентификация"},
        {"name": "Каталог"},
        {"name": "Корзина"},
        {"name": "Заказы"},
        {"name": "Платежи"},
    ],
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Webhook-Secret"],
)
app.include_router(api_router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.exception_handler(DomainError)
async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
    if exc.status_code >= 500:
        logger.exception("Ошибка обработки %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
