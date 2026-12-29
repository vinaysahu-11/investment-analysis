"""Pandas & NumPy Financial Risk and Return Analytics Engine."""

from __future__ import annotations

import math
from typing import Any, Optional

import numpy as np
import pandas as pd


def _safe_float(value: Any, decimals: int = 4) -> Optional[float]:
    if value is None:
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(num) or math.isinf(num):
        return None
    return round(num, decimals)


def _infer_frequency(dates: pd.DatetimeIndex) -> tuple[int, str]:
    """Infer observation frequency and annualization factor from sorted unique dates."""
    if len(dates) < 2:
        return 12, "Snapshot"

    deltas = np.diff(dates.sort_values().to_numpy()).astype("timedelta64[D]").astype(float)
    median_days = float(np.median(deltas)) if len(deltas) > 0 else 30.0

    if median_days <= 3:
        return 252, "Daily"
    if median_days <= 10:
        return 52, "Weekly"
    if median_days <= 45:
        return 12, "Monthly"
    if median_days <= 120:
        return 4, "Quarterly"
    return 1, "Annual"


def _compute_modified_dietz_returns(
    invested: np.ndarray,
    values: np.ndarray,
) -> np.ndarray:
    """Compute cashflow-adjusted periodic returns between consecutive snapshots."""
    if len(values) < 2:
        return np.array([], dtype=float)

    returns = []
    for i in range(1, len(values)):
        v_prev = float(values[i - 1])
        v_curr = float(values[i])
        net_flow = float(invested[i] - invested[i - 1])
        denom = v_prev + 0.5 * net_flow
        if denom > 0:
            r = (v_curr - v_prev - net_flow) / denom
        elif v_prev > 0:
            r = (v_curr - v_prev) / v_prev
        else:
            r = 0.0
        returns.append(r)
    return np.array(returns, dtype=float)


def _compute_max_drawdown(returns: np.ndarray) -> Optional[float]:
    if len(returns) == 0:
        return None
    wealth = np.concatenate([[1.0], np.cumprod(1.0 + returns)])
    running_max = np.maximum.accumulate(wealth)
    drawdowns = (wealth / running_max) - 1.0
    return float(np.min(drawdowns) * 100.0)


def _compute_monthly_returns(portfolio_ts: pd.DataFrame) -> list[dict[str, Any]]:
    """Compute monthly cashflow-adjusted return ledger from portfolio time series."""
    if portfolio_ts.empty:
        return []

    ts = portfolio_ts.copy()
    ts["year_month"] = ts["dt"].dt.to_period("M").astype(str)

    monthly_groups = []
    for ym, grp in ts.groupby("year_month", sort=True):
        grp_sorted = grp.sort_values("dt")
        monthly_groups.append(
            {
                "month": ym,
                "first_invested": float(grp_sorted["invested_amount"].iloc[0]),
                "first_value": float(grp_sorted["current_value"].iloc[0]),
                "end_invested": float(grp_sorted["invested_amount"].iloc[-1]),
                "end_value": float(grp_sorted["current_value"].iloc[-1]),
                "obs_in_month": int(len(grp_sorted)),
            }
        )

    ledger: list[dict[str, Any]] = []
    for idx, curr in enumerate(monthly_groups):
        if idx == 0:
            if curr["obs_in_month"] >= 2:
                start_val = curr["first_value"]
                net_flow = curr["end_invested"] - curr["first_invested"]
                denom = start_val + 0.5 * net_flow
                market_gain = curr["end_value"] - start_val - net_flow
                ret = (market_gain / denom) if denom > 0 else 0.0
            else:
                start_val = curr["end_invested"]
                net_flow = 0.0
                market_gain = curr["end_value"] - curr["end_invested"]
                ret = (market_gain / start_val) if start_val > 0 else 0.0
        else:
            prev = monthly_groups[idx - 1]
            start_val = prev["end_value"]
            net_flow = curr["end_invested"] - prev["end_invested"]
            denom = start_val + 0.5 * net_flow
            market_gain = curr["end_value"] - start_val - net_flow
            ret = (market_gain / denom) if denom > 0 else 0.0

        ledger.append(
            {
                "month": curr["month"],
                "start_value": round(start_val, 2),
                "end_value": round(curr["end_value"], 2),
                "net_flow": round(net_flow, 2),
                "market_gain": round(market_gain, 2),
                "return_pct": round(ret * 100.0, 2),
            }
        )

    return ledger


