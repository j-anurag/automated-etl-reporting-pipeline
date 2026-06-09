"""
generate.py — Synthetic retail transaction data generator.

Produces a realistic 15,000-row CSV covering:
  - 5 product categories, 50 products
  - 3 customer segments × 5 regions = 500+ customers
  - 2 years of daily transactions (Jan 2023 – Dec 2024)
  - ~5% return rate (negative quantity transactions)
  - Seasonal patterns (Q4 spike, weekend dip)
"""

import logging
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

logger = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
OUTPUT_FILE = RAW_DIR / "retail_transactions.csv"

fake = Faker("en_IN")
Faker.seed(42)
np.random.seed(42)
random.seed(42)

# ---------------------------------------------------------------------------
# Master data
# ---------------------------------------------------------------------------

CATEGORIES = {
    "Electronics": {
        "products": [
            ("ELEC-001", "Smartphone Pro X",       18999, 12999),
            ("ELEC-002", "Wireless Earbuds",         2499,  1299),
            ("ELEC-003", "Laptop 15\" HD",          52999, 38000),
            ("ELEC-004", "Smartwatch Series 5",      8499,  5500),
            ("ELEC-005", "Bluetooth Speaker",        3299,  1800),
            ("ELEC-006", "Tablet 10\" 64GB",        24999, 17000),
            ("ELEC-007", "USB-C Hub 7-in-1",         1799,   900),
            ("ELEC-008", "Mechanical Keyboard",      4599,  2800),
            ("ELEC-009", "Webcam 1080p",             2299,  1200),
            ("ELEC-010", "Power Bank 20000mAh",      1999,  1100),
        ],
        "sub_category": "Consumer Electronics",
    },
    "Clothing": {
        "products": [
            ("CLTH-001", "Men's Formal Shirt",        1299,   550),
            ("CLTH-002", "Women's Kurti Set",         1599,   700),
            ("CLTH-003", "Denim Jeans Slim Fit",      2499,  1100),
            ("CLTH-004", "Sports T-Shirt Dri-Fit",     899,   350),
            ("CLTH-005", "Woollen Sweater",           2199,  1000),
            ("CLTH-006", "Ethnic Saree Silk",         5999,  3000),
            ("CLTH-007", "Casual Sneakers",           2899,  1400),
            ("CLTH-008", "Winter Jacket",             3999,  2100),
            ("CLTH-009", "Yoga Leggings",             1199,   500),
            ("CLTH-010", "Kids School Bag",           1099,   500),
        ],
        "sub_category": "Apparel",
    },
    "Food & Beverage": {
        "products": [
            ("FOOD-001", "Premium Green Tea 100g",    499,   180),
            ("FOOD-002", "Organic Honey 500g",        699,   300),
            ("FOOD-003", "Mixed Dry Fruits 1kg",     1299,   700),
            ("FOOD-004", "Protein Powder 1kg",       2199,  1200),
            ("FOOD-005", "Cold Brew Coffee 6-pack",   899,   400),
            ("FOOD-006", "Dark Chocolate Box",         799,   300),
            ("FOOD-007", "Quinoa 500g",               599,   250),
            ("FOOD-008", "Oat Granola 800g",          649,   280),
            ("FOOD-009", "Coconut Oil 1L",            499,   200),
            ("FOOD-010", "Vitamin C Tablets 60s",     399,   150),
        ],
        "sub_category": "Grocery & Health",
    },
    "Home & Garden": {
        "products": [
            ("HOME-001", "Stainless Steel Cookware Set", 4999, 2800),
            ("HOME-002", "Air Purifier HEPA",          8999,  5500),
            ("HOME-003", "Memory Foam Pillow",          1799,   800),
            ("HOME-004", "Robot Vacuum Cleaner",       12999,  8500),
            ("HOME-005", "LED Desk Lamp",              1299,   600),
            ("HOME-006", "Indoor Plant Pot Set",        899,   350),
            ("HOME-007", "Kitchen Knife Set",          2499,  1200),
            ("HOME-008", "Bamboo Cutting Board",        699,   280),
            ("HOME-009", "Shower Head Rainfall",       1999,   900),
            ("HOME-010", "Storage Organiser 5-Tier",   2299,  1100),
        ],
        "sub_category": "Household",
    },
    "Sports": {
        "products": [
            ("SPRT-001", "Yoga Mat Non-Slip",           899,   380),
            ("SPRT-002", "Resistance Bands Set",         699,   250),
            ("SPRT-003", "Cycling Helmet",             2499,  1300),
            ("SPRT-004", "Running Shoes Men",          4999,  2800),
            ("SPRT-005", "Badminton Racket Pro",       2999,  1600),
            ("SPRT-006", "Dumbbell Set 20kg",          3999,  2200),
            ("SPRT-007", "Cricket Bat Willow",         5999,  3500),
            ("SPRT-008", "Swimming Goggles",            799,   300),
            ("SPRT-009", "Skipping Rope Speed",         499,   180),
            ("SPRT-010", "Football FIFA Quality",      1999,   900),
        ],
        "sub_category": "Sports & Fitness",
    },
}

