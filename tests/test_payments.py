from httpx import AsyncClient
from sqlalchemy import select

from app.models.product import Product
from tests.helpers import (
    add_cart_item,
    admin_token,
    bearer,
    create_category,
    create_order,
    create_product,
    login_user,
    register_user,
)


async def prepared_payment(client: AsyncClient, admin_user):
    await register_user(client)
    token = await login_user(client)
    admin = await admin_token(client)
    category = await create_category(client, admin)
    product = await create_product(client, admin, category["id"], stock=5)
    await add_cart_item(client, token, product["id"], 2)
    order = await create_order(client, token)
    response = await client.post("/api/v1/payments", json={"order_id": order["id"]}, headers=bearer(token))
    assert response.status_code == 201, response.text
    return token, product, order, response.json()


async def test_repeated_successful_callback_is_idempotent(client: AsyncClient, admin_user, db_session):
    token, product, order, payment = await prepared_payment(client, admin_user)
    payload = {"provider_payment_id": payment["provider_payment_id"], "status": "succeeded"}
    headers = {"X-Webhook-Secret": "test-webhook-secret"}

    first = await client.post("/api/v1/payments/webhook", json=payload, headers=headers)
    second = await client.post("/api/v1/payments/webhook", json=payload, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["status"] == second.json()["status"] == "succeeded"
    assert first.json()["updated_at"] == second.json()["updated_at"]

    order_view = await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(token))
    assert order_view.json()["status"] == "paid"
    assert await db_session.scalar(select(Product.stock).where(Product.id == product["id"])) == 3

    conflicting = await client.post(
        "/api/v1/payments/webhook",
        json={"provider_payment_id": payment["provider_payment_id"], "status": "failed"},
        headers=headers,
    )
    assert conflicting.status_code == 409
    assert (await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(token))).json()["status"] == "paid"


async def test_failed_payment_cancels_order_and_restores_stock(client: AsyncClient, admin_user, db_session):
    token, product, order, payment = await prepared_payment(client, admin_user)
    response = await client.post(
        "/api/v1/payments/webhook",
        json={"provider_payment_id": payment["provider_payment_id"], "status": "failed"},
        headers={"X-Webhook-Secret": "test-webhook-secret"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert (await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(token))).json()["status"] == "cancelled"
    assert await db_session.scalar(select(Product.stock).where(Product.id == product["id"])) == 5


async def test_webhook_requires_secret(client: AsyncClient, admin_user):
    _, _, _, payment = await prepared_payment(client, admin_user)
    response = await client.post(
        "/api/v1/payments/webhook",
        json={"provider_payment_id": payment["provider_payment_id"], "status": "succeeded"},
        headers={"X-Webhook-Secret": "wrong"},
    )
    assert response.status_code == 401
