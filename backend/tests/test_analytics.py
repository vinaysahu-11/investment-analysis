"""Unit and API integration tests for Investment Portfolio Analytics Backend."""

from __future__ import annotations

import io
import math

import openpyxl
import pytest
from fastapi.testclient import TestClient

from app.analytics import analyze_portfolio
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"


def test_sample_csv_download_and_upload_roundtrip():
    dl = client.get("/api/sample-dataset?format=csv")
    assert dl.status_code == 200
    assert "sample_portfolio_dataset.csv" in dl.headers["content-disposition"]

    up = client.post(
        "/api/upload",
        files={"file": ("sample_portfolio_dataset.csv", dl.content, "text/csv")},
        data={"risk_free_rate": "4.0"},
    )
    assert up.status_code == 200
    payload = up.json()
    assert payload["is_sample_template"] is True
    assert payload["summary"]["asset_count"] == 6
    assert payload["summary"]["row_count"] == 144

    kpis = payload["analysis"]["kpis"]
    assert kpis["total_investment"] > 0
    assert kpis["current_portfolio_value"] > 0
    assert kpis["portfolio_volatility_pct"] is not None
    assert kpis["sharpe_ratio"] is not None
    assert len(payload["analysis"]["monthly_returns"]) == 24
    assert len(payload["analysis"]["correlation_matrix"]["assets"]) == 6


def test_sample_xlsx_download_and_upload_roundtrip():
    dl = client.get("/api/sample-dataset?format=xlsx")
    assert dl.status_code == 200
    assert "sample_portfolio_dataset.xlsx" in dl.headers["content-disposition"]

    up = client.post(
        "/api/upload",
        files={
            "file": (
                "sample_portfolio_dataset.xlsx",
                dl.content,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"risk_free_rate": "4.0"},
    )
    assert up.status_code == 200
    payload = up.json()
    assert payload["summary"]["asset_count"] == 6
    assert payload["summary"]["row_count"] == 144


def test_unit_price_columns_and_currency_parsing():
    csv_text = (
        "Valuation Date,Ticker,Asset Class,Shares,Avg Cost,Close Price\n"
        "2026-01-31,AAPL,Equities,10,$150.00,$165.00\n"
        "2026-02-28,AAPL,Equities,10,$150.00,$175.00\n"
        "2026-03-31,AAPL,Equities,10,$150.00,$180.00\n"
    )
    res = client.post(
        "/api/upload",
        files={"file": ("unit_portfolio.csv", csv_text.encode("utf-8"), "text/csv")},
        data={"risk_free_rate": "4.0"},
    )
    assert res.status_code == 200
    kpis = res.json()["analysis"]["kpis"]
    assert kpis["total_investment"] == pytest.approx(1500.0)
    assert kpis["current_portfolio_value"] == pytest.approx(1800.0)
    assert kpis["total_return_pct"] == pytest.approx(20.0)
    assert kpis["portfolio_volatility_pct"] is not None


def test_validation_errors_returned_clearly():
    bad_csv = (
        "Date,Asset,Invested_Amount,Current_Value\n"
        "not-a-date,VTI,-100,abc\n"
        "2026-02-28,,500,520\n"
    )
    res = client.post(
        "/api/upload",
        files={"file": ("bad_file.csv", bad_csv.encode("utf-8"), "text/csv")},
    )
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert len(detail["validation_errors"]) >= 3


def test_unsupported_extension_rejected():
    res = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 400
    assert "validation_errors" in res.json()["detail"]


def test_modified_dietz_cashflow_adjusted_math():
    records = [
        {"date": "2026-01-31", "asset": "IDX", "category": "Equity", "invested_amount": 10000.0, "current_value": 10000.0},
        {"date": "2026-02-28", "asset": "IDX", "category": "Equity", "invested_amount": 15000.0, "current_value": 15500.0},
        {"date": "2026-03-31", "asset": "IDX", "category": "Equity", "invested_amount": 15000.0, "current_value": 16120.0},
    ]
    analysis = analyze_portfolio(records, risk_free_rate=4.0)
    kpis = analysis["kpis"]
    # Feb return: (15500 - 10000 - 5000) / (10000 + 0.5*5000) = 500 / 12500 = +4.00%
    # Mar return: (16120 - 15500) / 15500 = +4.00%
    assert kpis["average_periodic_return_pct"] == pytest.approx(4.0, abs=0.05)
    assert kpis["total_investment"] == pytest.approx(15000.0)
    assert kpis["current_portfolio_value"] == pytest.approx(16120.0)
    assert kpis["portfolio_volatility_pct"] == pytest.approx(0.0, abs=0.05)


def test_date_filtering_updates_metrics():
    dl = client.get("/api/sample-dataset?format=csv")
    up = client.post(
        "/api/upload",
        files={"file": ("sample_portfolio_dataset.csv", dl.content, "text/csv")},
    ).json()

    filtered = client.post(
        "/api/analyze",
        json={
            "filename": "sample_portfolio_dataset.csv",
            "records": up["records"],
            "start_date": "2026-01-01",
            "end_date": "2026-06-30",
            "risk_free_rate": 4.0,
        },
    )
    assert filtered.status_code == 200
    body = filtered.json()["analysis"]
    assert body["metadata"]["effective_start_date"].startswith("2026-01")
    assert body["metadata"]["effective_end_date"].startswith("2026-06")
    assert body["metadata"]["period_count"] == 6


def test_pdf_and_excel_exports():
    dl = client.get("/api/sample-dataset?format=csv")
    up = client.post(
        "/api/upload",
        files={"file": ("My & Test Portfolio.csv", dl.content, "text/csv")},
    ).json()

    export_payload = {
        "filename": "My & Test Portfolio.csv",
        "records": up["records"],
        "start_date": "2026-01-01",
        "end_date": "2026-12-28",
        "risk_free_rate": 4.0,
    }

    pdf_res = client.post("/api/export/pdf", json=export_payload)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")

    xlsx_res = client.post("/api/export/excel", json=export_payload)
    assert xlsx_res.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
    assert set(wb.sheetnames) == {
        "Summary_KPIs",
        "Asset_Breakdown",
        "Monthly_Returns",
        "Correlation_Matrix",
        "Filtered_Dataset",
    }