REGIONS = ["North", "South", "East", "West", "Central"]
CITIES = {
    "North":   ["Delhi", "Chandigarh", "Jaipur", "Lucknow", "Agra"],
    "South":   ["Bangalore", "Chennai", "Hyderabad", "Kochi", "Coimbatore"],
    "East":    ["Kolkata", "Bhubaneswar", "Patna", "Guwahati", "Ranchi"],
    "West":    ["Mumbai", "Pune", "Ahmedabad", "Surat", "Nagpur"],
    "Central": ["Bhopal", "Indore", "Raipur", "Nagpur", "Jabalpur"],
}
SEGMENTS = ["Consumer", "Corporate", "Home Office"]


# ---------------------------------------------------------------------------
# Generator functions
# ---------------------------------------------------------------------------

def _build_product_catalog() -> pd.DataFrame:
    rows = []
    for category, meta in CATEGORIES.items():
        for code, name, price, cost in meta["products"]:
            rows.append({
                "product_code":  code,
                "product_name":  name,
                "category":      category,
                "sub_category":  meta["sub_category"],
                "unit_price":    price,
                "unit_cost":     cost,
            })
    return pd.DataFrame(rows)


def _build_customer_master(n_customers: int = 600) -> pd.DataFrame:
    rows = []
    for i in range(1, n_customers + 1):
        region  = random.choice(REGIONS)
        segment = random.choices(SEGMENTS, weights=[0.5, 0.35, 0.15])[0]
        city    = random.choice(CITIES[region])
        rows.append({
            "customer_code": f"CUST-{i:05d}",
            "customer_name": fake.name(),
            "segment":       segment,
            "region":        region,
            "city":          city,
            "country":       "India",
        })
    return pd.DataFrame(rows)


def _seasonal_weight(d: date) -> float:
    """Return a multiplier for transaction volume based on seasonality."""
    # Q4 (Oct-Dec) spike — Diwali, Christmas, year-end
    if d.month in (10, 11, 12):
        return 1.6
    # Q1 (Jan) post-holiday slowdown
    if d.month == 1:
        return 0.7
    # Summer (Apr-Jun) moderate
    if d.month in (4, 5, 6):
        return 0.9
    # Weekends slightly lower (B2B effect)
    if d.weekday() >= 5:
        return 0.75
    return 1.0


