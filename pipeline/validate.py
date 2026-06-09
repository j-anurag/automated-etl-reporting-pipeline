"""
validate.py — Schema and business rule validation for raw transaction CSV.

Validation checks:
  1. Required columns present
  2. No null values in key fields
  3. invoice_date parseable and in expected range
  4. unit_price > 0
  5. discount_pct between 0 and 100
  6. quantity != 0
  7. category in allowed set
  8. segment in allowed set
  9. Duplicate invoice_id + product_code combinations
  10. Referential integrity: product_code exists in catalog
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Allowed value sets
# ---------------------------------------------------------------------------
VALID_CATEGORIES = {"Electronics", "Clothing", "Food & Beverage", "Home & Garden", "Sports"}
VALID_SEGMENTS   = {"Consumer", "Corporate", "Home Office"}
VALID_REGIONS    = {"North", "South", "East", "West", "Central"}
REQUIRED_COLUMNS = {
    "invoice_id", "invoice_date", "product_code", "product_name",
    "category", "customer_code", "segment", "region",
    "quantity", "unit_price", "discount_pct",
}

DATE_MIN = "2020-01-01"
DATE_MAX = "2030-12-31"


# ---------------------------------------------------------------------------
# Validation result
# ---------------------------------------------------------------------------

@dataclass
class ValidationReport:
    total_rows: int = 0
    passed_rows: int = 0
    failed_rows: int = 0
    errors: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    @property
    def pass_rate(self) -> float:
        return self.passed_rows / self.total_rows if self.total_rows > 0 else 0.0

    def add_error(self, check: str, count: int, sample: str = ""):
        self.errors.append({"check": check, "count": count, "sample": sample})
        logger.error("FAIL [%s]: %d rows. %s", check, count, sample)

    def add_warning(self, msg: str):
        self.warnings.append(msg)
        logger.warning("WARN: %s", msg)

    def summary(self) -> str:
        lines = [
            f"Validation Report",
            f"  Total rows:  {self.total_rows:,}",
            f"  Passed:      {self.passed_rows:,} ({self.pass_rate:.1%})",
            f"  Failed:      {self.failed_rows:,}",
            f"  Errors:      {len(self.errors)}",
            f"  Warnings:    {len(self.warnings)}",
        ]
        for e in self.errors:
            lines.append(f"  ✗ {e['check']}: {e['count']} rows  {e['sample']}")
        for w in self.warnings:
            lines.append(f"  ⚠ {w}")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def _check_required_columns(df: pd.DataFrame, report: ValidationReport) -> bool:
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        report.add_error("missing_columns", len(missing), f"Missing: {missing}")
        return False
    return True


def _check_null_keys(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    key_cols = ["invoice_id", "invoice_date", "product_code",
                "customer_code", "quantity", "unit_price"]
    null_mask = df[key_cols].isnull().any(axis=1)
    if null_mask.sum():
        sample = df[null_mask][key_cols].head(2).to_dict("records")
        report.add_error("null_key_fields", int(null_mask.sum()), str(sample))
    return null_mask


def _check_dates(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    try:
        dates = pd.to_datetime(df["invoice_date"], errors="coerce")
    except Exception as e:
        report.add_error("date_parse_error", len(df), str(e))
        return pd.Series(True, index=df.index)

    unparseable = dates.isnull() & df["invoice_date"].notna()
    if unparseable.sum():
        report.add_error("unparseable_dates", int(unparseable.sum()),
                         str(df.loc[unparseable, "invoice_date"].head(3).tolist()))

    out_of_range = dates.notna() & (
        (dates < pd.Timestamp(DATE_MIN)) | (dates > pd.Timestamp(DATE_MAX))
    )
    if out_of_range.sum():
        report.add_error("dates_out_of_range", int(out_of_range.sum()),
                         f"Range: {dates[out_of_range].min()} – {dates[out_of_range].max()}")

    return unparseable | out_of_range


def _check_price(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    bad = df["unit_price"].le(0) | df["unit_price"].isnull()
    if bad.sum():
        report.add_error("invalid_unit_price", int(bad.sum()),
                         f"Min: {df.loc[~bad, 'unit_price'].min()}")
    return bad


def _check_discount(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    bad = (df["discount_pct"] < 0) | (df["discount_pct"] > 100)
    if bad.sum():
        report.add_error("invalid_discount_pct", int(bad.sum()))
    return bad


def _check_quantity(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    bad = df["quantity"] == 0
    if bad.sum():
        report.add_error("zero_quantity", int(bad.sum()))
    return bad


def _check_categories(df: pd.DataFrame, report: ValidationReport) -> None:
    bad_cats = set(df["category"].dropna().unique()) - VALID_CATEGORIES
    if bad_cats:
        report.add_error("invalid_category", len(df[df["category"].isin(bad_cats)]),
                         f"Unknown: {bad_cats}")


def _check_segments(df: pd.DataFrame, report: ValidationReport) -> None:
    bad_segs = set(df["segment"].dropna().unique()) - VALID_SEGMENTS
    if bad_segs:
        report.add_error("invalid_segment", len(df[df["segment"].isin(bad_segs)]),
                         f"Unknown: {bad_segs}")


def _check_duplicates(df: pd.DataFrame, report: ValidationReport) -> pd.Series:
    dup_mask = df.duplicated(subset=["invoice_id", "product_code"], keep=False)
    if dup_mask.sum():
        report.add_warning(
            f"{dup_mask.sum()} duplicate (invoice_id, product_code) pairs — will keep first"
        )
    return dup_mask


# ---------------------------------------------------------------------------
# Main validation function
# ---------------------------------------------------------------------------

def validate(
    df: pd.DataFrame,
    products_df: Optional[pd.DataFrame] = None,
    drop_invalid: bool = True,
) -> tuple[pd.DataFrame, ValidationReport]:
    """
    Run all validation checks against the raw transaction DataFrame.

    Args:
        df:           Raw transactions DataFrame
        products_df:  Optional product catalog for referential checks
        drop_invalid: If True, drop rows failing hard checks from output

    Returns:
        (cleaned_df, ValidationReport)
    """
    report = ValidationReport(total_rows=len(df))
    logger.info("Running validation on %d rows…", len(df))

    # ── Schema check ──────────────────────────────────────────────────────
    if not _check_required_columns(df, report):
        report.failed_rows = len(df)
        return df, report

    # ── Row-level checks (accumulate bad row masks) ───────────────────────
    bad_nulls    = _check_null_keys(df, report)
    bad_dates    = _check_dates(df, report)
    bad_price    = _check_price(df, report)
    bad_discount = _check_discount(df, report)
    bad_qty      = _check_quantity(df, report)

    # ── Set-level checks ──────────────────────────────────────────────────
    _check_categories(df, report)
    _check_segments(df, report)
    _check_duplicates(df, report)

    # ── Referential integrity ─────────────────────────────────────────────
    if products_df is not None:
        valid_codes = set(products_df["product_code"])
        unknown_products = ~df["product_code"].isin(valid_codes)
        if unknown_products.sum():
            report.add_error("unknown_product_codes", int(unknown_products.sum()),
                             str(df.loc[unknown_products, "product_code"].unique()[:5].tolist()))

    # ── Combine bad rows ──────────────────────────────────────────────────
    bad_rows = bad_nulls | bad_dates | bad_price | bad_discount | bad_qty

    report.failed_rows = int(bad_rows.sum())
    report.passed_rows = len(df) - report.failed_rows

    if drop_invalid and bad_rows.sum():
        logger.warning("Dropping %d invalid rows", bad_rows.sum())
        df = df[~bad_rows].reset_index(drop=True)

    # ── De-duplicate ──────────────────────────────────────────────────────
    before = len(df)
    df = df.drop_duplicates(subset=["invoice_id", "product_code"], keep="first")
    if len(df) < before:
        logger.info("Dropped %d duplicate rows", before - len(df))

    logger.info(report.summary())
    return df, report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s")
    from pipeline.generate import generate_and_save
    import pandas as pd

    path = generate_and_save()
    raw  = pd.read_csv(path)
    cleaned, rep = validate(raw)
    print(rep.summary())
    print(f"\n✅  Validation passed: {rep.is_valid}")
