# Car Shop API — автосалон на FastAPI

REST API автосалона: каталог автомобилей, пользователи и роли, корзина, атомарное оформление заказов, тестовые платежи и идемпотентный webhook. Реализованы JWT access/refresh, фильтры, сортировка, пагинация, PostgreSQL и Docker Compose.

## Технологии

Python 3.12, FastAPI, Pydantic v2, PostgreSQL 17, SQLAlchemy 2.0 AsyncSession, asyncpg, Alembic, PyJWT, Argon2, Pytest, HTTPX, Docker Compose.

## Быстрый запуск

Требуется Docker Desktop с Docker Compose.

```bash
cp .env.example .env
```

На Windows PowerShell: `Copy-Item .env.example .env`.

Перед реальным развёртыванием замените `JWT_SECRET_KEY`, `WEBHOOK_SECRET` и пароль администратора в `.env`.

```bash
docker compose up --build
```

Контейнер `api` автоматически применяет миграции и запускает сервер. После запуска:

- API: http://localhost:8000/api/v1/health
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json

Загрузить администратора и четыре автомобиля Audi, BMW, Volkswagen и Skoda:

```bash
docker compose exec api python -m app.seed
```

Данные администратора по умолчанию: `admin@example.com` / `Admin12345!`. Повторный seed не дублирует записи.

Остановка:

```bash
docker compose down
```

Полное удаление данных БД: `docker compose down -v`.

## Тесты

Тесты используют отдельную базу `shop_test`, автоматически создаваемую при первом запуске PostgreSQL. Основная база не очищается.

```bash
docker compose --profile test run --build --rm test
```

Покрыты регистрация и уникальный email, вход/refresh/профиль, права администратора, фильтры и пагинация, операции с корзиной, превышение остатка, оформление и очистка корзины, полный откат при ошибке, чужие заказы, гонка двух оформлений, успешная и неуспешная оплата, повторный и конфликтующий callback, секрет webhook.

Локальный запуск без Docker для приложения (нужен запущенный PostgreSQL):

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

Для локальных тестов создайте базу `shop_test` и укажите `TEST_DATABASE_URL`, затем выполните `pytest`. Тестовый URL обязан заканчиваться на `_test`.

## Переменные окружения

| Переменная | Назначение | Значение по умолчанию |
|---|---|---|
| `APP_NAME` | Название приложения | `Car Shop API` |
| `DATABASE_URL` | Async PostgreSQL DSN | `postgresql+asyncpg://shop:shop@localhost:5432/shop` |
| `TEST_DATABASE_URL` | Отдельная тестовая БД | `postgresql+asyncpg://shop:shop@localhost:5432/shop_test` |
| `JWT_SECRET_KEY` | Секрет подписи JWT | обязательно заменить |
| `JWT_ALGORITHM` | Алгоритм JWT | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Срок access token | `30` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Срок refresh token | `7` |
| `WEBHOOK_SECRET` | Секрет заголовка `X-Webhook-Secret` | обязательно заменить |
| `CORS_ORIGINS` | Источники через запятую | `http://localhost:3000` |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `ENVIRONMENT` | Название окружения | `development` |
| `DEBUG` | SQL echo | `false` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | Данные для seed администратора | см. `.env.example` |

Секреты читаются из окружения или локального `.env`; `.env` добавлен в `.gitignore`.

## Основной сценарий через HTTP

Ниже `BASE=http://localhost:8000/api/v1`.

### 1. Регистрация и вход

```bash
curl -X POST "$BASE/auth/register" \
  -H "Content-Type: application/json" \
  -d '{"name":"Ivan Petrov","email":"ivan@example.com","password":"Customer123!"}'

curl -X POST "$BASE/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"ivan@example.com","password":"Customer123!"}'
```

Ответ входа:

```json
{"access_token":"<ACCESS>","refresh_token":"<REFRESH>","token_type":"bearer"}
```

В дальнейших запросах используйте заголовок `Authorization: Bearer <ACCESS>`.

Обновление токенов:

```bash
curl -X POST "$BASE/auth/refresh" \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<REFRESH>"}'
```

Просмотр и редактирование профиля: `GET /users/me` и `PATCH /users/me` с JSON `{"name":"New Name"}`.

### 2. Каталог

После seed доступны Audi, BMW, Volkswagen и Skoda. Изображения автомобилей отдаются из `/static/images`:

```bash
curl "$BASE/products?page=1&size=10&min_price=900&max_price=1200&q=Audi&sort_by=price&order=asc"
curl "$BASE/products/1"
curl "$BASE/categories"
```

Параметры списка: `page >= 1`, `size = 1..100`, `category_id`, `min_price`, `max_price`, `q`, `sort_by=price|created_at`, `order=asc|desc`. Ответ содержит `items`, `total`, `page`, `size`, `pages`. Неактивные товары публично не выдаются.

Административный вход выполняется через `/auth/login` с учётными данными администратора. Примеры с токеном `<ADMIN>`:

```bash
curl -X POST "$BASE/admin/categories" \
  -H "Authorization: Bearer <ADMIN>" -H "Content-Type: application/json" \
  -d '{"name":"Кроссоверы","description":"Кроссоверы и внедорожники"}'

curl -X POST "$BASE/admin/products" \
  -H "Authorization: Bearer <ADMIN>" -H "Content-Type: application/json" \
  -d '{"name":"Audi Q7","description":"Полный привод, автомат","image_url":"/static/images/audi.jpg","price":"85000.00","sku":"CAR-AUDI-Q7","category_id":2,"stock":2,"is_active":true}'

curl -X PATCH "$BASE/admin/products/1" \
  -H "Authorization: Bearer <ADMIN>" -H "Content-Type: application/json" \
  -d '{"price":"1150.00","stock":4}'

curl -X DELETE "$BASE/admin/products/1" -H "Authorization: Bearer <ADMIN>"
```

`DELETE` товара выполняет деактивацию. Категория с товарами также деактивируется, пустая категория удаляется.

### 3. Корзина

```bash
curl "$BASE/cart" -H "Authorization: Bearer <ACCESS>"
curl -X POST "$BASE/cart/items" \
  -H "Authorization: Bearer <ACCESS>" -H "Content-Type: application/json" \
  -d '{"product_id":1,"quantity":2}'
curl -X PATCH "$BASE/cart/items/1" \
  -H "Authorization: Bearer <ACCESS>" -H "Content-Type: application/json" \
  -d '{"quantity":3}'
curl -X DELETE "$BASE/cart/items/1" -H "Authorization: Bearer <ACCESS>"
```

При добавлении того же товара количества суммируются. Цена позиции, subtotal и общая сумма вычисляются из актуальных данных БД.

### 4. Заказ

```bash
curl -X POST "$BASE/orders" \
  -H "Authorization: Bearer <ACCESS>" -H "Content-Type: application/json" \
  -d '{"contact_name":"Ivan Petrov","phone":"+79991234567","contact_email":"ivan@example.com","delivery_address":"Moscow, Lenina street, 1"}'

curl "$BASE/orders?page=1&size=20" -H "Authorization: Bearer <ACCESS>"
curl "$BASE/orders/1" -H "Authorization: Bearer <ACCESS>"
```

При оформлении сервер блокирует корзину и товары, проверяет активность и остатки, использует текущие цены, списывает остатки и очищает корзину в одной транзакции. Начальный статус — `awaiting_payment`.

Администратор получает все заказы через `GET /admin/orders`, детали через `GET /admin/orders/{id}` и меняет статус через `PATCH /admin/orders/{id}/status`. Допустимые статусы: `new`, `awaiting_payment`, `paid`, `processing`, `shipped`, `completed`, `cancelled`; недопустимые переходы возвращают 409.

### 5. Тестовая оплата

```bash
curl -X POST "$BASE/payments" \
  -H "Authorization: Bearer <ACCESS>" -H "Content-Type: application/json" \
  -d '{"order_id":1}'
```

Скопируйте `provider_payment_id` из ответа и вызовите callback:

```bash
curl -X POST "$BASE/payments/webhook" \
  -H "Content-Type: application/json" -H "X-Webhook-Secret: test-webhook-secret" \
  -d '{"provider_payment_id":"<UUID>","status":"succeeded"}'
```

Допустимы `succeeded` и `failed`. Повтор callback с тем же статусом безопасен. Попытка изменить финальный результат возвращает 409. При `failed` заказ отменяется, зарезервированные остатки возвращаются. Webhook публичен для JWT, но защищён отдельным секретом провайдера.

## Маршруты

Все маршруты имеют префикс `/api/v1`.

| Метод | Маршрут | Доступ |
|---|---|---|
| POST | `/auth/register`, `/auth/login`, `/auth/refresh` | Публично |
| GET, PATCH | `/users/me` | Пользователь |
| GET | `/categories`, `/products`, `/products/{id}` | Публично |
| GET, POST, PATCH, DELETE | `/admin/categories[/{id}]`, `/admin/products[/{id}]` | Admin |
| GET, POST | `/cart` | Пользователь |
| POST | `/cart/items` | Пользователь |
| PATCH, DELETE | `/cart/items/{item_id}` | Владелец |
| GET, POST | `/orders` | Пользователь |
| GET | `/orders/{id}` | Владелец |
| GET, PATCH | `/admin/orders[/{id}]`, `/admin/orders/{id}/status` | Admin |
| POST | `/payments` | Владелец заказа |
| POST | `/payments/webhook` | Секрет провайдера |
| GET | `/health` | Публично |

Полный контракт, параметры и схемы ответов доступны в Swagger UI.

## Структура проекта

```text
app/
  main.py
  core/          конфигурация и безопасность
  db/            Base, engine и AsyncSession
  models/        ORM-модели
  schemas/       Pydantic-контракты
  api/v1/        HTTP endpoints
  services/      бизнес-логика и транзакции
  repositories/  отдельные запросы к данным
  seed.py        тестовые данные
alembic/         окружение и миграции
tests/           интеграционные HTTP/API-тесты
docs/            ER-диаграмма и архитектура
Dockerfile
docker-compose.yml
.env.example
```

- [ER-диаграмма](docs/er.md)
- [Архитектура и известные ограничения](docs/architecture.md)

## Коды ошибок

Ошибки возвращаются в формате `{"detail":"..."}`: 400 — нарушение бизнес-правила, 401 — отсутствует/недействителен JWT или webhook-секрет, 403 — недостаточно роли, 404 — объект не найден или скрыт проверкой владельца, 409 — конфликт уникальности, остатка или состояния, 422 — ошибка Pydantic/Query. Финансовые значения, пароли и токены клиентом не доверяются и не записываются в журнал.