def generate_transactions(
    n_target: int = 15000,
    start_date: date = date(2023, 1, 1),
    end_date: date   = date(2024, 12, 31),
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Generate synthetic retail transaction data.

    Returns:
        (transactions_df, products_df, customers_df)
    """
    products  = _build_product_catalog()
    customers = _build_customer_master(600)

    all_dates = [start_date + timedelta(days=i)
                 for i in range((end_date - start_date).days + 1)]

    # Weight dates by seasonality
    weights = [_seasonal_weight(d) for d in all_dates]
    weight_sum = sum(weights)
    weights = [w / weight_sum for w in weights]

    transactions = []
    invoice_counter = 10001

    generated = 0
    while generated < n_target:
        # Pick a date
        tx_date = random.choices(all_dates, weights=weights, k=1)[0]

        # Each invoice has 1–5 line items
        n_lines = random.choices([1, 2, 3, 4, 5], weights=[0.4, 0.25, 0.2, 0.1, 0.05])[0]
        invoice_id = f"INV-{invoice_counter:07d}"
        invoice_counter += 1

        # Pick a customer
        customer = customers.sample(1).iloc[0]

        # Lines within invoice — prefer category clusters
        category_pool = random.choice(list(CATEGORIES.keys()))
        cat_products = products[products["category"] == category_pool]

        for _ in range(n_lines):
            product = cat_products.sample(1).iloc[0]

            # Quantity: 1–5 for sales, deterministically decide if return
            is_return = random.random() < 0.052   # ~5.2% return rate
            quantity  = random.randint(1, 5) * (-1 if is_return else 1)

            # Price: actual product price ± 5% variation
            price = round(product["unit_price"] * random.uniform(0.95, 1.05), 2)

            # Discount: Corporate gets more, Consumer less
            if customer["segment"] == "Corporate":
                discount = round(random.choices([0, 5, 10, 15], weights=[0.3, 0.3, 0.25, 0.15])[0], 1)
            elif customer["segment"] == "Home Office":
                discount = round(random.choices([0, 5, 10], weights=[0.5, 0.35, 0.15])[0], 1)
            else:
                discount = round(random.choices([0, 5], weights=[0.75, 0.25])[0], 1)

            transactions.append({
                "invoice_id":    invoice_id,
                "invoice_date":  tx_date.isoformat(),
                "product_code":  product["product_code"],
                "product_name":  product["product_name"],
                "category":      product["category"],
                "sub_category":  product["sub_category"],
                "customer_code": customer["customer_code"],
                "customer_name": customer["customer_name"],
                "segment":       customer["segment"],
                "region":        customer["region"],
                "city":          customer["city"],
                "quantity":      quantity,
                "unit_price":    price,
                "discount_pct":  discount,
                "is_return":     is_return,
            })
            generated += 1
            if generated >= n_target:
                break

    df = pd.DataFrame(transactions)
    df["invoice_date"] = pd.to_datetime(df["invoice_date"])
    df = df.sort_values("invoice_date").reset_index(drop=True)

    logger.info("Generated %d transaction rows (%d invoices)", len(df), df["invoice_id"].nunique())
    return df, products, customers


def generate_and_save(force: bool = False) -> Path:
    """Generate data and save to CSV. Returns path to output file."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if OUTPUT_FILE.exists() and not force:
        logger.info("Using cached data: %s", OUTPUT_FILE)
        return OUTPUT_FILE

    logger.info("Generating synthetic retail transaction data…")
    transactions, products, customers = generate_transactions()

    transactions.to_csv(OUTPUT_FILE, index=False)
    products.to_csv(RAW_DIR / "products.csv", index=False)
    customers.to_csv(RAW_DIR / "customers.csv", index=False)

    logger.info("Saved %d rows → %s", len(transactions), OUTPUT_FILE)
    return OUTPUT_FILE


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    path = generate_and_save(force=True)
    df = pd.read_csv(path)
    print(f"\n✅  Generated {len(df):,} rows")
    print(f"   Date range: {df['invoice_date'].min()} → {df['invoice_date'].max()}")
    print(f"   Invoices:   {df['invoice_id'].nunique():,}")
    print(f"   Products:   {df['product_code'].nunique()}")
    print(f"   Customers:  {df['customer_code'].nunique()}")
    print(f"   Returns:    {df['is_return'].sum():,} ({df['is_return'].mean():.1%})")
    print(f"\nCategory breakdown:")
    print(df.groupby("category")["invoice_id"].count().to_string())
