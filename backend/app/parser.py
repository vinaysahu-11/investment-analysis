"""CSV and Excel dataset parsing, schema mapping, and validation."""

from __future__ import annotations

import io
import re
from typing import Any

import numpy as np
import pandas as pd


class DatasetValidationError(Exception):
    """Raised when an uploaded spreadsheet fails structural or value validation."""

    def __init__(self, message: str, validation_errors: list[str]) -> None:
        super().__init__(message)
        self.message = message
        self.validation_errors = validation_errors


COLUMN_ALIASES: dict[str, set[str]] = {
    "date": {
        "date",
        "valuation_date",
        "trade_date",
        "transaction_date",
        "timestamp",
        "period",
        "as_of_date",
        "as_of",
    },
    "asset": {
        "asset",
        "ticker",
        "symbol",
        "security",
        "holding",
        "investment_name",
        "fund",
        "stock",
        "name",
        "instrument",
    },
    "category": {
        "category",
        "asset_class",
        "class",
        "sector",
        "type",
        "group",
        "asset_type",
    },
    "invested_amount": {
        "invested_amount",
        "invested",
        "investment",
        "investment_amount",
        "cost_basis",
        "principal",
        "capital_invested",
        "amount_invested",
        "cost",
        "total_invested",
    },
    "current_value": {
        "current_value",
        "market_value",
        "portfolio_value",
        "value",
        "ending_value",
        "nav",
        "balance",
        "total_value",
    },
    "quantity": {"quantity", "qty", "shares", "units"},
    "buy_price": {
        "buy_price",
        "purchase_price",
        "cost_price",
        "avg_cost",
        "average_cost",
        "unit_cost",
    },
    "current_price": {
        "current_price",
        "price",
        "market_price",
        "close",
        "close_price",
        "nav_price",
        "unit_price",
    },
}


def _normalize_col_name(col: Any) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower())
    return cleaned.strip("_")