def analyze_portfolio(
    records: list[dict[str, Any]],
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    risk_free_rate: float = 4.0,
) -> dict[str, Any]:
    """Run full Pandas & NumPy risk/return analytics on canonical portfolio records."""
    if not records:
        raise ValueError("Cannot analyze an empty dataset.")

    df = pd.DataFrame(records)
    df["dt"] = pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce")
    df = df.dropna(subset=["dt"]).copy()

    if start_date:
        start_dt = pd.to_datetime(start_date, errors="coerce")
        if pd.notna(start_dt):
            df = df[df["dt"] >= start_dt]
    if end_date:
        end_dt = pd.to_datetime(end_date, errors="coerce")
        if pd.notna(end_dt):
            df = df[df["dt"] <= end_dt]

    if df.empty:
        raise ValueError("No records remain inside the selected Start Date and End Date window.")

    # Aggregate multiple lots for the same (date, asset)
    agg_df = (
        df.groupby(["dt", "date", "asset"], as_index=False)
        .agg(
            category=("category", "first"),
            invested_amount=("invested_amount", "sum"),
            current_value=("current_value", "sum"),
        )
        .sort_values(["dt", "asset"])
        .reset_index(drop=True)
    )

    # Portfolio-level time series
    portfolio_ts = (
        agg_df.groupby(["dt", "date"], as_index=False)
        .agg(
            invested_amount=("invested_amount", "sum"),
            current_value=("current_value", "sum"),
        )
        .sort_values("dt")
        .reset_index(drop=True)
    )

    dates_idx = pd.DatetimeIndex(portfolio_ts["dt"])
    periods_per_year, freq_label = _infer_frequency(dates_idx)

    invested_arr = portfolio_ts["invested_amount"].to_numpy(dtype=float)
    value_arr = portfolio_ts["current_value"].to_numpy(dtype=float)

    total_investment = float(invested_arr[-1])
    current_portfolio_value = float(value_arr[-1])
    net_gain = current_portfolio_value - total_investment
    total_return_pct = (
        (net_gain / total_investment) * 100.0 if total_investment > 0 else 0.0
    )

    periodic_returns = _compute_modified_dietz_returns(invested_arr, value_arr)

    if len(periodic_returns) >= 1:
        period_twr = float(np.prod(1.0 + periodic_returns) - 1.0)
        period_twr_pct = period_twr * 100.0
        avg_periodic_return = float(np.mean(periodic_returns))
        avg_periodic_return_pct = avg_periodic_return * 100.0
        annualized_return = float((1.0 + avg_periodic_return) ** periods_per_year - 1.0)
        annualized_return_pct = annualized_return * 100.0

        day_span = int((dates_idx[-1] - dates_idx[0]).days)
        if day_span >= 1 and (1.0 + period_twr) > 0:
            cagr_pct = float(((1.0 + period_twr) ** (365.25 / day_span) - 1.0) * 100.0)
        else:
            cagr_pct = annualized_return_pct
    else:
        period_twr_pct = None
        avg_periodic_return_pct = total_return_pct
        annualized_return_pct = None
        cagr_pct = None

    if len(periodic_returns) >= 2:
        periodic_vol = float(np.std(periodic_returns, ddof=1))
        annualized_vol = periodic_vol * math.sqrt(periods_per_year)
        periodic_volatility_pct = periodic_vol * 100.0
        portfolio_volatility_pct = annualized_vol * 100.0
        max_drawdown_pct = _compute_max_drawdown(periodic_returns)
        var_95_pct = float(np.percentile(periodic_returns, 5) * 100.0)

        if portfolio_volatility_pct > 0 and annualized_return_pct is not None:
            sharpe_ratio = (annualized_return_pct - risk_free_rate) / portfolio_volatility_pct
        else:
            sharpe_ratio = None
    else:
        periodic_volatility_pct = None
        portfolio_volatility_pct = None
        max_drawdown_pct = None
        var_95_pct = None
        sharpe_ratio = None

    # Performance chart series
    cum_ret_series = []
    for inv, val in zip(invested_arr, value_arr):
        cum_ret_series.append(round(((val - inv) / inv) * 100.0, 2) if inv > 0 else 0.0)

    performance_series = {
        "dates": portfolio_ts["date"].tolist(),
        "invested_amount": [round(float(v), 2) for v in invested_arr],
        "portfolio_value": [round(float(v), 2) for v in value_arr],
        "cumulative_return_pct": cum_ret_series,
    }

    # Monthly returns & return summary
    monthly_returns = _compute_monthly_returns(portfolio_ts)
    if monthly_returns:
        m_vals = [m["return_pct"] for m in monthly_returns]
        avg_monthly = float(np.mean(m_vals))
        best_month = max(monthly_returns, key=lambda x: x["return_pct"])
        worst_month = min(monthly_returns, key=lambda x: x["return_pct"])
        pos_count = sum(1 for v in m_vals if v > 0)
        pos_pct = (pos_count / len(m_vals)) * 100.0
    else:
        avg_monthly = None
        best_month = None
        worst_month = None
        pos_count = 0
        pos_pct = None

    return_summary = {
        "average_monthly_return_pct": _safe_float(avg_monthly, 2),
        "best_month": best_month,
        "worst_month": worst_month,
        "positive_months_count": pos_count,
        "total_months": len(monthly_returns),
        "positive_months_pct": _safe_float(pos_pct, 1),
    }

    # Latest Snapshot Allocation
    latest_date = portfolio_ts["date"].iloc[-1]
    latest_df = agg_df[agg_df["date"] == latest_date].copy()
    total_latest_val = float(latest_df["current_value"].sum())

    by_asset_alloc = []
    for _, row in latest_df.sort_values("current_value", ascending=False).iterrows():
        val = float(row["current_value"])
        weight = (val / total_latest_val * 100.0) if total_latest_val > 0 else 0.0
        by_asset_alloc.append(
            {
                "name": str(row["asset"]),
                "category": str(row["category"]),
                "invested_amount": round(float(row["invested_amount"]), 2),
                "current_value": round(val, 2),
                "weight_pct": round(weight, 2),
            }
        )

    cat_df = (
        latest_df.groupby("category", as_index=False)
        .agg(invested_amount=("invested_amount", "sum"), current_value=("current_value", "sum"))
        .sort_values("current_value", ascending=False)
    )
    by_category_alloc = []
    for _, row in cat_df.iterrows():
        val = float(row["current_value"])
        weight = (val / total_latest_val * 100.0) if total_latest_val > 0 else 0.0
        by_category_alloc.append(
            {
                "name": str(row["category"]),
                "invested_amount": round(float(row["invested_amount"]), 2),
                "current_value": round(val, 2),
                "weight_pct": round(weight, 2),
            }
        )

    # Asset-level Risk & Return + Correlation DataFrame
    asset_breakdown: list[dict[str, Any]] = []
    asset_return_series_map: dict[str, pd.Series] = {}

    for item in by_asset_alloc:
        asset_name = item["name"]
        asset_sub = agg_df[agg_df["asset"] == asset_name].sort_values("dt")
        a_inv = asset_sub["invested_amount"].to_numpy(dtype=float)
        a_val = asset_sub["current_value"].to_numpy(dtype=float)
        a_dates = asset_sub["date"].tolist()

        asset_net_gain = item["current_value"] - item["invested_amount"]
        asset_tot_ret = (
            (asset_net_gain / item["invested_amount"]) * 100.0
            if item["invested_amount"] > 0
            else 0.0
        )

        a_rets = _compute_modified_dietz_returns(a_inv, a_val)
        if len(a_rets) >= 1:
            asset_return_series_map[asset_name] = pd.Series(a_rets, index=a_dates[1:])
            a_mean = float(np.mean(a_rets))
            a_ann_ret = float(((1.0 + a_mean) ** periods_per_year - 1.0) * 100.0)
        else:
            a_ann_ret = None

        if len(a_rets) >= 2:
            a_vol = float(np.std(a_rets, ddof=1) * math.sqrt(periods_per_year) * 100.0)
            a_mdd = _compute_max_drawdown(a_rets)
            a_sharpe = (
                (a_ann_ret - risk_free_rate) / a_vol
                if (a_vol > 0 and a_ann_ret is not None)
                else None
            )
        else:
            a_vol = None
            a_mdd = None
            a_sharpe = None

        asset_breakdown.append(
            {
                "asset": asset_name,
                "category": item["category"],
                "invested_amount": item["invested_amount"],
                "current_value": item["current_value"],
                "net_gain": round(asset_net_gain, 2),
                "total_return_pct": round(asset_tot_ret, 2),
                "weight_pct": item["weight_pct"],
                "annualized_return_pct": _safe_float(a_ann_ret, 2),
                "volatility_pct": _safe_float(a_vol, 2),
                "sharpe_ratio": _safe_float(a_sharpe, 2),
                "max_drawdown_pct": _safe_float(a_mdd, 2),
            }
        )

    # Correlation Matrix across active assets with >= 3 overlapping periods
    correlation_matrix: dict[str, Any] = {"assets": [], "matrix": []}
    if len(asset_return_series_map) >= 2:
        ret_matrix_df = pd.DataFrame(asset_return_series_map).dropna(axis=1, how="all")
        valid_cols = [col for col in ret_matrix_df.columns if ret_matrix_df[col].notna().sum() >= 3]
        ret_matrix_df = ret_matrix_df[valid_cols]
        if len(valid_cols) >= 2:
            corr_df = ret_matrix_df.corr()
            assets_list = list(corr_df.columns)
            matrix_rows = []
            for r_idx in assets_list:
                row_vals = [_safe_float(corr_df.loc[r_idx, c_idx], 3) for c_idx in assets_list]
                matrix_rows.append(row_vals)
            correlation_matrix = {
                "assets": assets_list,
                "matrix": matrix_rows,
            }

    return {
        "metadata": {
            "effective_start_date": str(portfolio_ts["date"].iloc[0]),
            "effective_end_date": str(latest_date),
            "filtered_rows": int(len(df)),
            "asset_count": int(latest_df["asset"].nunique()),
            "period_count": int(len(portfolio_ts)),
            "periods_per_year": periods_per_year,
            "frequency_label": freq_label,
            "risk_free_rate": round(float(risk_free_rate), 2),
        },
        "kpis": {
            "total_investment": round(total_investment, 2),
            "current_portfolio_value": round(current_portfolio_value, 2),
            "net_gain": round(net_gain, 2),
            "total_return_pct": round(total_return_pct, 2),
            "period_twr_pct": _safe_float(period_twr_pct, 2),
            "average_periodic_return_pct": _safe_float(avg_periodic_return_pct, 2),
            "annualized_return_pct": _safe_float(annualized_return_pct, 2),
            "cagr_pct": _safe_float(cagr_pct, 2),
            "periodic_volatility_pct": _safe_float(periodic_volatility_pct, 2),
            "portfolio_volatility_pct": _safe_float(portfolio_volatility_pct, 2),
            "sharpe_ratio": _safe_float(sharpe_ratio, 2),
            "max_drawdown_pct": _safe_float(max_drawdown_pct, 2),
            "var_95_pct": _safe_float(var_95_pct, 2),
        },
        "performance_series": performance_series,
        "monthly_returns": monthly_returns,
        "return_summary": return_summary,
        "allocation": {
            "by_asset": by_asset_alloc,
            "by_category": by_category_alloc,
        },
        "risk_return_scatter": asset_breakdown,
        "asset_breakdown": asset_breakdown,
        "correlation_matrix": correlation_matrix,
    }
