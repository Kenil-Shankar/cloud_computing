# LUXE Fashion Store — Full-Stack E-Commerce
### Apache Cassandra + Flask + Vanilla JS

---

## Architecture

```
frontend/
  index.html          ← Complete SPA (HTML/CSS/JS)

backend/
  app.py              ← Flask REST API
  schema.cql          ← Cassandra keyspace + tables
  requirements.txt    ← Python dependencies
```

---

## Quick Start

### 1. Start Apache Cassandra
```bash
# macOS (Homebrew)
brew install cassandra && brew services start cassandra

# Docker
docker run -d -p 9042:9042 --name cassandra cassandra:5.0
```

### 2. Load the Schema
```bash
cqlsh < backend/schema.cql
```

### 3. Start the Backend
```bash
cd backend
pip install -r requirements.txt
python app.py
# → Running on http://localhost:5000
```

### 4. Open the Frontend
```bash
# Simply open in browser
open frontend/index.html

# Or serve with Python
cd frontend && python -m http.server 3000
```

---

## Cassandra Data Model

| Table | Partition Key | Purpose |
|-------|--------------|---------|
| `products` | `(category)` | Browse by category, sorted by date |
| `products_by_id` | `product_id` | Fast lookup by ID |
| `users` | `user_id` | User accounts |
| `carts` | `user_id` | Per-user shopping cart |
| `orders` | `(user_id)` | Order history |
| `orders_by_id` | `order_id` | Order lookup |
| `reviews` | `(product_id)` | Product reviews |
| `wishlists` | `user_id` | Saved items |

---

## REST API Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/products?category=women` | — | List products |
| GET | `/api/products/:id` | — | Get product |
| GET | `/api/search?q=silk` | — | Search |
| POST | `/api/auth/register` | — | Register |
| POST | `/api/auth/login` | — | Login |
| GET | `/api/cart` | ✓ | Get cart |
| POST | `/api/cart` | ✓ | Add to cart |
| DELETE | `/api/cart` | ✓ | Remove item |
| GET | `/api/orders` | ✓ | Order history |
| POST | `/api/orders` | ✓ | Place order |
| GET | `/api/products/:id/reviews` | — | Get reviews |
| POST | `/api/products/:id/reviews` | ✓ | Add review |
| POST | `/api/wishlist/:id` | ✓ | Toggle wishlist |

---

## Environment Variables

```bash
CASSANDRA_HOSTS=127.0.0.1     # Comma-separated
CASSANDRA_PORT=9042
CASSANDRA_USER=                # Leave blank for no auth
CASSANDRA_PASS=
JWT_SECRET=your-secret-here
```

---

## Why Cassandra?

- **Product catalog** → Partition by category for O(1) reads  
- **Cart & Wishlist** → Partition by user_id for instant access  
- **Orders** → Time-series clustering for fast history queries  
- **Reviews** → Partition by product, clustered by time  
- **Horizontal scale** → Add nodes as inventory grows with zero downtime  
