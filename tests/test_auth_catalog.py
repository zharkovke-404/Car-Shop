from httpx import AsyncClient

from tests.helpers import (
    admin_token,
    bearer,
    create_category,
    create_product,
    login_user,
    register_user,
)


async def test_registration_and_duplicate_email(client: AsyncClient):
    user = await register_user(client)
    assert user["email"] == "customer@example.com"
    assert user["role"] == "customer"
    assert "password" not in user
    assert "password_hash" not in user

    response = await client.post(
        "/api/v1/auth/register",
        json={"name": "Duplicate", "email": "customer@example.com", "password": "Another123!"},
    )
    assert response.status_code == 409


async def test_login_refresh_and_profile(client: AsyncClient):
    await register_user(client)
    response = await client.post(
        "/api/v1/auth/login", json={"email": "customer@example.com", "password": "Customer123!"}
    )
    tokens = response.json()
    assert response.status_code == 200
    assert tokens["token_type"] == "bearer"

    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    profile = await client.patch(
        "/api/v1/users/me", json={"name": "Updated Name"}, headers=bearer(tokens["access_token"])
    )
    assert profile.status_code == 200
    assert profile.json()["name"] == "Updated Name"


async def test_customer_cannot_access_admin_routes(client: AsyncClient, admin_user):
    await register_user(client)
    token = await login_user(client)
    response = await client.post(
        "/api/v1/admin/products",
        json={
            "name": "Forbidden",
            "price": "10.00",
            "sku": "FORBIDDEN-1",
            "category_id": 1,
            "stock": 1,
        },
        headers=bearer(token),
    )
    assert response.status_code == 403


async def test_catalog_filters_pagination_and_inactive_products(client: AsyncClient, admin_user):
    token = await admin_token(client)
    category = await create_category(client, token)
    first = await create_product(
        client, token, category["id"], name="Audi A4", sku="CAR-AUDI-A4", price="100.00"
    )
    await create_product(
        client, token, category["id"], name="Audi Q5", sku="CAR-AUDI-Q5", price="200.00"
    )
    await create_product(
        client,
        token,
        category["id"],
        name="Audi A3",
        sku="CAR-AUDI-A3",
        price="300.00",
        is_active=False,
    )
    await create_product(
        client, token, category["id"], name="BMW X3", sku="CAR-BMW-X3", price="150.00"
    )

    response = await client.get(
        "/api/v1/products",
        params={"q": "Audi", "category_id": category["id"], "min_price": 50, "max_price": 250, "size": 1, "sort_by": "price", "order": "asc"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 2
    assert body["pages"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == first["id"]

    second_page = await client.get(
        "/api/v1/products", params={"q": "Audi", "size": 1, "page": 2, "sort_by": "price", "order": "asc"}
    )
    assert second_page.json()["items"][0]["sku"] == "CAR-AUDI-Q5"

    hidden = await client.get("/api/v1/products/3")
    assert hidden.status_code == 404
    image = await client.get("/static/images/audi.jpg")
    assert image.status_code == 200


async def test_soft_delete_preserves_product_record(client: AsyncClient, admin_user):
    token = await admin_token(client)
    category = await create_category(client, token)
    product = await create_product(client, token, category["id"])
    response = await client.delete(f"/api/v1/admin/products/{product['id']}", headers=bearer(token))
    assert response.status_code == 204
    admin_view = await client.get(f"/api/v1/admin/products/{product['id']}", headers=bearer(token))
    assert admin_view.status_code == 200
    assert admin_view.json()["is_active"] is False
    assert (await client.get(f"/api/v1/products/{product['id']}")).status_code == 404
