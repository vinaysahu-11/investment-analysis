"""Pydantic request and response schemas for the portfolio analytics API."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class PortfolioRecord(BaseModel):
    date: str = Field(..., description="Valuation date in YYYY-MM-DD format")
    asset: str = Field(..., description="Asset symbol or holding name")
    category: str = Field(default="Uncategorized", description="Asset class or category")
    invested_amount: float = Field(..., ge=0.0, description="Cumulative invested cost basis")
    current_value: float = Field(..., ge=0.0, description="Market value on valuation date")


class AnalyzeRequest(BaseModel):
    filename: str = Field(..., description="Original uploaded filename")
    records: list[PortfolioRecord] = Field(..., min_length=1)
    start_date: Optional[str] = Field(default=None, description="Inclusive filter start YYYY-MM-DD")
    end_date: Optional[str] = Field(default=None, description="Inclusive filter end YYYY-MM-DD")
    risk_free_rate: float = Field(default=4.0, ge=0.0, le=50.0, description="Annual risk-free rate in %")
