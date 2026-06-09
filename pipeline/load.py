"""
load.py — SQLAlchemy loader for dimension and fact tables into PostgreSQL.
Supports incremental dimension loading (upserting on unique business keys).
"""

import logging
import os
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

logger = logging.getLogger(__name__)

def get_db_engine():
    """Get SQLAlchemy engine using environment variables."""
    host = os.getenv("DB_HOST", "localhost")
    port = int(os.getenv("DB_PORT", "5433"))
    database = os.getenv("DB_NAME", "sales_analytics")
    user = os.getenv("DB_USER", "analyst")
    password = os.getenv("DB_PASSWORD", "analytics_2024")

    url = URL.create(
        drivername="postgresql+psycopg2",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    return create_engine(url)

def load_table_to_db(df: pd.DataFrame, table_name: str, conn) -> None:
    """
    Insert data using standard pandas to_sql, or upsert for dimensions.
    For dim_product and dim_customer, we perform an upsert on their code.
    For dim_date, we insert with ignore.
    For fact_transactions, we resolve IDs and insert.
    """
    if df.empty:
        logger.warning(f"No records to load for {table_name}")
        return

    logger.info(f"Loading {len(df)} records into {table_name}...")

    if table_name == "dim_product":
        # Upsert products
        for _, row in df.iterrows():
            stmt = text("""
                INSERT INTO dim_product (product_code, product_name, category, sub_category)
                VALUES (:product_code, :product_name, :category, :sub_category)
                ON CONFLICT (product_code) DO UPDATE SET
                    product_name = EXCLUDED.product_name,
                    category = EXCLUDED.category,
                    sub_category = EXCLUDED.sub_category,
                    is_active = TRUE
            """)
            conn.execute(stmt, {
                "product_code": row["product_code"],
                "product_name": row["product_name"],
                "category": row["category"],
                "sub_category": row.get("sub_category", None)
            })

    elif table_name == "dim_customer":
        # Upsert customers
        for _, row in df.iterrows():
            stmt = text("""
                INSERT INTO dim_customer (customer_code, customer_name, segment, region, city, country)
                VALUES (:customer_code, :customer_name, :segment, :region, :city, :country)
                ON CONFLICT (customer_code) DO UPDATE SET
                    customer_name = EXCLUDED.customer_name,
                    segment = EXCLUDED.segment,
                    region = EXCLUDED.region,
                    city = EXCLUDED.city,
                    country = EXCLUDED.country,
                    is_active = TRUE
            """)
            conn.execute(stmt, {
                "customer_code": row["customer_code"],
                "customer_name": row["customer_name"],
                "segment": row["segment"],
                "region": row["region"],
                "city": row["city"],
                "country": row.get("country", "India")
            })

    elif table_name == "dim_date":
        # Insert or ignore dates
        for _, row in df.iterrows():
            stmt = text("""
                INSERT INTO dim_date (
                    date_id, full_date, year, quarter, quarter_label, month, month_name, 
                    month_label, week_of_year, day_of_week, is_weekend, is_month_start, 
                    is_month_end, is_quarter_end
                ) VALUES (
                    :date_id, :full_date, :year, :quarter, :quarter_label, :month, :month_name, 
                    :month_label, :week_of_year, :day_of_week, :is_weekend, :is_month_start, 
                    :is_month_end, :is_quarter_end
                ) ON CONFLICT (date_id) DO NOTHING
            """)
            conn.execute(stmt, {
                "date_id": int(row["date_id"]),
                "full_date": pd.to_datetime(row["full_date"]).date(),
                "year": int(row["year"]),
                "quarter": int(row["quarter"]),
                "quarter_label": row["quarter_label"],
                "month": int(row["month"]),
                "month_name": row["month_name"],
                "month_label": row["month_label"],
                "week_of_year": int(row["week_of_year"]),
                "day_of_week": int(row["day_of_week"]),
                "is_weekend": bool(row["is_weekend"]),
                "is_month_start": bool(row["is_month_start"]),
                "is_month_end": bool(row["is_month_end"]),
                "is_quarter_end": bool(row["is_quarter_end"])
            })

    elif table_name == "fact_transactions":
        # Resolve natural keys (product_code, customer_code) to database IDs
        # Fetch dimensions mapping
        prod_map = {r[0]: r[1] for r in conn.execute(text("SELECT product_code, product_id FROM dim_product")).fetchall()}
        cust_map = {r[0]: r[1] for r in conn.execute(text("SELECT customer_code, customer_id FROM dim_customer")).fetchall()}

        # Map to database transaction list
        rows_to_insert = []
        for _, row in df.iterrows():
            prod_id = prod_map.get(row["product_code"])
            cust_id = cust_map.get(row["customer_code"])

            if prod_id is None or cust_id is None:
                logger.error(f"Cannot resolve dimension for product {row['product_code']} or customer {row['customer_code']}. Skipping.")
                continue

            rows_to_insert.append({
                "invoice_id": row["invoice_id"],
                "product_id": prod_id,
                "customer_id": cust_id,
                "date_id": int(row["date_id"]),
                "quantity": int(row["quantity"]),
                "unit_price": float(row["unit_price"]),
                "discount_pct": float(row["discount_pct"]),
                "data_source": "csv_ingest"
            })

        if not rows_to_insert:
            logger.warning("No transactions resolved for db load.")
            return

        # Load with upsert on invoice_id + product_id conflict
        # Using ON CONFLICT to avoid duplicate primary or unique keys
        for row in rows_to_insert:
            stmt = text("""
                INSERT INTO fact_transactions (
                    invoice_id, product_id, customer_id, date_id, quantity, unit_price, discount_pct, data_source
                ) VALUES (
                    :invoice_id, :product_id, :customer_id, :date_id, :quantity, :unit_price, :discount_pct, :data_source
                ) ON CONFLICT (invoice_id, product_id) DO UPDATE SET
                    customer_id = EXCLUDED.customer_id,
                    date_id = EXCLUDED.date_id,
                    quantity = EXCLUDED.quantity,
                    unit_price = EXCLUDED.unit_price,
                    discount_pct = EXCLUDED.discount_pct,
                    loaded_at = NOW()
            """)
            conn.execute(stmt, row)

def load_data(tables: dict[str, pd.DataFrame]) -> None:
    """Load all transformed tables into the DB in correct dependency order."""
    engine = get_db_engine()
    with engine.begin() as conn:
        load_table_to_db(tables["dim_product"], "dim_product", conn)
        load_table_to_db(tables["dim_customer"], "dim_customer", conn)
        load_table_to_db(tables["dim_date"], "dim_date", conn)
        load_table_to_db(tables["fact_transactions"], "fact_transactions", conn)
    logger.info("Successfully loaded all tables into PostgreSQL!")
