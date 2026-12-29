"""Synthetic sample portfolio dataset generator (CSV & Excel)."""

from __future__ import annotations

import io
import math
from typing import Tuple

import pandas as pd


SAMPLE_DATES = [
    "2025-01-31",
    "2025-02-28",
    "2025-03-31",
    "2025-04-30",
    "2025-05-30",
    "2025-06-30",
    "2025-07-31",
    "2025-08-29",
    "2025-09-30",
    "2025-10-31",
    "2025-11-28",
    "2025-12-31",
    "2026-01-30",
    "2026-02-27",
    "2026-03-31",
    "2026-04-30",
    "2026-05-29",
    "2026-06-30",
    "2026-07-31",
    "2026-08-31",
    "2026-09-30",
    "2026-10-30",
    "2026-11-30",
    "2026-12-28",
]

# Deterministic monthly return trajectories per synthetic asset to demonstrate varied risk/return & correlation profiles
ASSET_SPECS = [
    {
        "asset": "VTI",
        "category": "US Equities",
        "initial_invested": 25000.0,
        "monthly_contribution": 500.0,
        "returns": [
            0.024, -0.015, 0.031, -0.022, 0.042, 0.019,
            0.027, -0.008, -0.019, 0.034, 0.045, 0.016,
            0.021, -0.011, 0.029, 0.018, -0.024, 0.036,
            0.022, 0.014, -0.013, 0.032, 0.028, 0.019,
        ],
    },
    {
        "asset": "QQQ",
        "category": "Growth Tech",
        "initial_invested": 18000.0,
        "monthly_contribution": 400.0,
        "returns": [
            0.038, -0.029, 0.049, -0.041, 0.064, 0.031,
            0.042, -0.017, -0.033, 0.052, 0.061, 0.024,
            0.035, -0.025, 0.044, 0.029, -0.039, 0.055,
            0.033, 0.021, -0.026, 0.048, 0.039, 0.027,
        ],
    },
    {
        "asset": "VEA",
        "category": "International Equities",
        "initial_invested": 12000.0,
        "monthly_contribution": 250.0,
        "returns": [
            0.015, 0.009, 0.018, -0.014, 0.022, -0.006,
            0.019, 0.004, -0.021, 0.017, 0.026, 0.011,
            0.014, 0.007, 0.016, 0.012, -0.018, 0.024,
            0.015, 0.008, -0.012, 0.021, 0.017, 0.013,
        ],
    },
    {
        "asset": "BND",
        "category": "Fixed Income",
        "initial_invested": 15000.0,
        "monthly_contribution": 300.0,
        "returns": [
            0.004, 0.009, -0.003, 0.011, -0.002, 0.006,
            0.003, 0.008, 0.012, -0.004, 0.002, 0.005,
            0.004, 0.007, -0.002, 0.005, 0.010, -0.001,
            0.004, 0.006, 0.009, -0.003, 0.005, 0.006,
        ],
    },
    {
        "asset": "GLD",
        "category": "Commodities",
        "initial_invested": 8000.0,
        "monthly_contribution": 150.0,
        "returns": [
            0.019, 0.026, -0.008, 0.032, -0.012, 0.014,
            -0.006, 0.022, 0.028, -0.015, 0.009, 0.017,
            0.011, 0.024, -0.009, 0.013, 0.029, -0.011,
            0.008, 0.016, 0.021, -0.007, 0.012, 0.015,
        ],
    },
    {
        "asset": "VNQ",
        "category": "Real Estate",
        "initial_invested": 7000.0,
        "monthly_contribution": 150.0,
        "returns": [
            0.012, -0.006, 0.021, -0.018, 0.025, 0.009,
            0.016, -0.004, -0.011, 0.019, 0.022, 0.008,
            0.010, -0.007, 0.018, 0.011, -0.015, 0.023,
            0.014, 0.009, -0.009, 0.017, 0.015, 0.011,
        ],
    },
]


def build_sample_dataframe() -> pd.DataFrame:
    rows = []
    for spec in ASSET_SPECS:
        invested = spec["initial_invested"]
        value = spec["initial_invested"]
        for idx, dt in enumerate(SAMPLE_DATES):
            if idx > 0:
                contrib = spec["monthly_contribution"] if idx % 2 == 0 else 0.0
                invested += contrib
                value = (value + contrib) * (1.0 + spec["returns"][idx])
            else:
                value = invested * (1.0 + spec["returns"][idx])

            rows.append(
                {
                    "Date": dt,
                    "Asset": spec["asset"],
                    "Category": spec["category"],
                    "Invested_Amount": round(invested, 2),
                    "Current_Value": round(value, 2),
                }
            )
    df = pd.DataFrame(rows).sort_values(["Date", "Asset"]).reset_index(drop=True)
    return df


def generate_sample_file(fmt: str) -> Tuple[bytes, str, str]:
    """Generate downloadable CSV or XLSX sample portfolio file."""
    df = build_sample_dataframe()
    normalized_fmt = fmt.lower().strip()

    if normalized_fmt == "xlsx":
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Portfolio_Data", index=False)
            readme_df = pd.DataFrame(
                [
                    {
                        "Notice": "SYNTHETIC SAMPLE TEMPLATE DATASET",
                        "Purpose": "Demonstrates column format for Investment Portfolio Dashboard.",
                        "Columns": "Date, Asset, Category, Invested_Amount, Current_Value",
                        "Disclaimer": "Simulated figures for testing only; not real investment data.",
                    }
                ]
            )
            readme_df.to_excel(writer, sheet_name="Sample_Notice", index=False)
        return (
            buffer.getvalue(),
            "sample_portfolio_dataset.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return csv_bytes, "sample_portfolio_dataset.csv", "text/csv; charset=utf-8"
