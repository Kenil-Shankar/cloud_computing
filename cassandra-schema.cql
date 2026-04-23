-- ============================================================
--  LUXE FASHION STORE — Apache Cassandra Schema
-- ============================================================

CREATE KEYSPACE IF NOT EXISTS luxe_fashion
  WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 3
  };

USE luxe_fashion;

-- Products table (partitioned by category for fast browsing)
CREATE TABLE IF NOT EXISTS products (
  product_id   UUID,
  category     TEXT,
  name         TEXT,
  brand        TEXT,
  description  TEXT,
  price        DECIMAL,
  sale_price   DECIMAL,
  images       LIST<TEXT>,
  sizes        LIST<TEXT>,
  colors       LIST<TEXT>,
  tags         SET<TEXT>,
  stock        MAP<TEXT, INT>,   -- size -> quantity
  rating       FLOAT,
  review_count INT,
  is_featured  BOOLEAN,
  created_at   TIMESTAMP,
  PRIMARY KEY ((category), created_at, product_id)
) WITH CLUSTERING ORDER BY (created_at DESC, product_id ASC);

-- Product lookup by ID
CREATE TABLE IF NOT EXISTS products_by_id (
  product_id   UUID PRIMARY KEY,
  category     TEXT,
  name         TEXT,
  brand        TEXT,
  description  TEXT,
  price        DECIMAL,
  sale_price   DECIMAL,
  images       LIST<TEXT>,
  sizes        LIST<TEXT>,
  colors       LIST<TEXT>,
  tags         SET<TEXT>,
  stock        MAP<TEXT, INT>,
  rating       FLOAT,
  review_count INT,
  is_featured  BOOLEAN,
  created_at   TIMESTAMP
);

-- Users table
CREATE TABLE IF NOT EXISTS users (
  user_id      UUID PRIMARY KEY,
  email        TEXT,
  full_name    TEXT,
  password_hash TEXT,
  phone        TEXT,
  avatar_url   TEXT,
  created_at   TIMESTAMP,
  last_login   TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ON users (email);

-- User addresses
CREATE TABLE IF NOT EXISTS user_addresses (
  user_id    UUID,
  address_id UUID,
  label      TEXT,   -- "Home", "Work", etc.
  full_name  TEXT,
  street     TEXT,
  city       TEXT,
  state      TEXT,
  zip        TEXT,
  country    TEXT,
  is_default BOOLEAN,
  PRIMARY KEY (user_id, address_id)
);

-- Shopping cart (per user session)
CREATE TABLE IF NOT EXISTS carts (
  user_id    UUID,
  product_id UUID,
  size       TEXT,
  color      TEXT,
  quantity   INT,
  added_at   TIMESTAMP,
  PRIMARY KEY (user_id, product_id, size, color)
);

-- Orders table
CREATE TABLE IF NOT EXISTS orders (
  user_id    UUID,
  order_id   UUID,
  status     TEXT,   -- pending, confirmed, shipped, delivered, cancelled
  items      LIST<FROZEN<MAP<TEXT, TEXT>>>,
  subtotal   DECIMAL,
  shipping   DECIMAL,
  tax        DECIMAL,
  total      DECIMAL,
  address    FROZEN<MAP<TEXT, TEXT>>,
  payment    FROZEN<MAP<TEXT, TEXT>>,
  created_at TIMESTAMP,
  updated_at TIMESTAMP,
  PRIMARY KEY ((user_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

-- Orders lookup by ID
CREATE TABLE IF NOT EXISTS orders_by_id (
  order_id   UUID PRIMARY KEY,
  user_id    UUID,
  status     TEXT,
  items      LIST<FROZEN<MAP<TEXT, TEXT>>>,
  subtotal   DECIMAL,
  shipping   DECIMAL,
  tax        DECIMAL,
  total      DECIMAL,
  address    FROZEN<MAP<TEXT, TEXT>>,
  payment    FROZEN<MAP<TEXT, TEXT>>,
  created_at TIMESTAMP,
  updated_at TIMESTAMP
);

-- Product reviews
CREATE TABLE IF NOT EXISTS reviews (
  product_id UUID,
  review_id  UUID,
  user_id    UUID,
  user_name  TEXT,
  rating     INT,
  title      TEXT,
  body       TEXT,
  created_at TIMESTAMP,
  PRIMARY KEY ((product_id), created_at, review_id)
) WITH CLUSTERING ORDER BY (created_at DESC, review_id ASC);

-- Wishlist
CREATE TABLE IF NOT EXISTS wishlists (
  user_id    UUID,
  product_id UUID,
  added_at   TIMESTAMP,
  PRIMARY KEY (user_id, product_id)
);

-- Featured / homepage banners
CREATE TABLE IF NOT EXISTS banners (
  banner_id  UUID PRIMARY KEY,
  title      TEXT,
  subtitle   TEXT,
  image_url  TEXT,
  link       TEXT,
  sort_order INT,
  is_active  BOOLEAN
);

-- ============================================================
-- SAMPLE DATA
-- ============================================================

INSERT INTO products_by_id (product_id, category, name, brand, description, price, images, sizes, colors, rating, review_count, is_featured, created_at)
VALUES (uuid(), 'women', 'Silk Slip Dress', 'Maison Luxe', 'Effortlessly elegant bias-cut silk slip dress with adjustable straps.', 289.00, ['dress1.jpg','dress1b.jpg'], ['XS','S','M','L','XL'], ['Ivory','Champagne','Noir'], 4.8, 124, true, toTimestamp(now()));

INSERT INTO products_by_id (product_id, category, name, brand, description, price, images, sizes, colors, rating, review_count, is_featured, created_at)
VALUES (uuid(), 'men', 'Merino Wool Turtleneck', 'Nordic Studio', 'Superfine merino wool turtleneck with ribbed finish. Sustainably sourced.', 175.00, ['turtle1.jpg'], ['S','M','L','XL','XXL'], ['Oatmeal','Charcoal','Forest'], 4.9, 89, true, toTimestamp(now()));
