-- ============================================================
-- SQL Analytics Pipeline — PostgreSQL Schema
-- ============================================================
-- Tables:
--   dim_product      : product master
--   dim_customer     : customer master
--   dim_date         : date dimension
--   fact_transactions: sales/return transactions
-- ============================================================

BEGIN;

-- ------------------------------------------------------------
-- dim_product
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_product (
    product_id      SERIAL       PRIMARY KEY,
    product_code    VARCHAR(50)  NOT NULL UNIQUE,
    product_name    VARCHAR(200) NOT NULL,
    category        VARCHAR(100) NOT NULL,
    sub_category    VARCHAR(100),
    unit_cost       NUMERIC(10, 2),
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_product_category ON dim_product (category);
CREATE INDEX IF NOT EXISTS idx_dim_product_code     ON dim_product (product_code);

-- ------------------------------------------------------------
-- dim_customer
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_id     SERIAL       PRIMARY KEY,
    customer_code   VARCHAR(50)  NOT NULL UNIQUE,
    customer_name   VARCHAR(200),
    segment         VARCHAR(50)  NOT NULL CHECK (segment IN ('Consumer', 'Corporate', 'Home Office')),
    region          VARCHAR(50)  NOT NULL,
    city            VARCHAR(100),
    country         VARCHAR(100) NOT NULL DEFAULT 'India',
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_dim_customer_region  ON dim_customer (region);
CREATE INDEX IF NOT EXISTS idx_dim_customer_segment ON dim_customer (segment);
CREATE INDEX IF NOT EXISTS idx_dim_customer_code    ON dim_customer (customer_code);

-- ------------------------------------------------------------
-- dim_date
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_date (
    date_id         INTEGER      PRIMARY KEY,   -- YYYYMMDD
    full_date       DATE         NOT NULL UNIQUE,
    year            SMALLINT     NOT NULL,
    quarter         SMALLINT     NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    quarter_label   VARCHAR(10)  NOT NULL,       -- e.g. 'Q1 2024'
    month           SMALLINT     NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      VARCHAR(10)  NOT NULL,
    month_label     VARCHAR(10)  NOT NULL,       -- e.g. '2024-01'
    week_of_year    SMALLINT     NOT NULL,
    day_of_week     SMALLINT     NOT NULL,
    is_weekend      BOOLEAN      NOT NULL DEFAULT FALSE,
    is_month_start  BOOLEAN      NOT NULL DEFAULT FALSE,
    is_month_end    BOOLEAN      NOT NULL DEFAULT FALSE,
    is_quarter_end  BOOLEAN      NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_dim_date_full_date   ON dim_date (full_date);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month  ON dim_date (year, month);
CREATE INDEX IF NOT EXISTS idx_dim_date_quarter     ON dim_date (year, quarter);

-- ------------------------------------------------------------
-- fact_transactions
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS fact_transactions (
    transaction_id  BIGSERIAL    PRIMARY KEY,
    invoice_id      VARCHAR(20)  NOT NULL,
    product_id      INTEGER      NOT NULL REFERENCES dim_product (product_id) ON DELETE RESTRICT,
    customer_id     INTEGER      NOT NULL REFERENCES dim_customer (customer_id) ON DELETE RESTRICT,
    date_id         INTEGER      NOT NULL REFERENCES dim_date (date_id),
    quantity        INTEGER      NOT NULL,           -- negative = return
    unit_price      NUMERIC(10, 2) NOT NULL CHECK (unit_price >= 0),
    discount_pct    NUMERIC(5, 2)  NOT NULL DEFAULT 0 CHECK (discount_pct BETWEEN 0 AND 100),
    gross_revenue   NUMERIC(12, 2) GENERATED ALWAYS AS
                    (quantity * unit_price) STORED,
    discount_amount NUMERIC(12, 2) GENERATED ALWAYS AS
                    (quantity * unit_price * discount_pct / 100.0) STORED,
    net_revenue     NUMERIC(12, 2) GENERATED ALWAYS AS
                    (quantity * unit_price * (1 - discount_pct / 100.0)) STORED,
    is_return       BOOLEAN      NOT NULL GENERATED ALWAYS AS (quantity < 0) STORED,
    data_source     VARCHAR(50)  NOT NULL DEFAULT 'csv_ingest',
    loaded_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_invoice_product UNIQUE (invoice_id, product_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_tx_date        ON fact_transactions (date_id);
CREATE INDEX IF NOT EXISTS idx_fact_tx_product     ON fact_transactions (product_id);
CREATE INDEX IF NOT EXISTS idx_fact_tx_customer    ON fact_transactions (customer_id);
CREATE INDEX IF NOT EXISTS idx_fact_tx_invoice     ON fact_transactions (invoice_id);
CREATE INDEX IF NOT EXISTS idx_fact_tx_is_return   ON fact_transactions (is_return) WHERE is_return = TRUE;

COMMIT;
