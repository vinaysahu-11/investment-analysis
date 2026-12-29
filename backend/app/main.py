"""FastAPI Application Entrypoint for Investment Portfolio Risk & Return Analysis."""

from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .analytics import analyze_portfolio
from .exporter import build_excel_report, build_pdf_report
from .models import AnalyzeRequest
from .parser import DatasetValidationError, parse_and_validate_dataset
from .sample_data import generate_sample_file

app = FastAPI(
    title="Investment Portfolio Dashboard API",
    description="Python FastAPI + Pandas/NumPy backend for investment risk and return analysis.",
    version="1.0.0",
)

cors_origins_env = os.getenv("CORS_ORIGINS", "*").strip()
allowed_origins = (
    ["*"]
    if cors_origins_env == "*"
    else [origin.strip() for origin in cors_origins_env.split(",") if origin.strip()]
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


def _safe_export_stem(filename: str) -> str:
    stem = os.path.splitext(filename or "portfolio")[0]
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", stem).strip("_")
    return cleaned or "portfolio"


def _filter_records_for_export(
    records: list[dict[str, Any]],
    start_date: str | None,
    end_date: str | None,
) -> list[dict[str, Any]]:
    df = pd.DataFrame(records)
    if df.empty:
        return []
    df["dt"] = pd.to_datetime(df["date"], errors="coerce")
    if start_date:
        s_dt = pd.to_datetime(start_date, errors="coerce")
        if pd.notna(s_dt):
            df = df[df["dt"] >= s_dt]
    if end_date:
        e_dt = pd.to_datetime(end_date, errors="coerce")
        if pd.notna(e_dt):
            df = df[df["dt"] <= e_dt]
    df = df.drop(columns=["dt"]).sort_values(["date", "asset"])
    return df.to_dict(orient="records")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "Investment Portfolio Analytics API",
        "version": "1.0.0",
    }


@app.post("/api/upload")
async def upload_dataset(
    file: UploadFile = File(...),
    risk_free_rate: float = Form(4.0),
) -> dict[str, Any]:
    filename = file.filename or "uploaded_dataset.csv"
    file_bytes = await file.read()

    try:
        parsed = parse_and_validate_dataset(file_bytes, filename)
        analysis = analyze_portfolio(
            records=parsed["records"],
            risk_free_rate=risk_free_rate,
        )
    except DatasetValidationError as exc:
        raise HTTPException(
            status_code=400,
            detail={
                "message": exc.message,
                "validation_errors": exc.validation_errors,
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"message": str(exc), "validation_errors": [str(exc)]},
        ) from exc

    return {
        **parsed,
        "analysis": analysis,
    }


@app.post("/api/analyze")
def analyze_filtered_dataset(request: AnalyzeRequest) -> dict[str, Any]:
    records = [r.model_dump() for r in request.records]
    try:
        analysis = analyze_portfolio(
            records=records,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        "filename": request.filename,
        "analysis": analysis,
    }


@app.get("/api/sample-dataset")
def download_sample_dataset(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
) -> Response:
    content, filename, media_type = generate_sample_file(format)
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/export/excel")
def export_excel_report(request: AnalyzeRequest) -> Response:
    records = [r.model_dump() for r in request.records]
    try:
        analysis = analyze_portfolio(
            records=records,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    filtered_records = _filter_records_for_export(records, request.start_date, request.end_date)
    xlsx_bytes = build_excel_report(request.filename, analysis, filtered_records)
    out_name = f"{_safe_export_stem(request.filename)}_analysis_report.xlsx"

    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )


@app.post("/api/export/pdf")
def export_pdf_report(request: AnalyzeRequest) -> Response:
    records = [r.model_dump() for r in request.records]
    try:
        analysis = analyze_portfolio(
            records=records,
            start_date=request.start_date,
            end_date=request.end_date,
            risk_free_rate=request.risk_free_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    pdf_bytes = build_pdf_report(request.filename, analysis)
    out_name = f"{_safe_export_stem(request.filename)}_analysis_report.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )
