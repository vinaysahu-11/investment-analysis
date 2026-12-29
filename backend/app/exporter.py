"""PDF and Excel Report Export Generators."""

from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _fmt_currency(val: Any) -> str:
    if val is None:
        return "N/A"
    num = float(val)
    sign = "-" if num < 0 else ""
    return f"{sign}${abs(num):,.2f}"


def _fmt_pct(val: Any, signed: bool = True) -> str:
    if val is None:
        return "N/A"
    num = float(val)
    prefix = "+" if signed and num > 0 else ""
    return f"{prefix}{num:.2f}%"


def _fmt_ratio(val: Any) -> str:
    if val is None:
        return "N/A"
    return f"{float(val):.2f}"


def build_excel_report(
    filename: str,
    analysis: dict[str, Any],
    filtered_records: list[dict[str, Any]],
) -> bytes:
    """Create a formatted multi-sheet Excel analytical report."""
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    sub_fill = PatternFill(start_color="EEF2FF", end_color="EEF2FF", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    title_font = Font(color="0F172A", bold=True, size=14)
    bold_font = Font(bold=True)

    meta = analysis["metadata"]
    kpis = analysis["kpis"]

    # Sheet 1: Summary KPIs
    ws_summary = wb.active
    ws_summary.title = "Summary_KPIs"
    ws_summary["A1"] = "Investment Portfolio Dashboard - Risk & Return Analysis"
    ws_summary["A1"].font = title_font
    ws_summary["A2"] = f"Source File: {filename}"
    ws_summary["A3"] = f"Date Window: {meta['effective_start_date']} to {meta['effective_end_date']}"
    ws_summary["A4"] = f"Frequency: {meta['frequency_label']} | Risk-Free Rate: {meta['risk_free_rate']}%"
    ws_summary["A5"] = f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"

    kpi_rows = [
        ("Metric", "Value", "Notes"),
        ("Total Investment", kpis["total_investment"], "Latest cumulative cost basis"),
        ("Current Portfolio Value", kpis["current_portfolio_value"], "Latest total market valuation"),
        ("Net Gain / Loss", kpis["net_gain"], "Current Portfolio Value - Total Investment"),
        ("Total Return %", kpis["total_return_pct"], "Cumulative return on invested capital"),
        ("Period TWR %", kpis["period_twr_pct"], "Time-weighted cashflow-adjusted return"),
        ("Average Periodic Return %", kpis["average_periodic_return_pct"], f"Mean {meta['frequency_label']} return"),
        ("Annualized Return %", kpis["annualized_return_pct"], "Compounded periodic average return"),
        ("CAGR %", kpis["cagr_pct"], "Exact calendar span annualized TWR"),
        ("Portfolio Volatility %", kpis["portfolio_volatility_pct"], "Annualized standard deviation"),
        ("Sharpe Ratio", kpis["sharpe_ratio"], f"Excess return per unit volatility (Rf={meta['risk_free_rate']}%)"),
        ("Maximum Drawdown %", kpis["max_drawdown_pct"], "Worst peak-to-trough decline"),
        ("Historical VaR (95%) %", kpis["var_95_pct"], "5th percentile periodic return"),
    ]

    start_row = 7
    for r_offset, row_vals in enumerate(kpi_rows):
        r_idx = start_row + r_offset
        for c_offset, val in enumerate(row_vals, start=1):
            cell = ws_summary.cell(row=r_idx, column=c_offset, value=val)
            if r_offset == 0:
                cell.fill = header_fill
                cell.font = header_font
            elif c_offset == 1:
                cell.font = bold_font
            elif c_offset == 2 and isinstance(val, (int, float)):
                metric_name = row_vals[0]
                if "%" in metric_name:
                    cell.number_format = "0.00"
                elif metric_name == "Sharpe Ratio":
                    cell.number_format = "0.00"
                else:
                    cell.number_format = "$#,##0.00"

    # Sheet 2: Asset Breakdown
    ws_assets = wb.create_sheet("Asset_Breakdown")
    asset_headers = [
        "Asset",
        "Category",
        "Invested ($)",
        "Current Value ($)",
        "Net Gain ($)",
        "Total Return %",
        "Weight %",
        "Ann. Return %",
        "Ann. Volatility %",
        "Sharpe Ratio",
        "Max Drawdown %",
    ]
    ws_assets.append(asset_headers)
    for cell in ws_assets[1]:
        cell.fill = header_fill
        cell.font = header_font

    for item in analysis["asset_breakdown"]:
        ws_assets.append(
            [
                item["asset"],
                item["category"],
                item["invested_amount"],
                item["current_value"],
                item["net_gain"],
                item["total_return_pct"],
                item["weight_pct"],
                item["annualized_return_pct"],
                item["volatility_pct"],
                item["sharpe_ratio"],
                item["max_drawdown_pct"],
            ]
        )
    for row in ws_assets.iter_rows(min_row=2):
        for idx in (2, 3, 4):
            row[idx].number_format = "$#,##0.00"
        for idx in (5, 6, 7, 8, 9, 10):
            if row[idx].value is not None:
                row[idx].number_format = "0.00"

    # Sheet 3: Monthly Returns
    ws_monthly = wb.create_sheet("Monthly_Returns")
    monthly_headers = [
        "Month",
        "Start Value ($)",
        "End Value ($)",
        "Net Flow ($)",
        "Market Gain ($)",
        "Monthly Return %",
    ]
    ws_monthly.append(monthly_headers)
    for cell in ws_monthly[1]:
        cell.fill = header_fill
        cell.font = header_font

    for m in analysis["monthly_returns"]:
        ws_monthly.append(
            [
                m["month"],
                m["start_value"],
                m["end_value"],
                m["net_flow"],
                m["market_gain"],
                m["return_pct"],
            ]
        )
    for row in ws_monthly.iter_rows(min_row=2):
        for idx in (1, 2, 3, 4):
            row[idx].number_format = "$#,##0.00"
        row[5].number_format = "0.00"

    # Sheet 4: Correlation Matrix
    ws_corr = wb.create_sheet("Correlation_Matrix")
    corr = analysis["correlation_matrix"]
    if corr["assets"]:
        ws_corr.append(["Asset"] + corr["assets"])
        for cell in ws_corr[1]:
            cell.fill = header_fill
            cell.font = header_font
        for asset_name, row_vals in zip(corr["assets"], corr["matrix"]):
            ws_corr.append([asset_name] + row_vals)
        for row in ws_corr.iter_rows(min_row=2):
            row[0].fill = sub_fill
            row[0].font = bold_font
            for cell in row[1:]:
                if cell.value is not None:
                    cell.number_format = "0.000"
    else:
        ws_corr.append(["Notice"])
        ws_corr.append(["At least 2 assets across 3+ periods are required for correlation calculation."])

    # Sheet 5: Filtered Data
    ws_raw = wb.create_sheet("Filtered_Dataset")
    raw_headers = ["Date", "Asset", "Category", "Invested Amount", "Current Value"]
    ws_raw.append(raw_headers)
    for cell in ws_raw[1]:
        cell.fill = header_fill
        cell.font = header_font
    for rec in filtered_records:
        ws_raw.append(
            [
                rec["date"],
                rec["asset"],
                rec["category"],
                rec["invested_amount"],
                rec["current_value"],
            ]
        )
    for row in ws_raw.iter_rows(min_row=2):
        row[3].number_format = "$#,##0.00"
        row[4].number_format = "$#,##0.00"

    # Auto-fit column widths nicely across all sheets
    for ws in wb.worksheets:
        ws.views.sheetView[0].showGridLines = True
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                val_str = str(cell.value or "")
                if len(val_str) > max_len:
                    max_len = len(val_str)
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 42)
            for cell in col:
                cell.alignment = Alignment(vertical="center")

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def build_pdf_report(filename: str, analysis: dict[str, Any]) -> bytes:
    """Generate an executive multi-section PDF portfolio report via ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.55 * inch,
        rightMargin=0.55 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title="Investment Portfolio Risk & Return Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=12,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "CellText",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0f172a"),
    )

    meta = analysis["metadata"]
    kpis = analysis["kpis"]
    story = []

    story.append(Paragraph("Investment Portfolio Dashboard", title_style))
    safe_filename = html.escape(filename or "portfolio")
    story.append(
        Paragraph(
            f"Risk &amp; Return Analysis Report &bull; Dataset: <b>{safe_filename}</b> &bull; "
            f"Range: <b>{meta['effective_start_date']}</b> to <b>{meta['effective_end_date']}</b> &bull; "
            f"Frequency: {meta['frequency_label']} &bull; Risk-Free Rate: {meta['risk_free_rate']}%",
            subtitle_style,
        )
    )

    # 1. KPI Summary Table
    story.append(Paragraph("1. Executive Portfolio KPIs", h2_style))
    kpi_data = [
        ["Metric", "Computed Value", "Metric", "Computed Value"],
        [
            "Total Investment",
            _fmt_currency(kpis["total_investment"]),
            "Average Periodic Return",
            _fmt_pct(kpis["average_periodic_return_pct"]),
        ],
        [
            "Current Portfolio Value",
            _fmt_currency(kpis["current_portfolio_value"]),
            "Portfolio Volatility (Ann.)",
            _fmt_pct(kpis["portfolio_volatility_pct"], signed=False),
        ],
        [
            "Net Gain / Loss",
            _fmt_currency(kpis["net_gain"]),
            "Sharpe Ratio",
            _fmt_ratio(kpis["sharpe_ratio"]),
        ],
        [
            "Total Return %",
            _fmt_pct(kpis["total_return_pct"]),
            "Maximum Drawdown",
            _fmt_pct(kpis["max_drawdown_pct"], signed=False),
        ],
        [
            "Annualized CAGR",
            _fmt_pct(kpis["cagr_pct"]),
            "Historical VaR (95%)",
            _fmt_pct(kpis["var_95_pct"]),
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[1.75 * inch, 1.85 * inch, 1.85 * inch, 1.85 * inch])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#f8fafc")),
                ("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#f8fafc")),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 1), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 10))

    # 2. Asset Performance & Risk Table
    story.append(Paragraph("2. Asset Performance, Allocation &amp; Risk Profile", h2_style))
    asset_rows = [
        [
            "Asset",
            "Category",
            "Invested",
            "Value",
            "Return %",
            "Weight %",
            "Vol %",
            "Sharpe",
        ]
    ]
    for item in analysis["asset_breakdown"]:
        asset_rows.append(
            [
                Paragraph(html.escape(str(item["asset"])), cell_style),
                Paragraph(html.escape(str(item["category"])), cell_style),
                _fmt_currency(item["invested_amount"]),
                _fmt_currency(item["current_value"]),
                _fmt_pct(item["total_return_pct"]),
                f"{item['weight_pct']:.1f}%",
                _fmt_pct(item["volatility_pct"], signed=False),
                _fmt_ratio(item["sharpe_ratio"]),
            ]
        )

    asset_table = Table(
        asset_rows,
        colWidths=[0.8 * inch, 1.25 * inch, 1.0 * inch, 1.0 * inch, 0.8 * inch, 0.75 * inch, 0.8 * inch, 0.7 * inch],
        repeatRows=1,
    )
    asset_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(asset_table)
    story.append(Spacer(1, 10))

    # 3. Monthly Returns Summary
    monthly = analysis["monthly_returns"]
    if monthly:
        story.append(Paragraph("3. Monthly Portfolio Returns Ledger", h2_style))
        m_rows = [["Month", "Start Value", "End Value", "Net Flow", "Market Gain", "Return %"]]
        for m in monthly:
            m_rows.append(
                [
                    m["month"],
                    _fmt_currency(m["start_value"]),
                    _fmt_currency(m["end_value"]),
                    _fmt_currency(m["net_flow"]),
                    _fmt_currency(m["market_gain"]),
                    _fmt_pct(m["return_pct"]),
                ]
            )
        m_table = Table(
            m_rows,
            colWidths=[1.0 * inch, 1.3 * inch, 1.3 * inch, 1.2 * inch, 1.3 * inch, 1.0 * inch],
            repeatRows=1,
        )
        m_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(m_table)

    def _add_footer(canvas_obj, doc_obj):
        canvas_obj.saveState()
        canvas_obj.setFont("Helvetica", 8)
        canvas_obj.setFillColor(colors.HexColor("#64748b"))
        ts_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        canvas_obj.drawString(0.55 * inch, 0.35 * inch, f"Generated by PortfolioPulse Analytics • {ts_str}")
        canvas_obj.drawRightString(letter[0] - 0.55 * inch, 0.35 * inch, f"Page {doc_obj.page}")
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_add_footer, onLaterPages=_add_footer)
    return buffer.getvalue()
