/**
 * Main Dashboard Application Controller
 * Coordinates navigation, uploads, date filtering, KPI updates, tables, and exports.
 */
(function (global) {
  "use strict";

  const state = {
    currentView: "overview",
    filename: null,
    isSampleTemplate: false,
    records: [],
    previewRows: [],
    previewColumns: [],
    fullDateRange: { min: null, max: null },
    activeDateRange: { start: null, end: null },
    riskFreeRate: 4.0,
    analysis: null,
    performanceChartMode: "value",
    allocationChartMode: "asset",
    backendOnline: false,
  };

  const els = {};

  function cacheElements() {
    const ids = [
      "sidebar",
      "sidebarBackdrop",
      "openSidebarBtn",
      "closeSidebarBtn",
      "apiDot",
      "apiStatusText",
      "openSettingsBtn",
      "datasetStatusBadge",
      "datasetStatusText",
      "dateFilterForm",
      "filterStartDate",
      "filterEndDate",
      "applyDateFilterBtn",
      "resetDateFilterBtn",
      "headerUploadBtn",
      "globalAlert",
      "globalAlertMessage",
      "dismissAlertBtn",
      "loadingOverlay",
      "loadingMessage",
      "emptyStateBanner",
      "bannerUploadBtn",
      "downloadSampleCsvBanner",
      "downloadSampleXlsxBanner",
      "activeDatasetStrip",
      "stripFilename",
      "stripRange",
      "stripCounts",
      "sampleNoticeBadge",
      "quickExportPdfBtn",
      "quickExportExcelBtn",
      "kpiTotalInvestment",
      "kpiTotalInvestmentSub",
      "kpiCurrentValue",
      "kpiCurrentValueSub",
      "kpiTotalReturn",
      "kpiTotalReturnSub",
      "kpiAverageReturn",
      "kpiAverageReturnSub",
      "kpiVolatility",
      "kpiVolatilitySub",
      "kpiSharpeRatio",
      "kpiSharpeRatioSub",
      "dropZone",
      "fileInput",
      "browseFileBtn",
      "downloadSampleCsvBtn",
      "downloadSampleXlsxBtn",
      "uploadedFileMeta",
      "fileExtBadge",
      "uploadedFilename",
      "uploadedFileStats",
      "clearDatasetBtn",
      "validationErrorsBox",
      "validationErrorCount",
      "validationErrorList",
      "riskFreeRateInput",
      "recalculateRfBtn",
      "previewSubtitle",
      "previewSearchInput",
      "previewTableHead",
      "previewTableBody",
      "perfTotalInvestment",
      "perfCurrentValue",
      "perfNetGain",
      "perfCagr",
      "assetPerformanceTableBody",
      "riskVolatility",
      "riskVolatilitySub",
      "riskSharpe",
      "riskSharpeSub",
      "riskMaxDrawdown",
      "riskVar95",
      "assetRiskTableBody",
      "retAvgMonthly",
      "retBestMonth",
      "retBestMonthSub",
      "retWorstMonth",
      "retWorstMonthSub",
      "retWinRate",
      "retWinRateSub",
      "monthlyReturnsTableBody",
      "exportPdfBtn",
      "exportExcelBtn",
      "reportScopeFile",
      "reportScopeDates",
      "reportScopeInvested",
      "reportScopeValue",
      "reportScopeSharpe",
      "reportSampleCsvBtn",
      "reportSampleXlsxBtn",
      "apiSettingsModal",
      "modalBackdrop",
      "closeModalBtn",
      "apiUrlInput",
      "modalConnectionResult",
      "resetApiUrlBtn",
      "testSaveApiBtn",
    ];

    ids.forEach((id) => {
      els[id] = document.getElementById(id);
    });
  }

  /* ==================== FORMATTING HELPERS ==================== */
  function formatCurrency(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const num = Number(val);
    const sign = num < 0 ? "-" : "";
    return `${sign}$${Math.abs(num).toLocaleString(undefined, {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    })}`;
  }

  function formatPercent(val, showPlus = true) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    const num = Number(val);
    const prefix = showPlus && num > 0 ? "+" : "";
    return `${prefix}${num.toFixed(2)}%`;
  }

  function formatRatio(val) {
    if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
    return Number(val).toFixed(2);
  }

  function setSignedClass(el, val) {
    if (!el) return;
    el.classList.remove("positive", "negative");
    if (val === null || val === undefined || Number.isNaN(Number(val))) return;
    if (Number(val) > 0) el.classList.add("positive");
    else if (Number(val) < 0) el.classList.add("negative");
  }

  function escapeHtml(text) {
    return String(text ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* ==================== UI FEEDBACK & NAVIGATION ==================== */
  function showAlert(message, type = "error") {
    els.globalAlertMessage.textContent = message;
    els.globalAlert.classList.remove("hidden", "alert-info", "alert-success");
    if (type === "info") els.globalAlert.classList.add("alert-info");
    if (type === "success") els.globalAlert.classList.add("alert-success");
  }

  function hideAlert() {
    els.globalAlert.classList.add("hidden");
  }

  function setLoading(isLoading, message = "Processing Portfolio Dataset...") {
    els.loadingMessage.textContent = message;
    els.loadingOverlay.classList.toggle("hidden", !isLoading);
  }

  function switchView(viewName) {
    state.currentView = viewName;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });

    document.querySelectorAll(".view-section").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${viewName}`);
    });

    closeMobileSidebar();

    // Render / resize charts for the newly active view
    global.requestAnimationFrame(() => {
      if (state.analysis) {
        renderChartsForActiveView();
      }
      global.ChartEngine.resizeVisibleCharts();
    });
  }

  function openMobileSidebar() {
    els.sidebar.classList.add("open");
    els.sidebarBackdrop.classList.add("visible");
  }

  function closeMobileSidebar() {
    els.sidebar.classList.remove("open");
    els.sidebarBackdrop.classList.remove("visible");
  }

  function updateDatasetStatus(statusType, text) {
    els.datasetStatusBadge.classList.remove("status-empty", "status-ready", "status-error");
    els.datasetStatusBadge.classList.add(`status-${statusType}`);
    els.datasetStatusText.textContent = text;
  }

  /* ==================== BACKEND HEALTH CHECK ==================== */
  async function refreshBackendStatus() {
    els.apiDot.className = "status-dot checking";
    els.apiStatusText.textContent = "Checking Backend...";
    try {
      await global.ApiClient.checkHealth();
      state.backendOnline = true;
      els.apiDot.className = "status-dot online";
      els.apiStatusText.textContent = "FastAPI Online";
    } catch (_) {
      state.backendOnline = false;
      els.apiDot.className = "status-dot offline";
      els.apiStatusText.textContent = "Backend Offline";
    }
  }

  /* ==================== VALIDATION & PREVIEW ==================== */
  function showValidationErrors(errors, mainMessage) {
    els.validationErrorsBox.classList.remove("hidden");
    const list = Array.isArray(errors) && errors.length > 0 ? errors : [mainMessage];
    els.validationErrorCount.textContent = `${list.length} ${list.length === 1 ? "issue" : "issues"}`;
    els.validationErrorList.innerHTML = list.map((err) => `<li>${escapeHtml(err)}</li>`).join("");
    updateDatasetStatus("error", "Validation Failed");
  }

  function clearValidationErrors() {
    els.validationErrorsBox.classList.add("hidden");
    els.validationErrorList.innerHTML = "";
  }

  function renderPreviewTable(searchTerm = "") {
    const columns = state.previewColumns;
    const rows = state.previewRows;

    if (!columns.length || !rows.length) {
      els.previewTableHead.innerHTML = "<tr><th>Status</th></tr>";
      els.previewTableBody.innerHTML =
        '<tr><td class="empty-table-cell">Upload a CSV or Excel file to inspect parsed rows and column mapping.</td></tr>';
      els.previewSubtitle.textContent = "No file uploaded yet";
      els.previewSearchInput.disabled = true;
      return;
    }

    els.previewSearchInput.disabled = false;
    const term = searchTerm.trim().toLowerCase();
    const filtered = term
      ? rows.filter((row) =>
          columns.some((col) => String(row[col] ?? "").toLowerCase().includes(term))
        )
      : rows;

    els.previewSubtitle.textContent = `Showing ${filtered.length} of ${rows.length} preview rows (Total dataset rows: ${state.records.length})`;

    els.previewTableHead.innerHTML = `<tr>${columns
      .map((col) => `<th>${escapeHtml(col)}</th>`)
      .join("")}</tr>`;

    if (filtered.length === 0) {
      els.previewTableBody.innerHTML = `<tr><td colspan="${columns.length}" class="empty-table-cell">No preview rows match "${escapeHtml(
        searchTerm
      )}".</td></tr>`;
      return;
    }

    els.previewTableBody.innerHTML = filtered
      .map(
        (row) =>
          `<tr>${columns
            .map((col) => `<td>${escapeHtml(row[col] ?? "")}</td>`)
            .join("")}</tr>`
      )
      .join("");
  }

  /* ==================== FILE UPLOAD & ANALYSIS FLOW ==================== */
  function isAllowedExtension(filename) {
    return /\.(csv|xlsx|xls)$/i.test(filename || "");
  }

  async function handleFileUpload(file) {
    hideAlert();
    clearValidationErrors();

    if (!file) return;
    if (!isAllowedExtension(file.name)) {
      const msg = `Unsupported file "${file.name}". Please upload a .csv, .xlsx, or .xls file.`;
      showValidationErrors([msg], msg);
      showAlert(msg, "error");
      return;
    }

    const rfVal = parseFloat(els.riskFreeRateInput.value);
    state.riskFreeRate = Number.isFinite(rfVal) ? rfVal : 4.0;

    setLoading(true, `Uploading and analyzing ${file.name}...`);
    try {
      const response = await global.ApiClient.uploadDataset(file, state.riskFreeRate);
      applyDatasetResponse(response);
      showAlert(
        `Successfully processed "${response.filename}" (${response.summary.row_count} rows across ${response.summary.asset_count} assets).`,
        "success"
      );
      if (state.currentView === "upload") {
        // Stay on upload if they want to inspect preview, or update everything seamlessly
      }
    } catch (err) {
      if (err.validationErrors) {
        showValidationErrors(err.validationErrors, err.message);
      } else {
        showValidationErrors([err.message], err.message);
      }
      showAlert(err.message, "error");
    } finally {
      setLoading(false);
    }
  }

  function applyDatasetResponse(res) {
    state.filename = res.filename;
    state.isSampleTemplate = Boolean(res.is_sample_template);
    state.records = res.records || [];
    state.previewRows = res.preview || [];
    state.previewColumns = res.preview_columns || [];
    state.fullDateRange = {
      min: res.date_range.min_date,
      max: res.date_range.max_date,
    };
    state.activeDateRange = {
      start: res.date_range.min_date,
      end: res.date_range.max_date,
    };
    state.analysis = res.analysis;

    // Update date filter bounds
    els.filterStartDate.min = state.fullDateRange.min;
    els.filterStartDate.max = state.fullDateRange.max;
    els.filterEndDate.min = state.fullDateRange.min;
    els.filterEndDate.max = state.fullDateRange.max;
    els.filterStartDate.value = state.activeDateRange.start;
    els.filterEndDate.value = state.activeDateRange.end;
    els.filterStartDate.disabled = false;
    els.filterEndDate.disabled = false;
    els.applyDateFilterBtn.disabled = false;
    els.resetDateFilterBtn.disabled = false;

    // Update file metadata bar
    const ext = (res.filename.split(".").pop() || "FILE").toUpperCase();
    els.fileExtBadge.textContent = ext;
    els.uploadedFilename.textContent = res.filename;
    els.uploadedFileStats.textContent = `${res.summary.row_count} valid rows • ${res.summary.asset_count} assets • ${res.date_range.min_date} to ${res.date_range.max_date}`;
    els.uploadedFileMeta.classList.remove("hidden");

    // Enable exports
    els.exportPdfBtn.disabled = false;
    els.exportExcelBtn.disabled = false;

    // Render preview & analytics
    renderPreviewTable(els.previewSearchInput.value);
    renderDashboardData();
  }

  async function runFilteredAnalysis(startDate, endDate) {
    if (!state.records.length) return;
    hideAlert();

    if (startDate && endDate && startDate > endDate) {
      showAlert("Start date cannot be after End date.", "error");
      return;
    }

    const rfVal = parseFloat(els.riskFreeRateInput.value);
    state.riskFreeRate = Number.isFinite(rfVal) ? rfVal : 4.0;

    setLoading(true, "Recalculating portfolio analytics for selected range...");
    try {
      const response = await global.ApiClient.analyzeDataset({
        filename: state.filename,
        records: state.records,
        start_date: startDate || null,
        end_date: endDate || null,
        risk_free_rate: state.riskFreeRate,
      });

      state.activeDateRange = {
        start: startDate || state.fullDateRange.min,
        end: endDate || state.fullDateRange.max,
      };
      state.analysis = response.analysis;
      renderDashboardData();
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setLoading(false);
    }
  }

  function clearDataset() {
    state.filename = null;
    state.isSampleTemplate = false;
    state.records = [];
    state.previewRows = [];
    state.previewColumns = [];
    state.fullDateRange = { min: null, max: null };
    state.activeDateRange = { start: null, end: null };
    state.analysis = null;

    els.fileInput.value = "";
    els.uploadedFileMeta.classList.add("hidden");
    clearValidationErrors();
    hideAlert();

    els.filterStartDate.value = "";
    els.filterEndDate.value = "";
    els.filterStartDate.disabled = true;
    els.filterEndDate.disabled = true;
    els.applyDateFilterBtn.disabled = true;
    els.resetDateFilterBtn.disabled = true;
    els.exportPdfBtn.disabled = true;
    els.exportExcelBtn.disabled = true;
    els.previewSearchInput.value = "";

    updateDatasetStatus("empty", "No Dataset Uploaded");
    els.emptyStateBanner.classList.remove("hidden");
    els.activeDatasetStrip.classList.add("hidden");

    renderPreviewTable();
    resetKpisAndTables();
    global.ChartEngine.resetAll();
  }

  /* ==================== RENDERING ANALYTICAL STATE ==================== */
  function resetKpisAndTables() {
    const kpiIds = [
      "kpiTotalInvestment",
      "kpiCurrentValue",
      "kpiTotalReturn",
      "kpiAverageReturn",
      "kpiVolatility",
      "kpiSharpeRatio",
      "perfTotalInvestment",
      "perfCurrentValue",
      "perfNetGain",
      "perfCagr",
      "riskVolatility",
      "riskSharpe",
      "riskMaxDrawdown",
      "riskVar95",
      "retAvgMonthly",
      "retBestMonth",
      "retWorstMonth",
      "retWinRate",
    ];
    kpiIds.forEach((id) => {
      if (els[id]) {
        els[id].textContent = "—";
        els[id].classList.remove("positive", "negative");
      }
    });

    els.kpiTotalInvestmentSub.textContent = "Upload dataset to calculate";
    els.kpiCurrentValueSub.textContent = "Net gain/loss pending";
    els.kpiTotalReturnSub.textContent = "Cumulative capital return";
    els.kpiAverageReturnSub.textContent = "Periodic & annualized mean";
    els.kpiVolatilitySub.textContent = "Annualized standard deviation";
    els.kpiSharpeRatioSub.textContent = "Risk-adjusted return (Rf: 4.0%)";

    els.assetPerformanceTableBody.innerHTML =
      '<tr><td colspan="7" class="empty-table-cell">No dataset loaded.</td></tr>';
    els.assetRiskTableBody.innerHTML =
      '<tr><td colspan="7" class="empty-table-cell">No dataset loaded.</td></tr>';
    els.monthlyReturnsTableBody.innerHTML =
      '<tr><td colspan="6" class="empty-table-cell">No dataset loaded.</td></tr>';

    els.reportScopeFile.textContent = "None uploaded";
    els.reportScopeDates.textContent = "—";
    els.reportScopeInvested.textContent = "—";
    els.reportScopeValue.textContent = "—";
    els.reportScopeSharpe.textContent = "—";
  }

  function renderDashboardData() {
    const data = state.analysis;
    if (!data) return;

    const kpis = data.kpis;
    const meta = data.metadata;

    // Status & Banners
    updateDatasetStatus(
      "ready",
      `${state.filename} (${meta.filtered_rows} rows)`
    );
    els.emptyStateBanner.classList.add("hidden");
    els.activeDatasetStrip.classList.remove("hidden");
    els.stripFilename.textContent = state.filename;
    els.stripRange.textContent = `${meta.effective_start_date} to ${meta.effective_end_date}`;
    els.stripCounts.textContent = `${meta.asset_count} assets • ${meta.period_count} dates (${meta.frequency_label})`;
    els.sampleNoticeBadge.classList.toggle("hidden", !state.isSampleTemplate);

    // 6 Core KPI Cards
    els.kpiTotalInvestment.textContent = formatCurrency(kpis.total_investment);
    els.kpiTotalInvestmentSub.textContent = `Across ${meta.asset_count} holdings on ${meta.effective_end_date}`;

    els.kpiCurrentValue.textContent = formatCurrency(kpis.current_portfolio_value);
    const gainText = `${kpis.net_gain >= 0 ? "+" : ""}${formatCurrency(kpis.net_gain)} net gain`;
    els.kpiCurrentValueSub.textContent = gainText;

    els.kpiTotalReturn.textContent = formatPercent(kpis.total_return_pct);
    setSignedClass(els.kpiTotalReturn, kpis.total_return_pct);
    els.kpiTotalReturnSub.textContent =
      kpis.period_twr_pct !== null
        ? `Period TWR: ${formatPercent(kpis.period_twr_pct)}`
        : "Cumulative capital return";

    els.kpiAverageReturn.textContent = formatPercent(kpis.average_periodic_return_pct);
    setSignedClass(els.kpiAverageReturn, kpis.average_periodic_return_pct);
    els.kpiAverageReturnSub.textContent =
      kpis.annualized_return_pct !== null
        ? `Annualized: ${formatPercent(kpis.annualized_return_pct)} (${meta.frequency_label})`
        : `${meta.frequency_label} periodic mean`;

    els.kpiVolatility.textContent =
      kpis.portfolio_volatility_pct !== null
        ? formatPercent(kpis.portfolio_volatility_pct, false)
        : "N/A";
    els.kpiVolatilitySub.textContent =
      kpis.periodic_volatility_pct !== null
        ? `${meta.frequency_label} σ: ${formatPercent(kpis.periodic_volatility_pct, false)}`
        : "Requires 3+ valuation dates";

    els.kpiSharpeRatio.textContent = formatRatio(kpis.sharpe_ratio);
    setSignedClass(els.kpiSharpeRatio, kpis.sharpe_ratio);
    els.kpiSharpeRatioSub.textContent = `Risk-adjusted (Rf: ${state.riskFreeRate.toFixed(1)}%)`;

    // Performance View KPIs
    els.perfTotalInvestment.textContent = formatCurrency(kpis.total_investment);
    els.perfCurrentValue.textContent = formatCurrency(kpis.current_portfolio_value);
    els.perfNetGain.textContent = formatCurrency(kpis.net_gain);
    setSignedClass(els.perfNetGain, kpis.net_gain);
    els.perfCagr.textContent =
      kpis.cagr_pct !== null ? formatPercent(kpis.cagr_pct) : "N/A";
    setSignedClass(els.perfCagr, kpis.cagr_pct);

    // Risk View KPIs
    els.riskVolatility.textContent =
      kpis.portfolio_volatility_pct !== null
        ? formatPercent(kpis.portfolio_volatility_pct, false)
        : "N/A";
    els.riskVolatilitySub.textContent =
      kpis.periodic_volatility_pct !== null
        ? `Periodic σ: ${formatPercent(kpis.periodic_volatility_pct, false)}`
        : "Insufficient time periods";
    els.riskSharpe.textContent = formatRatio(kpis.sharpe_ratio);
    setSignedClass(els.riskSharpe, kpis.sharpe_ratio);
    els.riskSharpeSub.textContent = `Using Rf = ${state.riskFreeRate.toFixed(1)}%`;
    els.riskMaxDrawdown.textContent =
      kpis.max_drawdown_pct !== null
        ? formatPercent(kpis.max_drawdown_pct, false)
        : "N/A";
    setSignedClass(els.riskMaxDrawdown, kpis.max_drawdown_pct);
    els.riskVar95.textContent =
      kpis.var_95_pct !== null ? formatPercent(kpis.var_95_pct) : "N/A";
    setSignedClass(els.riskVar95, kpis.var_95_pct);

    // Return View KPIs
    const retStats = data.return_summary || {};
    els.retAvgMonthly.textContent = formatPercent(retStats.average_monthly_return_pct);
    setSignedClass(els.retAvgMonthly, retStats.average_monthly_return_pct);

    if (retStats.best_month) {
      els.retBestMonth.textContent = formatPercent(retStats.best_month.return_pct);
      setSignedClass(els.retBestMonth, retStats.best_month.return_pct);
      els.retBestMonthSub.textContent = retStats.best_month.month;
    } else {
      els.retBestMonth.textContent = "—";
      els.retBestMonthSub.textContent = "—";
    }

    if (retStats.worst_month) {
      els.retWorstMonth.textContent = formatPercent(retStats.worst_month.return_pct);
      setSignedClass(els.retWorstMonth, retStats.worst_month.return_pct);
      els.retWorstMonthSub.textContent = retStats.worst_month.month;
    } else {
      els.retWorstMonth.textContent = "—";
      els.retWorstMonthSub.textContent = "—";
    }

    els.retWinRate.textContent =
      retStats.positive_months_pct !== null && retStats.positive_months_pct !== undefined
        ? `${Number(retStats.positive_months_pct).toFixed(1)}%`
        : "—";
    els.retWinRateSub.textContent =
      retStats.total_months > 0
        ? `${retStats.positive_months_count} of ${retStats.total_months} months positive`
        : "No monthly periods";

    // Reports Scope Summary
    els.reportScopeFile.textContent = state.filename;
    els.reportScopeDates.textContent = `${meta.effective_start_date} to ${meta.effective_end_date}`;
    els.reportScopeInvested.textContent = formatCurrency(kpis.total_investment);
    els.reportScopeValue.textContent = formatCurrency(kpis.current_portfolio_value);
    els.reportScopeSharpe.textContent = formatRatio(kpis.sharpe_ratio);

    // Detail Tables
    renderAssetTables(data.asset_breakdown || []);
    renderMonthlyLedgerTable(data.monthly_returns || []);

    // Charts
    renderChartsForActiveView();
  }

  function renderAssetTables(assets) {
    if (!assets.length) {
      els.assetPerformanceTableBody.innerHTML =
        '<tr><td colspan="7" class="empty-table-cell">No asset records in selected range.</td></tr>';
      els.assetRiskTableBody.innerHTML =
        '<tr><td colspan="7" class="empty-table-cell">No asset records in selected range.</td></tr>';
      return;
    }

    els.assetPerformanceTableBody.innerHTML = assets
      .map((a) => {
        const gainCls = a.net_gain >= 0 ? "text-pos" : "text-neg";
        const retCls = a.total_return_pct >= 0 ? "text-pos" : "text-neg";
        return `
          <tr>
            <td><strong>${escapeHtml(a.asset)}</strong></td>
            <td>${escapeHtml(a.category)}</td>
            <td class="num">${formatCurrency(a.invested_amount)}</td>
            <td class="num">${formatCurrency(a.current_value)}</td>
            <td class="num ${gainCls}">${formatCurrency(a.net_gain)}</td>
            <td class="num ${retCls}">${formatPercent(a.total_return_pct)}</td>
            <td class="num">${Number(a.weight_pct).toFixed(2)}%</td>
          </tr>
        `;
      })
      .join("");

    els.assetRiskTableBody.innerHTML = assets
      .map((a) => {
        const annRetCls =
          a.annualized_return_pct !== null && a.annualized_return_pct >= 0
            ? "text-pos"
            : a.annualized_return_pct !== null
            ? "text-neg"
            : "";
        return `
          <tr>
            <td><strong>${escapeHtml(a.asset)}</strong></td>
            <td>${escapeHtml(a.category)}</td>
            <td class="num ${annRetCls}">${
          a.annualized_return_pct !== null ? formatPercent(a.annualized_return_pct) : "N/A"
        }</td>
            <td class="num">${
          a.volatility_pct !== null ? formatPercent(a.volatility_pct, false) : "N/A"
        }</td>
            <td class="num">${formatRatio(a.sharpe_ratio)}</td>
            <td class="num text-neg">${
          a.max_drawdown_pct !== null ? formatPercent(a.max_drawdown_pct, false) : "N/A"
        }</td>
            <td class="num">${Number(a.weight_pct).toFixed(2)}%</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderMonthlyLedgerTable(monthlyReturns) {
    if (!monthlyReturns.length) {
      els.monthlyReturnsTableBody.innerHTML =
        '<tr><td colspan="6" class="empty-table-cell">Insufficient date span for monthly return calculation.</td></tr>';
      return;
    }

    els.monthlyReturnsTableBody.innerHTML = monthlyReturns
      .map((m) => {
        const gainCls = m.market_gain >= 0 ? "text-pos" : "text-neg";
        const retCls = m.return_pct >= 0 ? "text-pos" : "text-neg";
        return `
          <tr>
            <td><strong>${escapeHtml(m.month)}</strong></td>
            <td class="num">${formatCurrency(m.start_value)}</td>
            <td class="num">${formatCurrency(m.end_value)}</td>
            <td class="num">${formatCurrency(m.net_flow)}</td>
            <td class="num ${gainCls}">${formatCurrency(m.market_gain)}</td>
            <td class="num ${retCls}">${formatPercent(m.return_pct)}</td>
          </tr>
        `;
      })
      .join("");
  }

  function renderChartsForActiveView() {
    if (!state.analysis) return;
    const d = state.analysis;

    if (state.currentView === "overview") {
      global.ChartEngine.renderPerformanceChart(
        "chartPerformanceOverview",
        d.performance_series,
        state.performanceChartMode
      );
      global.ChartEngine.renderAllocationDonut(
        "chartAllocationOverview",
        d.allocation,
        state.allocationChartMode
      );
      global.ChartEngine.renderMonthlyReturnsChart(
        "chartMonthlyOverview",
        d.monthly_returns
      );
      global.ChartEngine.renderRiskReturnScatter(
        "chartRiskReturnOverview",
        d.risk_return_scatter
      );
      global.ChartEngine.renderCorrelationHeatmap(
        "chartCorrelationOverview",
        d.correlation_matrix
      );
    } else if (state.currentView === "performance") {
      global.ChartEngine.renderPerformanceChart(
        "chartPerformanceDetail",
        d.performance_series,
        "value"
      );
      global.ChartEngine.renderAllocationDonut(
        "chartAllocationDetail",
        d.allocation,
        "asset"
      );
    } else if (state.currentView === "risk") {
      global.ChartEngine.renderRiskReturnScatter(
        "chartRiskReturnDetail",
        d.risk_return_scatter
      );
      global.ChartEngine.renderCorrelationHeatmap(
        "chartCorrelationDetail",
        d.correlation_matrix
      );
    } else if (state.currentView === "return") {
      global.ChartEngine.renderMonthlyReturnsChart(
        "chartMonthlyDetail",
        d.monthly_returns
      );
    }
  }

  /* ==================== SAMPLE DOWNLOADS & EXPORTS ==================== */
  async function handleSampleDownload(format) {
    hideAlert();
    setLoading(true, `Preparing sample ${format.toUpperCase()} dataset...`);
    try {
      const savedName = await global.ApiClient.downloadSampleDataset(format);
      showAlert(
        `Downloaded "${savedName}". Note: This is a synthetic sample template dataset—upload it in the Upload Dataset section to explore all analytics.`,
        "info"
      );
    } catch (err) {
      showAlert(`Sample download failed: ${err.message}`, "error");
    } finally {
      setLoading(false);
    }
  }

  async function handleReportExport(format) {
    if (!state.records.length) {
      showAlert("Upload a portfolio dataset before exporting a report.", "error");
      return;
    }

    hideAlert();
    setLoading(true, `Generating ${format.toUpperCase()} portfolio report...`);
    try {
      const savedName = await global.ApiClient.exportReport(format, {
        filename: state.filename,
        records: state.records,
        start_date: state.activeDateRange.start,
        end_date: state.activeDateRange.end,
        risk_free_rate: state.riskFreeRate,
      });
      showAlert(`Exported "${savedName}" successfully.`, "success");
    } catch (err) {
      showAlert(`Report export failed: ${err.message}`, "error");
    } finally {
      setLoading(false);
    }
  }

  /* ==================== API MODAL ==================== */
  function openSettingsModal() {
    els.apiUrlInput.value = global.AppConfig.getApiBaseUrl() || global.location.origin;
    els.modalConnectionResult.textContent = "";
    els.modalConnectionResult.style.color = "";
    els.apiSettingsModal.classList.remove("hidden");
  }

  function closeSettingsModal() {
    els.apiSettingsModal.classList.add("hidden");
  }

  async function testAndSaveApiUrl() {
    const candidate = els.apiUrlInput.value.trim();
    if (!candidate) {
      els.modalConnectionResult.textContent = "Please enter a valid URL.";
      els.modalConnectionResult.style.color = "#dc2626";
      return;
    }

    els.modalConnectionResult.textContent = "Testing connection...";
    els.modalConnectionResult.style.color = "#475569";

    try {
      const health = await global.ApiClient.checkHealth(candidate);
      global.AppConfig.setApiBaseUrl(candidate);
      els.modalConnectionResult.textContent = `Connected (${health.service} v${health.version}). Saved!`;
      els.modalConnectionResult.style.color = "#059669";
      await refreshBackendStatus();
    } catch (err) {
      els.modalConnectionResult.textContent = `Connection failed: ${err.message}`;
      els.modalConnectionResult.style.color = "#dc2626";
    }
  }

  /* ==================== EVENT BINDINGS ==================== */
  function bindEvents() {
    // Sidebar Navigation
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    els.openSidebarBtn.addEventListener("click", openMobileSidebar);
    els.closeSidebarBtn.addEventListener("click", closeMobileSidebar);
    els.sidebarBackdrop.addEventListener("click", closeMobileSidebar);

    // Header Upload Button -> Navigate to Upload view & focus/open file selector
    els.headerUploadBtn.addEventListener("click", () => {
      switchView("upload");
      els.fileInput.click();
    });

    els.bannerUploadBtn.addEventListener("click", () => {
      switchView("upload");
      els.fileInput.click();
    });

    // Dropzone & File Input
    els.browseFileBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      els.fileInput.click();
    });

    els.dropZone.addEventListener("click", () => els.fileInput.click());
    els.dropZone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        els.fileInput.click();
      }
    });

    els.dropZone.addEventListener("dragover", (e) => {
      e.preventDefault();
      els.dropZone.classList.add("drag-over");
    });

    els.dropZone.addEventListener("dragleave", () => {
      els.dropZone.classList.remove("drag-over");
    });

    els.dropZone.addEventListener("drop", (e) => {
      e.preventDefault();
      els.dropZone.classList.remove("drag-over");
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file) handleFileUpload(file);
    });

    els.fileInput.addEventListener("change", (e) => {
      const file = e.target.files && e.target.files[0];
      if (file) handleFileUpload(file);
    });

    els.clearDatasetBtn.addEventListener("click", clearDataset);

    // Preview search
    els.previewSearchInput.addEventListener("input", (e) => {
      renderPreviewTable(e.target.value);
    });

    // Date Filter
    els.dateFilterForm.addEventListener("submit", (e) => {
      e.preventDefault();
      runFilteredAnalysis(els.filterStartDate.value, els.filterEndDate.value);
    });

    els.resetDateFilterBtn.addEventListener("click", () => {
      if (!state.fullDateRange.min) return;
      els.filterStartDate.value = state.fullDateRange.min;
      els.filterEndDate.value = state.fullDateRange.max;
      runFilteredAnalysis(state.fullDateRange.min, state.fullDateRange.max);
    });

    // Risk-free rate update
    els.recalculateRfBtn.addEventListener("click", () => {
      if (state.records.length) {
        runFilteredAnalysis(state.activeDateRange.start, state.activeDateRange.end);
      } else {
        const rf = parseFloat(els.riskFreeRateInput.value);
        state.riskFreeRate = Number.isFinite(rf) ? rf : 4.0;
        els.kpiSharpeRatioSub.textContent = `Risk-adjusted return (Rf: ${state.riskFreeRate.toFixed(1)}%)`;
        showAlert(`Risk-free rate updated to ${state.riskFreeRate.toFixed(1)}% for upcoming uploads.`, "info");
      }
    });

    // Segmented Chart Toggles
    document.querySelectorAll("[data-perf-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-perf-mode]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.performanceChartMode = btn.dataset.perfMode;
        if (state.analysis) {
          global.ChartEngine.renderPerformanceChart(
            "chartPerformanceOverview",
            state.analysis.performance_series,
            state.performanceChartMode
          );
        }
      });
    });

    document.querySelectorAll("[data-alloc-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-alloc-mode]").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.allocationChartMode = btn.dataset.allocMode;
        if (state.analysis) {
          global.ChartEngine.renderAllocationDonut(
            "chartAllocationOverview",
            state.analysis.allocation,
            state.allocationChartMode
          );
        }
      });
    });

    // Sample Downloads
    [els.downloadSampleCsvBanner, els.downloadSampleCsvBtn, els.reportSampleCsvBtn].forEach(
      (btn) => btn.addEventListener("click", () => handleSampleDownload("csv"))
    );
    [els.downloadSampleXlsxBanner, els.downloadSampleXlsxBtn, els.reportSampleXlsxBtn].forEach(
      (btn) => btn.addEventListener("click", () => handleSampleDownload("xlsx"))
    );

    // Report Exports
    [els.quickExportPdfBtn, els.exportPdfBtn].forEach((btn) =>
      btn.addEventListener("click", () => handleReportExport("pdf"))
    );
    [els.quickExportExcelBtn, els.exportExcelBtn].forEach((btn) =>
      btn.addEventListener("click", () => handleReportExport("excel"))
    );

    // Alerts & Settings Modal
    els.dismissAlertBtn.addEventListener("click", hideAlert);
    els.openSettingsBtn.addEventListener("click", openSettingsModal);
    els.closeModalBtn.addEventListener("click", closeSettingsModal);
    els.modalBackdrop.addEventListener("click", closeSettingsModal);
    els.testSaveApiBtn.addEventListener("click", testAndSaveApiUrl);
    els.resetApiUrlBtn.addEventListener("click", async () => {
      const defaultUrl = global.AppConfig.resetApiBaseUrl();
      els.apiUrlInput.value = defaultUrl || global.location.origin;
      els.modalConnectionResult.textContent = `Reset to ${defaultUrl || "same-origin (/api)"}`;
      els.modalConnectionResult.style.color = "#475569";
      await refreshBackendStatus();
    });

    // Responsive Plotly resize
    let resizeTimer = null;
    global.addEventListener("resize", () => {
      global.clearTimeout(resizeTimer);
      resizeTimer = global.setTimeout(() => global.ChartEngine.resizeVisibleCharts(), 150);
    });
  }

  /* ==================== INIT ==================== */
  document.addEventListener("DOMContentLoaded", () => {
    cacheElements();
    bindEvents();
    resetKpisAndTables();
    global.ChartEngine.resetAll();
    refreshBackendStatus();
  });
})(window);
