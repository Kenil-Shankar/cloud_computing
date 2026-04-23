"""
LUXE FASHION STORE — Flask + Apache Cassandra Backend
=====================================================
Requirements:
  pip install flask flask-cors cassandra-driver

Run:
  python app.py

Cassandra Setup:
  cqlsh < schema.cql
"""

from flask import Flask, jsonify, request, abort
from flask_cors import CORS
from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider
from cassandra.query import dict_factory
from cassandra import ConsistencyLevel
import uuid
import hashlib
import os
from datetime import datetime, timezone
from functools import wraps
import jwt

app = Flask(__name__)
CORS(app)

# ── Config ──────────────────────────────────────────────────
CASSANDRA_HOSTS   = os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")
CASSANDRA_PORT    = int(os.getenv("CASSANDRA_PORT", 9042))
CASSANDRA_USER    = os.getenv("CASSANDRA_USER", "")
CASSANDRA_PASS    = os.getenv("CASSANDRA_PASS", "")
KEYSPACE          = "luxe_fashion"
JWT_SECRET        = os.getenv("JWT_SECRET", "change-me-in-production")

# ── Cassandra Connection ─────────────────────────────────────
def get_cluster():
    auth = PlainTextAuthProvider(CASSANDRA_USER, CASSANDRA_PASS) if CASSANDRA_USER else None
    cluster = Cluster(
        contact_points=CASSANDRA_HOSTS,
        port=CASSANDRA_PORT,
        auth_provider=auth,
    )
    return cluster

cluster = get_cluster()
session = cluster.connect(KEYSPACE)
session.row_factory = dict_factory

# Prepared statements
GET_PRODUCTS_BY_CATEGORY = session.prepare(
    "SELECT * FROM products WHERE category = ? LIMIT ?"
)
GET_PRODUCT_BY_ID = session.prepare(
    "SELECT * FROM products_by_id WHERE product_id = ?"
)
GET_CART = session.prepare(
    "SELECT * FROM carts WHERE user_id = ?"
)
INSERT_CART = session.prepare(
    "INSERT INTO carts (user_id, product_id, size, color, quantity, added_at) VALUES (?,?,?,?,?,?)"
)
DELETE_CART_ITEM = session.prepare(
    "DELETE FROM carts WHERE user_id = ? AND product_id = ? AND size = ? AND color = ?"
)
GET_ORDERS = session.prepare(
    "SELECT * FROM orders WHERE user_id = ? LIMIT 20"
)
GET_USER_BY_EMAIL = session.prepare(
    "SELECT * FROM users WHERE email = ? ALLOW FILTERING"
)
INSERT_USER = session.prepare(
    "INSERT INTO users (user_id, email, full_name, password_hash, created_at) VALUES (?,?,?,?,?)"
)
GET_REVIEWS = session.prepare(
    "SELECT * FROM reviews WHERE product_id = ? LIMIT 20"
)
INSERT_REVIEW = session.prepare(
    "INSERT INTO reviews (product_id, review_id, user_id, user_name, rating, title, body, created_at) VALUES (?,?,?,?,?,?,?,?)"
)

# ── Auth helpers ─────────────────────────────────────────────
def make_token(user_id: str, email: str) -> str:
    return jwt.encode({"sub": user_id, "email": email}, JWT_SECRET, algorithm="HS256")

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        if not token:
            abort(401, "Token required")
        try:
            payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
            request.user_id = payload["sub"]
            request.email   = payload["email"]
        except jwt.PyJWTError:
            abort(401, "Invalid token")
        return f(*args, **kwargs)
    return decorated

def hash_password(pw: str) -> str:
    return hashlib.sha256(pw.encode()).hexdigest()

# ── Routes ───────────────────────────────────────────────────

@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "cassandra": CASSANDRA_HOSTS})

# Products
@app.get("/api/products")
def get_products():
    category = request.args.get("category", "all")
    limit    = min(int(request.args.get("limit", 20)), 100)

    if category == "all":
        rows = []
        for cat in ["women", "men", "accessories", "shoes"]:
            rows += list(session.execute(GET_PRODUCTS_BY_CATEGORY, [cat, limit]))
    else:
        rows = list(session.execute(GET_PRODUCTS_BY_CATEGORY, [category, limit]))

    return jsonify({"products": rows, "total": len(rows)})

@app.get("/api/products/<product_id>")
def get_product(product_id):
    row = session.execute(GET_PRODUCT_BY_ID, [uuid.UUID(product_id)]).one()
    if not row:
        abort(404, "Product not found")
    return jsonify(row)

@app.get("/api/products/featured")
def get_featured():
    rows = list(session.execute(
        "SELECT * FROM products_by_id WHERE is_featured = true ALLOW FILTERING LIMIT 8"
    ))
    return jsonify({"products": rows})

# Search (basic — use Elasticsearch/Solr for production)
@app.get("/api/search")
def search():
    q = request.args.get("q", "").lower()
    if not q:
        return jsonify({"products": []})
    rows = list(session.execute("SELECT * FROM products_by_id LIMIT 200"))
    results = [r for r in rows if q in r["name"].lower() or q in (r.get("description","")).lower()]
    return jsonify({"products": results[:20]})

# Auth
@app.post("/api/auth/register")
def register():
    data = request.json or {}
    email     = data.get("email","").strip().lower()
    full_name = data.get("full_name","").strip()
    password  = data.get("password","")

    if not email or not password or not full_name:
        abort(400, "email, full_name and password required")

    existing = session.execute(GET_USER_BY_EMAIL, [email]).one()
    if existing:
        abort(409, "Email already registered")

    user_id = uuid.uuid4()
    session.execute(INSERT_USER, [
        user_id, email, full_name,
        hash_password(password),
        datetime.now(timezone.utc)
    ])
    token = make_token(str(user_id), email)
    return jsonify({"token": token, "user": {"id": str(user_id), "email": email, "full_name": full_name}}), 201

@app.post("/api/auth/login")
def login():
    data     = request.json or {}
    email    = data.get("email","").strip().lower()
    password = data.get("password","")

    user = session.execute(GET_USER_BY_EMAIL, [email]).one()
    if not user or user["password_hash"] != hash_password(password):
        abort(401, "Invalid credentials")

    # update last_login
    session.execute(
        "UPDATE users SET last_login = ? WHERE user_id = ?",
        [datetime.now(timezone.utc), user["user_id"]]
    )
    token = make_token(str(user["user_id"]), email)
    return jsonify({"token": token, "user": {
        "id": str(user["user_id"]), "email": email, "full_name": user["full_name"]
    }})

# Cart
@app.get("/api/cart")
@token_required
def get_cart():
    rows = list(session.execute(GET_CART, [uuid.UUID(request.user_id)]))
    return jsonify({"items": rows})

@app.post("/api/cart")
@token_required
def add_to_cart():
    data = request.json or {}
    session.execute(INSERT_CART, [
        uuid.UUID(request.user_id),
        uuid.UUID(data["product_id"]),
        data["size"],
        data.get("color",""),
        int(data.get("quantity", 1)),
        datetime.now(timezone.utc)
    ])
    return jsonify({"message": "Added to cart"}), 201

@app.delete("/api/cart")
@token_required
def remove_from_cart():
    data = request.json or {}
    session.execute(DELETE_CART_ITEM, [
        uuid.UUID(request.user_id),
        uuid.UUID(data["product_id"]),
        data["size"],
        data.get("color","")
    ])
    return jsonify({"message": "Removed"})

# Orders
@app.get("/api/orders")
@token_required
def get_orders():
    rows = list(session.execute(GET_ORDERS, [uuid.UUID(request.user_id)]))
    return jsonify({"orders": rows})

@app.post("/api/orders")
@token_required
def place_order():
    data     = request.json or {}
    order_id = uuid.uuid4()
    now      = datetime.now(timezone.utc)
    session.execute("""
        INSERT INTO orders (user_id, order_id, status, items, subtotal, shipping, tax, total, address, payment, created_at, updated_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """, [
        uuid.UUID(request.user_id), order_id, "pending",
        data.get("items", []),
        float(data.get("subtotal", 0)),
        float(data.get("shipping", 0)),
        float(data.get("tax", 0)),
        float(data.get("total", 0)),
        data.get("address", {}),
        data.get("payment", {}),
        now, now
    ])
    # Clear cart after order
    session.execute("DELETE FROM carts WHERE user_id = ?", [uuid.UUID(request.user_id)])
    return jsonify({"order_id": str(order_id), "status": "pending"}), 201

# Reviews
@app.get("/api/products/<product_id>/reviews")
def get_reviews(product_id):
    rows = list(session.execute(GET_REVIEWS, [uuid.UUID(product_id)]))
    return jsonify({"reviews": rows})

@app.post("/api/products/<product_id>/reviews")
@token_required
def add_review(product_id):
    data = request.json or {}
    session.execute(INSERT_REVIEW, [
        uuid.UUID(product_id),
        uuid.uuid4(),
        uuid.UUID(request.user_id),
        data.get("user_name","Anonymous"),
        int(data.get("rating", 5)),
        data.get("title",""),
        data.get("body",""),
        datetime.now(timezone.utc)
    ])
    return jsonify({"message": "Review added"}), 201

# Wishlist
@app.get("/api/wishlist")
@token_required
def get_wishlist():
    rows = list(session.execute("SELECT * FROM wishlists WHERE user_id = ?", [uuid.UUID(request.user_id)]))
    return jsonify({"items": rows})

@app.post("/api/wishlist/<product_id>")
@token_required
def toggle_wishlist(product_id):
    uid = uuid.UUID(request.user_id)
    pid = uuid.UUID(product_id)
    existing = session.execute(
        "SELECT * FROM wishlists WHERE user_id = ? AND product_id = ?", [uid, pid]
    ).one()
    if existing:
        session.execute("DELETE FROM wishlists WHERE user_id = ? AND product_id = ?", [uid, pid])
        return jsonify({"wishlisted": False})
    else:
        session.execute(
            "INSERT INTO wishlists (user_id, product_id, added_at) VALUES (?,?,?)",
            [uid, pid, datetime.now(timezone.utc)]
        )
        return jsonify({"wishlisted": True})

if __name__ == "__main__":
    app.run(debug=True, port=5000)
