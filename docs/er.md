# Схема базы данных

```mermaid
erDiagram
    USERS ||--o| CARTS : "имеет"
    USERS ||--o{ ORDERS : "оформляет"
    CARTS ||--o{ CART_ITEMS : "содержит"
    PRODUCTS ||--o{ CART_ITEMS : "добавлен в"
    CATEGORIES ||--o{ PRODUCTS : "группирует"
    ORDERS ||--|{ ORDER_ITEMS : "содержит"
    PRODUCTS |o--o{ ORDER_ITEMS : "снимок ссылается на"
    ORDERS ||--o| PAYMENTS : "оплачивается"

    USERS {
        int id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role "customer | admin"
        timestamptz created_at
    }
    CATEGORIES {
        int id PK
        varchar name UK
        varchar description
        bool is_active
    }
    PRODUCTS {
        int id PK
        varchar name
        text description
        varchar image_url
        numeric price
        varchar sku UK
        int category_id FK
        int stock
        bool is_active
        timestamptz created_at
    }
    CARTS {
        int id PK
        int user_id FK,UK
        timestamptz created_at
    }
    CART_ITEMS {
        int id PK
        int cart_id FK
        int product_id FK
        int quantity
    }
    ORDERS {
        int id PK
        int user_id FK
        varchar status
        varchar contact_name
        varchar phone
        varchar contact_email
        text delivery_address
        numeric total
        timestamptz created_at
        timestamptz updated_at
    }
    ORDER_ITEMS {
        int id PK
        int order_id FK
        int product_id FK "nullable, ON DELETE SET NULL"
        varchar product_name
        varchar sku
        numeric unit_price
        int quantity
    }
    PAYMENTS {
        int id PK
        uuid provider_payment_id UK
        int order_id FK,UK
        numeric amount
        varchar status "pending | succeeded | failed"
        timestamptz created_at
        timestamptz updated_at
    }
```

`cart_items(cart_id, product_id)` уникальны. Цена, название и артикул в `order_items` являются историческими снимками. Товары удаляются логически через `is_active = false`, поэтому история заказов сохраняется.
