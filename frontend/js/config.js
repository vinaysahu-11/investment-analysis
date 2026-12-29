/**
 * Frontend Runtime Configuration
 * Resolves the FastAPI backend URL from URL parameters, localStorage, or environment defaults.
 */
(function (global) {
  "use strict";

  const STORAGE_KEY = "portfolio_dashboard_api_url";

  function getDefaultApiUrl() {
    const hostname = global.location.hostname;
    if (hostname === "localhost" || hostname === "127.0.0.1" || hostname === "") {
      return "http://127.0.0.1:8000";
    }
    // On hosted deployments (e.g. Vercel), default to same-origin /api routes
    return "";
  }

  function normalizeUrl(url) {
    return String(url || "").trim().replace(/\/+$/, "");
  }

  function resolveInitialApiUrl() {
    const params = new URLSearchParams(global.location.search);
    const queryApi = params.get("api");
    if (queryApi) {
      const cleaned = normalizeUrl(queryApi);
      if (cleaned) {
        global.localStorage.setItem(STORAGE_KEY, cleaned);
        return cleaned;
      }
    }

    const saved = global.localStorage.getItem(STORAGE_KEY);
    if (saved) {
      return normalizeUrl(saved);
    }

    return getDefaultApiUrl();
  }

  global.AppConfig = {
    STORAGE_KEY,
    getApiBaseUrl() {
      return resolveInitialApiUrl();
    },
    setApiBaseUrl(url) {
      const cleaned = normalizeUrl(url);
      if (cleaned) {
        global.localStorage.setItem(STORAGE_KEY, cleaned);
      } else {
        global.localStorage.removeItem(STORAGE_KEY);
      }
      return cleaned;
    },
    resetApiBaseUrl() {
      global.localStorage.removeItem(STORAGE_KEY);
      return getDefaultApiUrl();
    },
  };
})(window);