def _clean_numeric_series(series: pd.Series) -> pd.Series:
    """Convert formatted currency/numeric strings (e.g., '$10,250.50') to floats."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")

    as_str = (
        series.astype(str)
        .str.strip()
        .str.replace(r"[\$,\s]", "", regex=True)
        .str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    )
    as_str = as_str.replace({"": np.nan, "nan": np.nan, "None": np.nan, "N/A": np.nan, "-": np.nan})
    return pd.to_numeric(as_str, errors="coerce")


def _map_columns(raw_columns: list[Any]) -> dict[str, str]:
    """Map canonical field names to the actual source dataframe column names."""
    mapped: dict[str, str] = {}
    normalized_lookup = {_normalize_col_name(col): str(col) for col in raw_columns}

    for canonical, aliases in COLUMN_ALIASES.items():
        for norm_name, original_name in normalized_lookup.items():
            if norm_name in aliases and canonical not in mapped:
                mapped[canonical] = original_name
                break
    return mapped


def _load_raw_dataframe(file_bytes: bytes, filename: str) -> pd.DataFrame:
    if not file_bytes:
        raise DatasetValidationError(
            "Uploaded file is empty.",
            ["The uploaded file contains 0 bytes."],
        )

    lower_name = (filename or "").lower()
    buffer = io.BytesIO(file_bytes)

    try:
        if lower_name.endswith(".csv"):
            try:
                df = pd.read_csv(buffer)
            except UnicodeDecodeError:
                buffer.seek(0)
                df = pd.read_csv(buffer, encoding="latin-1")
        elif lower_name.endswith(".xlsx"):
            df = pd.read_excel(buffer, engine="openpyxl")
        elif lower_name.endswith(".xls"):
            df = pd.read_excel(buffer, engine="xlrd")
        else:
            raise DatasetValidationError(
                f'Unsupported file extension for "{filename}".',
                ["Only .csv, .xlsx, and .xls files are supported."],
            )
    except DatasetValidationError:
        raise
    except Exception as exc:
        raise DatasetValidationError(
            f'Failed to read "{filename}".',
            [f"Spreadsheet parsing error: {exc}"],
        ) from exc

    # Drop completely empty rows/columns
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if df.empty or len(df.columns) == 0:
        raise DatasetValidationError(
            "The uploaded spreadsheet contains no usable data rows.",
            ["No non-empty rows or columns were detected in the file."],
        )
    return df


def parse_and_validate_dataset(file_bytes: bytes, filename: str) -> dict[str, Any]:
    """Parse CSV/Excel bytes, validate portfolio schema and values, and return canonical records + preview."""
    raw_df = _load_raw_dataframe(file_bytes, filename)
    col_map = _map_columns(list(raw_df.columns))

    errors: list[str] = []

    if "date" not in col_map:
        errors.append(
            "Missing required Date column (accepted names: Date, Valuation_Date, Trade_Date, Timestamp)."
        )
    if "asset" not in col_map:
        errors.append(
            "Missing required Asset column (accepted names: Asset, Ticker, Symbol, Security, Holding)."
        )

    has_direct_amounts = "invested_amount" in col_map and "current_value" in col_map
    has_unit_pricing = (
        "quantity" in col_map and "buy_price" in col_map and "current_price" in col_map
    )

    if not has_direct_amounts and not has_unit_pricing:
        errors.append(
            "Missing valuation columns. Provide either (Invested_Amount and Current_Value) "
            "or (Quantity, Buy_Price, and Current_Price)."
        )

    if errors:
        raise DatasetValidationError(
            "Dataset failed required column validation.",
            errors,
        )

    working = pd.DataFrame()
    # Excel spreadsheets track 1-based row numbers with header on row 1 -> first data row is row 2
    row_numbers = pd.Series(raw_df.index.to_numpy() + 2, index=raw_df.index)

    # Parse Dates
    parsed_dates = pd.to_datetime(raw_df[col_map["date"]], errors="coerce")
    bad_date_mask = parsed_dates.isna()
    if bad_date_mask.any():
        sample_rows = row_numbers[bad_date_mask].head(5).tolist()
        errors.append(
            f"Invalid or missing Date values on spreadsheet row(s): {', '.join(map(str, sample_rows))}."
        )

    # Parse Assets
    assets = raw_df[col_map["asset"]].astype(str).str.strip()
    bad_asset_mask = raw_df[col_map["asset"]].isna() | (assets == "") | (assets.str.lower() == "nan")
    if bad_asset_mask.any():
        sample_rows = row_numbers[bad_asset_mask].head(5).tolist()
        errors.append(
            f"Missing Asset name/ticker on spreadsheet row(s): {', '.join(map(str, sample_rows))}."
        )

    # Parse Category (optional)
    if "category" in col_map:
        categories = (
            raw_df[col_map["category"]]
            .fillna("Uncategorized")
            .astype(str)
            .str.strip()
            .replace({"": "Uncategorized", "nan": "Uncategorized"})
        )
    else:
        categories = pd.Series("Uncategorized", index=raw_df.index)

    # Parse Amounts
    if has_direct_amounts:
        invested = _clean_numeric_series(raw_df[col_map["invested_amount"]])
        current = _clean_numeric_series(raw_df[col_map["current_value"]])

        bad_inv = invested.isna()
        if bad_inv.any():
            sample_rows = row_numbers[bad_inv].head(5).tolist()
            errors.append(
                f"Non-numeric or missing Invested_Amount on row(s): {', '.join(map(str, sample_rows))}."
            )

        bad_cur = current.isna()
        if bad_cur.any():
            sample_rows = row_numbers[bad_cur].head(5).tolist()
            errors.append(
                f"Non-numeric or missing Current_Value on row(s): {', '.join(map(str, sample_rows))}."
            )
    else:
        qty = _clean_numeric_series(raw_df[col_map["quantity"]])
        buy_p = _clean_numeric_series(raw_df[col_map["buy_price"]])
        cur_p = _clean_numeric_series(raw_df[col_map["current_price"]])

        for label, s in [("Quantity", qty), ("Buy_Price", buy_p), ("Current_Price", cur_p)]:
            bad = s.isna()
            if bad.any():
                sample_rows = row_numbers[bad].head(5).tolist()
                errors.append(
                    f"Non-numeric or missing {label} on row(s): {', '.join(map(str, sample_rows))}."
                )

        invested = qty * buy_p
        current = qty * cur_p

    if not errors:
        neg_inv = invested < 0
        if neg_inv.any():
            sample_rows = row_numbers[neg_inv].head(5).tolist()
            errors.append(
                f"Invested_Amount cannot be negative (row(s): {', '.join(map(str, sample_rows))})."
            )

        neg_cur = current < 0
        if neg_cur.any():
            sample_rows = row_numbers[neg_cur].head(5).tolist()
            errors.append(
                f"Current_Value cannot be negative (row(s): {', '.join(map(str, sample_rows))})."
            )

        if float(invested.sum()) <= 0:
            errors.append("Total Invested_Amount across the portfolio must be greater than zero.")

    if errors:
        raise DatasetValidationError(
            f'Validation failed for "{filename}" with {len(errors)} error(s).',
            errors,
        )

    working["date"] = parsed_dates.dt.strftime("%Y-%m-%d")
    working["asset"] = assets
    working["category"] = categories
    working["invested_amount"] = invested.round(4)
    working["current_value"] = current.round(4)
    working = working.sort_values(["date", "asset"]).reset_index(drop=True)

    records = working.to_dict(orient="records")

    preview_limit = 100
    preview_df = working.head(preview_limit).copy()
    preview_df["invested_amount"] = preview_df["invested_amount"].map(lambda x: round(float(x), 2))
    preview_df["current_value"] = preview_df["current_value"].map(lambda x: round(float(x), 2))
    preview_columns = ["Date", "Asset", "Category", "Invested Amount", "Current Value"]
    preview_rows = [
        {
            "Date": row["date"],
            "Asset": row["asset"],
            "Category": row["category"],
            "Invested Amount": f"${row['invested_amount']:,.2f}",
            "Current Value": f"${row['current_value']:,.2f}",
        }
        for row in preview_df.to_dict(orient="records")
    ]

    is_sample_template = "sample_portfolio" in (filename or "").lower()

    return {
        "filename": filename,
        "is_sample_template": is_sample_template,
        "records": records,
        "preview_columns": preview_columns,
        "preview": preview_rows,
        "date_range": {
            "min_date": str(working["date"].min()),
            "max_date": str(working["date"].max()),
        },
        "summary": {
            "row_count": int(len(working)),
            "asset_count": int(working["asset"].nunique()),
            "category_count": int(working["category"].nunique()),
        },
    }
