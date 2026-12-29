/**
 * Backend API Client
 * Communicates with the separate Python FastAPI analytics service.
 */
(function (global) {
  "use strict";

  function getBaseUrl() {
    return global.AppConfig.getApiBaseUrl();
  }

  async function parseErrorResponse(response) {
    let payload = null;
    try {
      payload = await response.json();
    } catch (_) {
      // Non-JSON response fallback
    }

    const error = new Error(
      (payload && (payload.message || payload.detail)) ||
        `Request failed with HTTP ${response.status}`
    );
    error.status = response.status;
    error.validationErrors =
      payload && Array.isArray(payload.validation_errors)
        ? payload.validation_errors
        : payload && payload.detail && Array.isArray(payload.detail.validation_errors)
        ? payload.detail.validation_errors
        : null;
    if (payload && payload.detail && typeof payload.detail === "object" && payload.detail.message) {
      error.message = payload.detail.message;
    }
    return error;
  }

  function triggerBlobDownload(blob, filename) {
    const objectUrl = global.URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    global.setTimeout(() => global.URL.revokeObjectURL(objectUrl), 1000);
  }

  function extractFilenameFromHeader(headerValue, fallback) {
    if (!headerValue) return fallback;
    const match = /filename="?([^";]+)"?/i.exec(headerValue);
    return match && match[1] ? match[1] : fallback;
  }

  const ApiClient = {
    async checkHealth(customBaseUrl) {
      const base = (customBaseUrl || getBaseUrl()).replace(/\/+$/, "");
      const controller = new AbortController();
      const timeoutId = global.setTimeout(() => controller.abort(), 5000);
      try {
        const res = await fetch(`${base}/api/health`, {
          method: "GET",
          signal: controller.signal,
        });
        if (!res.ok) {
          throw await parseErrorResponse(res);
        }
        return await res.json();
      } finally {
        global.clearTimeout(timeoutId);
      }
    },

    async uploadDataset(file, riskFreeRatePercent) {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("risk_free_rate", String(riskFreeRatePercent ?? 4.0));

      const res = await fetch(`${getBaseUrl()}/api/upload`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        throw await parseErrorResponse(res);
      }
      return await res.json();
    },

    async analyzeDataset(payload) {
      const res = await fetch(`${getBaseUrl()}/api/analyze`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        throw await parseErrorResponse(res);
      }
      return await res.json();
    },

    async downloadSampleDataset(format) {
      const fmt = format === "xlsx" ? "xlsx" : "csv";
      const res = await fetch(`${getBaseUrl()}/api/sample-dataset?format=${fmt}`, {
        method: "GET",
      });
      if (!res.ok) {
        throw await parseErrorResponse(res);
      }
      const blob = await res.blob();
      const fallback = `sample_portfolio_dataset.${fmt}`;
      const filename = extractFilenameFromHeader(
        res.headers.get("Content-Disposition"),
        fallback
      );
      triggerBlobDownload(blob, filename);
      return filename;
    },

    async exportReport(format, payload) {
      const endpoint = format === "pdf" ? "/api/export/pdf" : "/api/export/excel";
      const res = await fetch(`${getBaseUrl()}${endpoint}`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });
      if (!res.ok) {
        throw await parseErrorResponse(res);
      }
      const blob = await res.blob();
      const ext = format === "pdf" ? "pdf" : "xlsx";
      const fallback = `portfolio_analysis_report.${ext}`;
      const filename = extractFilenameFromHeader(
        res.headers.get("Content-Disposition"),
        fallback
      );
      triggerBlobDownload(blob, filename);
      return filename;
    },
  };

  global.ApiClient = ApiClient;
})(window);
