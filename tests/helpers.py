from httpx import AsyncClient


ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "Admin12345!"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def register_user(client: AsyncClient, email: str = "customer@example.com", password: str = "Customer123!"):
    response = await client.post(
        "/api/v1/auth/register", json={"name": "Test Customer", "email": email, "password": password}
    )
    assert response.status_code == 201, response.text
    return response.json()


async def login_user(
    client: AsyncClient, email: str = "customer@example.com", password: str = "Customer123!"
) -> str:
    response = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


async def admin_token(client: AsyncClient) -> str:
    return await login_user(client, ADMIN_EMAIL, ADMIN_PASSWORD)


async def create_category(client: AsyncClient, token: str, name: str = "Автомобили") -> dict:
    response = await client.post(
        "/api/v1/admin/categories", json={"name": name, "description": "Test category"}, headers=bearer(token)
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_product(
    client: AsyncClient,
    token: str,
    category_id: int,
    *,
    name: str = "Audi A4",
    sku: str = "CAR-AUDI-A4",
    price: str = "100.00",
    stock: int = 10,
    is_active: bool = True,
) -> dict:
    response = await client.post(
        "/api/v1/admin/products",
        json={
            "name": name,
            "description": f"Description of {name}",
            "price": price,
            "sku": sku,
            "category_id": category_id,
            "stock": stock,
            "is_active": is_active,
        },
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def add_cart_item(client: AsyncClient, token: str, product_id: int, quantity: int = 1) -> dict:
    response = await client.post(
        "/api/v1/cart/items", json={"product_id": product_id, "quantity": quantity}, headers=bearer(token)
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_order(client: AsyncClient, token: str) -> dict:
    response = await client.post(
        "/api/v1/orders",
        json={
            "contact_name": "Ivan Petrov",
            "phone": "+7 999 123-45-67",
            "contact_email": "customer@example.com",
            "delivery_address": "Moscow, Test street, 1",
        },
        headers=bearer(token),
    )
    assert response.status_code == 201, response.text
    return response.json()
