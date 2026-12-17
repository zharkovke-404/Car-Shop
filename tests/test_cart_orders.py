import asyncio

from httpx import AsyncClient
from sqlalchemy import func, select

from app.models.order import Order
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


async def setup_customer_and_product(client: AsyncClient, admin_user):
    await register_user(client)
    customer_token = await login_user(client)
    token = await admin_token(client)
    category = await create_category(client, token)
    product = await create_product(client, token, category["id"], stock=5, price="120.50")
    return customer_token, token, product


async def test_cart_add_update_and_delete(client: AsyncClient, admin_user):
    token, _, product = await setup_customer_and_product(client, admin_user)
    cart = await add_cart_item(client, token, product["id"], 2)
    assert cart["total"] == "241.00"
    assert cart["items"][0]["subtotal"] == "241.00"
    item_id = cart["items"][0]["id"]

    response = await client.patch(
        f"/api/v1/cart/items/{item_id}", json={"quantity": 3}, headers=bearer(token)
    )
    assert response.status_code == 200
    assert response.json()["items"][0]["quantity"] == 3
    assert response.json()["total"] == "361.50"

    deleted = await client.delete(f"/api/v1/cart/items/{item_id}", headers=bearer(token))
    assert deleted.status_code == 204
    assert (await client.get("/api/v1/cart", headers=bearer(token))).json()["items"] == []


async def test_cannot_add_more_than_stock_or_inactive_product(client: AsyncClient, admin_user):
    token, admin, product = await setup_customer_and_product(client, admin_user)
    response = await client.post(
        "/api/v1/cart/items", json={"product_id": product["id"], "quantity": 6}, headers=bearer(token)
    )
    assert response.status_code == 400

    await client.patch(
        f"/api/v1/admin/products/{product['id']}", json={"is_active": False}, headers=bearer(admin)
    )
    inactive = await client.post(
        "/api/v1/cart/items", json={"product_id": product["id"], "quantity": 1}, headers=bearer(token)
    )
    assert inactive.status_code == 400


async def test_order_created_atomically_and_cart_cleared(client: AsyncClient, admin_user, db_session):
    token, _, product = await setup_customer_and_product(client, admin_user)
    await add_cart_item(client, token, product["id"], 2)
    order = await create_order(client, token)

    assert order["status"] == "awaiting_payment"
    assert order["total"] == "241.00"
    assert order["items"][0]["unit_price"] == "120.50"
    assert order["items"][0]["product_name"] == product["name"]
    assert (await client.get("/api/v1/cart", headers=bearer(token))).json()["items"] == []
    assert await db_session.scalar(select(Product.stock).where(Product.id == product["id"])) == 3


async def test_insufficient_stock_rolls_back_entire_order(client: AsyncClient, admin_user, db_session):
    token, admin, first = await setup_customer_and_product(client, admin_user)
    category_id = first["category_id"]
    second = await create_product(
        client, admin, category_id, name="Second", sku="SECOND-1", price="50.00", stock=1
    )
    await add_cart_item(client, token, first["id"], 2)
    await add_cart_item(client, token, second["id"], 1)
    updated = await client.patch(
        f"/api/v1/admin/products/{second['id']}", json={"stock": 0}, headers=bearer(admin)
    )
    assert updated.status_code == 200

    response = await client.post(
        "/api/v1/orders",
        json={
            "contact_name": "Ivan Petrov",
            "phone": "+79991234567",
            "contact_email": "customer@example.com",
            "delivery_address": "Moscow, Test street, 1",
        },
        headers=bearer(token),
    )
    assert response.status_code == 409
    cart = await client.get("/api/v1/cart", headers=bearer(token))
    assert len(cart.json()["items"]) == 2
    assert await db_session.scalar(select(Product.stock).where(Product.id == first["id"])) == 5
    assert await db_session.scalar(select(Product.stock).where(Product.id == second["id"])) == 0
    assert await db_session.scalar(select(func.count()).select_from(Order)) == 0


async def test_user_cannot_get_another_users_order(client: AsyncClient, admin_user):
    token, _, product = await setup_customer_and_product(client, admin_user)
    await add_cart_item(client, token, product["id"], 1)
    order = await create_order(client, token)

    await register_user(client, email="other@example.com")
    other_token = await login_user(client, email="other@example.com")
    response = await client.get(f"/api/v1/orders/{order['id']}", headers=bearer(other_token))
    assert response.status_code == 404
    own_list = await client.get("/api/v1/orders", headers=bearer(other_token))
    assert own_list.json()["total"] == 0


async def test_admin_lists_order_and_updates_status(client: AsyncClient, admin_user):
    customer_token, _, product = await setup_customer_and_product(client, admin_user)
    await add_cart_item(client, customer_token, product["id"], 1)
    order = await create_order(client, customer_token)

    admin_access = await admin_token(client)
    response = await client.get("/api/v1/admin/orders", headers=bearer(admin_access))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == order["id"]
    assert body["items"][0]["items"][0]["sku"] == product["sku"]

    processing = await client.patch(
        f"/api/v1/admin/orders/{order['id']}/status",
        json={"status": "processing"},
        headers=bearer(admin_access),
    )
    assert processing.status_code == 200
    assert processing.json()["status"] == "processing"

    invalid = await client.patch(
        f"/api/v1/admin/orders/{order['id']}/status",
        json={"status": "completed"},
        headers=bearer(admin_access),
    )
    assert invalid.status_code == 409

    customer_response = await client.get("/api/v1/admin/orders", headers=bearer(customer_token))
    assert customer_response.status_code == 403


async def test_concurrent_orders_do_not_oversell(client: AsyncClient, admin_user, db_session):
    first_token, _, product = await setup_customer_and_product(client, admin_user)
    await client.patch(
        f"/api/v1/admin/products/{product['id']}",
        json={"stock": 1},
        headers=bearer(await admin_token(client)),
    )
    await register_user(client, email="second@example.com")
    second_token = await login_user(client, email="second@example.com")
    await add_cart_item(client, first_token, product["id"], 1)
    await add_cart_item(client, second_token, product["id"], 1)

    payload = {
        "contact_name": "Ivan Petrov",
        "phone": "+79991234567",
        "contact_email": "customer@example.com",
        "delivery_address": "Moscow, Test street, 1",
    }
    responses = await asyncio.gather(
        client.post("/api/v1/orders", json=payload, headers=bearer(first_token)),
        client.post("/api/v1/orders", json=payload, headers=bearer(second_token)),
    )
    assert sorted(response.status_code for response in responses) == [201, 409]
    assert await db_session.scalar(select(Product.stock).where(Product.id == product["id"])) == 0
    assert await db_session.scalar(select(func.count()).select_from(Order)) == 1
