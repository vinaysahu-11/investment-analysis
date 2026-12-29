/**
 * Plotly.js Chart Rendering Module
 * Renders all 5 analytical charts strictly from processed backend metrics.
 */
(function (global) {
  "use strict";

  const PALETTE = [
    "#4f46e5",
    "#0ea5e9",
    "#10b981",
    "#f59e0b",
    "#8b5cf6",
    "#ec4899",
    "#14b8a6",
    "#6366f1",
    "#f97316",
    "#64748b",
  ];

  const BASE_LAYOUT = {
    font: {
      family: "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif",
      color: "#334155",
      size: 12,
    },
    paper_bgcolor: "rgba(0,0,0,0)",
    plot_bgcolor: "rgba(0,0,0,0)",
    margin: { t: 20, r: 20, b: 44, l: 58 },
    hoverlabel: {
      bgcolor: "#0f172a",
      bordercolor: "#0f172a",
      font: { color: "#ffffff", size: 12 },
    },
  };

  const PLOT_CONFIG = {
    responsive: true,
    displaylogo: false,
    modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
  };

  function showEmptyState(containerId, message) {
    const el = document.getElementById(containerId);
    if (!el) return;
    if (global.Plotly && el.data) {
      global.Plotly.purge(el);
    }
    el.innerHTML = `<div class="chart-empty-state">${escapeHtml(message)}</div>`;
  }

  function clearContainerForPlot(containerId) {
    const el = document.getElementById(containerId);
    if (!el) return null;
    if (!el.data) {
      el.innerHTML = "";
    }
    return el;
  }

  function escapeHtml(text) {
    return String(text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function ensurePlotlyReady(containerId) {
    if (!global.Plotly) {
      showEmptyState(containerId, "Chart library (Plotly.js) is still loading or unavailable.");
      return false;
    }
    return true;
  }

  const ChartEngine = {
    /**
     * 1. Portfolio Performance Line Chart
     */
    renderPerformanceChart(containerId, series, mode = "value") {
      if (!ensurePlotlyReady(containerId)) return;
      if (!series || !Array.isArray(series.dates) || series.dates.length === 0) {
        showEmptyState(containerId, "No time-series valuation points available for the selected date range.");
        return;
      }

      const el = clearContainerForPlot(containerId);
      if (!el) return;

      const isReturnMode = mode === "return";
      const traces = [];

      if (isReturnMode) {
        traces.push({
          x: series.dates,
          y: series.cumulative_return_pct,
          name: "Cumulative Return (%)",
          type: "scatter",
          mode: "lines+markers",
          line: { color: "#4f46e5", width: 2.5, shape: "spline" },
          marker: { size: 5, color: "#4f46e5" },
          fill: "tozeroy",
          fillcolor: "rgba(79, 70, 229, 0.10)",
          hovertemplate: "%{x}<br>Cumulative Return: <b>%{y:.2f}%</b><extra></extra>",
        });
      } else {
        traces.push({
          x: series.dates,
          y: series.portfolio_value,
          name: "Current Portfolio Value",
          type: "scatter",
          mode: "lines+markers",
          line: { color: "#4f46e5", width: 2.8 },
          marker: { size: 5, color: "#4f46e5" },
          fill: "tozeroy",
          fillcolor: "rgba(79, 70, 229, 0.10)",
          hovertemplate: "%{x}<br>Portfolio Value: <b>$%{y:,.2f}</b><extra></extra>",
        });

        traces.push({
          x: series.dates,
          y: series.invested_amount,
          name: "Invested Capital (Cost Basis)",
          type: "scatter",
          mode: "lines",
          line: { color: "#64748b", width: 2, dash: "dash" },
          hovertemplate: "%{x}<br>Invested Capital: <b>$%{y:,.2f}</b><extra></extra>",
        });
      }

      const layout = {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 18, b: 42, l: 64 },
        legend: {
          orientation: "h",
          y: 1.08,
          x: 0,
        },
        xaxis: {
          showgrid: false,
          linecolor: "#e2e8f0",
          tickfont: { size: 11, color: "#64748b" },
        },
        yaxis: {
          gridcolor: "#f1f5f9",
          zerolinecolor: "#cbd5e1",
          tickprefix: isReturnMode ? "" : "$",
          ticksuffix: isReturnMode ? "%" : "",
          tickfont: { size: 11, color: "#64748b" },
        },
        hovermode: "x unified",
      };

      global.Plotly.react(el, traces, layout, PLOT_CONFIG);
    },

    /**
     * 2. Monthly Returns Bar Chart
     */
    renderMonthlyReturnsChart(containerId, monthlyReturns) {
      if (!ensurePlotlyReady(containerId)) return;
      if (!Array.isArray(monthlyReturns) || monthlyReturns.length === 0) {
        showEmptyState(
          containerId,
          "Insufficient multi-period dates to compute monthly returns (at least 2 valuation dates required)."
        );
        return;
      }

      const el = clearContainerForPlot(containerId);
      if (!el) return;

      const labels = monthlyReturns.map((m) => m.month);
      const values = monthlyReturns.map((m) => m.return_pct);
      const colors = values.map((v) => (v >= 0 ? "#10b981" : "#ef4444"));
      const customText = monthlyReturns.map(
        (m) =>
          `End Value: $${Number(m.end_value).toLocaleString(undefined, {
            maximumFractionDigits: 2,
          })}<br>Market Gain: $${Number(m.market_gain).toLocaleString(undefined, {
            maximumFractionDigits: 2,
          })}`
      );

      const trace = {
        x: labels,
        y: values,
        type: "bar",
        marker: {
          color: colors,
          line: { width: 0 },
        },
        customdata: customText,
        hovertemplate: "<b>%{x}</b><br>Return: <b>%{y:.2f}%</b><br>%{customdata}<extra></extra>",
      };

      const layout = {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 18, b: 48, l: 54 },
        xaxis: {
          showgrid: false,
          tickangle: labels.length > 10 ? -35 : 0,
          tickfont: { size: 11, color: "#64748b" },
        },
        yaxis: {
          gridcolor: "#f1f5f9",
          zeroline: true,
          zerolinecolor: "#94a3b8",
          zerolinewidth: 1.5,
          ticksuffix: "%",
          tickfont: { size: 11, color: "#64748b" },
        },
      };

      global.Plotly.react(el, [trace], layout, PLOT_CONFIG);
    },

    /**
     * 3. Asset Allocation Donut Chart
     */
    renderAllocationDonut(containerId, allocationData, mode = "asset") {
      if (!ensurePlotlyReady(containerId)) return;
      const items =
        mode === "category"
          ? allocationData && allocationData.by_category
          : allocationData && allocationData.by_asset;

      if (!Array.isArray(items) || items.length === 0) {
        showEmptyState(containerId, "No holdings allocation data available.");
        return;
      }

      const el = clearContainerForPlot(containerId);
      if (!el) return;

      const labels = items.map((item) => item.name);
      const values = items.map((item) => item.current_value);
      const totalValue = values.reduce((acc, v) => acc + v, 0);

      const trace = {
        labels,
        values,
        type: "pie",
        hole: 0.58,
        marker: {
          colors: labels.map((_, idx) => PALETTE[idx % PALETTE.length]),
          line: { color: "#ffffff", width: 2 },
        },
        textinfo: "percent",
        textposition: "inside",
        hovertemplate:
          "<b>%{label}</b><br>Value: $%{value:,.2f}<br>Share: %{percent}<extra></extra>",
      };

      const formattedTotal =
        totalValue >= 1e6
          ? `$${(totalValue / 1e6).toFixed(2)}M`
          : `$${totalValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;

      const layout = {
        ...BASE_LAYOUT,
        margin: { t: 12, r: 12, b: 12, l: 12 },
        showlegend: true,
        legend: {
          orientation: "h",
          y: -0.06,
          x: 0.5,
          xanchor: "center",
          font: { size: 11 },
        },
        annotations: [
          {
            text: `<b>${formattedTotal}</b><br><span style="font-size:11px;color:#64748b">Total Value</span>`,
            showarrow: false,
            x: 0.5,
            y: 0.5,
            font: { size: 15, color: "#0f172a" },
          },
        ],
      };

      global.Plotly.react(el, [trace], layout, PLOT_CONFIG);
    },

    /**
     * 4. Risk vs Return Scatter Plot
     */
    renderRiskReturnScatter(containerId, riskReturnPoints) {
      if (!ensurePlotlyReady(containerId)) return;
      const validPoints = Array.isArray(riskReturnPoints)
        ? riskReturnPoints.filter(
            (p) => p.volatility_pct !== null && p.annualized_return_pct !== null
          )
        : [];

      if (validPoints.length === 0) {
        showEmptyState(
          containerId,
          "Need at least 3 valuation dates per asset to compute annualized volatility and return."
        );
        return;
      }

      const el = clearContainerForPlot(containerId);
      if (!el) return;

      const xVals = validPoints.map((p) => p.volatility_pct);
      const yVals = validPoints.map((p) => p.annualized_return_pct);
      const weights = validPoints.map((p) => Math.max(14, Math.min(48, (p.weight_pct || 10) * 1.15)));
      const sharpes = validPoints.map((p) => (p.sharpe_ratio !== null ? p.sharpe_ratio : 0));

      const trace = {
        x: xVals,
        y: yVals,
        text: validPoints.map((p) => p.asset),
        mode: "markers+text",
        type: "scatter",
        textposition: "top center",
        textfont: { size: 11, color: "#0f172a", weight: 600 },
        marker: {
          size: weights,
          color: sharpes,
          colorscale: [
            [0, "#ef4444"],
            [0.5, "#f59e0b"],
            [1, "#10b981"],
          ],
          showscale: true,
          colorbar: {
            title: "Sharpe",
            thickness: 12,
            len: 0.75,
          },
          line: { color: "#ffffff", width: 1.5 },
          opacity: 0.9,
        },
        customdata: validPoints.map(
          (p) =>
            `Category: ${p.category}<br>Weight: ${p.weight_pct.toFixed(1)}%<br>Sharpe: ${
              p.sharpe_ratio !== null ? p.sharpe_ratio.toFixed(2) : "N/A"
            }`
        ),
        hovertemplate:
          "<b>%{text}</b><br>Volatility: %{x:.2f}%<br>Ann. Return: %{y:.2f}%<br>%{customdata}<extra></extra>",
      };

      const layout = {
        ...BASE_LAYOUT,
        margin: { t: 22, r: 24, b: 48, l: 58 },
        xaxis: {
          title: { text: "Annualized Volatility (%)", font: { size: 11.5 } },
          gridcolor: "#f1f5f9",
          ticksuffix: "%",
          zeroline: false,
        },
        yaxis: {
          title: { text: "Annualized Return (%)", font: { size: 11.5 } },
          gridcolor: "#f1f5f9",
          ticksuffix: "%",
          zeroline: true,
          zerolinecolor: "#cbd5e1",
        },
      };

      global.Plotly.react(el, [trace], layout, PLOT_CONFIG);
    },

    /**
     * 5. Correlation Heatmap
     */
    renderCorrelationHeatmap(containerId, correlationMatrix) {
      if (!ensurePlotlyReady(containerId)) return;
      if (
        !correlationMatrix ||
        !Array.isArray(correlationMatrix.assets) ||
        correlationMatrix.assets.length < 2 ||
        !Array.isArray(correlationMatrix.matrix)
      ) {
        showEmptyState(
          containerId,
          "Requires at least 2 assets across 3+ valuation dates to calculate return correlations."
        );
        return;
      }

      const el = clearContainerForPlot(containerId);
      if (!el) return;

      const assets = correlationMatrix.assets;
      const zMatrix = correlationMatrix.matrix;

      const annotations = [];
      for (let i = 0; i < assets.length; i++) {
        for (let j = 0; j < assets.length; j++) {
          const val = zMatrix[i][j];
          const textVal = val === null || val === undefined ? "—" : Number(val).toFixed(2);
          const absVal = val === null ? 0 : Math.abs(val);
          annotations.push({
            x: assets[j],
            y: assets[i],
            text: textVal,
            showarrow: false,
            font: {
              size: 11.5,
              color: val !== null && (val > 0.65 || val < -0.55) ? "#ffffff" : "#0f172a",
              family: "JetBrains Mono, monospace",
            },
          });
          void absVal;
        }
      }

      const trace = {
        z: zMatrix,
        x: assets,
        y: assets,
        type: "heatmap",
        zmin: -1,
        zmax: 1,
        colorscale: [
          [0.0, "#dc2626"],
          [0.25, "#fca5a5"],
          [0.5, "#f8fafc"],
          [0.75, "#93c5fd"],
          [1.0, "#4338ca"],
        ],
        colorbar: {
          title: "Corr",
          thickness: 14,
        },
        hovertemplate: "%{y} vs %{x}<br>Correlation: <b>%{z:.3f}</b><extra></extra>",
      };

      const layout = {
        ...BASE_LAYOUT,
        margin: { t: 18, r: 24, b: 60, l: 84 },
        xaxis: {
          side: "bottom",
          tickfont: { size: 11.5 },
        },
        yaxis: {
          autorange: "reversed",
          tickfont: { size: 11.5 },
        },
        annotations,
      };

      global.Plotly.react(el, [trace], layout, PLOT_CONFIG);
    },

    resetAll(emptyMsgMap) {
      const defaults = {
        chartPerformanceOverview: "Upload a dataset to display Portfolio Performance",
        chartAllocationOverview: "Upload a dataset to display Asset Allocation",
        chartMonthlyOverview: "Upload a dataset to display Monthly Returns",
        chartRiskReturnOverview: "Upload a dataset to display Risk vs Return",
        chartCorrelationOverview:
          "Upload a multi-asset time-series dataset to display Correlation Heatmap",
        chartPerformanceDetail: "Upload a dataset to view detailed performance trajectory",
        chartAllocationDetail: "Upload a dataset to view allocation breakdown",
        chartRiskReturnDetail: "Upload a dataset to view Risk vs Return scatter plot",
        chartCorrelationDetail: "Upload a dataset to view Correlation Heatmap",
        chartMonthlyDetail: "Upload a dataset to view Monthly Returns bar chart",
      };
      const merged = { ...defaults, ...(emptyMsgMap || {}) };
      Object.entries(merged).forEach(([id, msg]) => showEmptyState(id, msg));
    },

    resizeVisibleCharts() {
      if (!global.Plotly) return;
      const containers = document.querySelectorAll(".view-section.active .chart-container");
      containers.forEach((el) => {
        if (el.data) {
          global.Plotly.Plots.resize(el);
        }
      });
    },
  };

  global.ChartEngine = ChartEngine;
})(window);
