# Investment Portfolio Dashboard – Investment Risk & Return Analysis

A lightweight, full-stack financial analytics web application for uploading CSV or Excel portfolio datasets and analyzing investment performance, risk, returns, asset allocation, and correlations.

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, [Plotly.js](https://plotly.com/javascript/) (static deployment ready for Vercel)
- **Backend:** Python FastAPI, Pandas, NumPy, OpenPyXL, ReportLab (kept cleanly separate under `backend/`)

## Project Structure

```text
.
├── frontend/
│   ├── index.html          # Semantic dashboard structure & navigation views
│   ├── css/styles.css      # Responsive financial analytics UI styling
│   └── js/
│       ├── config.js       # Runtime FastAPI endpoint resolver
│       ├── api.js          # Fetch client for uploads, filtering, sample data, and exports
│       ├── charts.js       # Plotly.js rendering for all 5 interactive charts
│       └── app.js          # Dashboard state, KPIs, drag-drop upload, preview & controls
├── backend/
│   ├── app/
│   │   ├── main.py         # FastAPI application & CORS configuration
│   │   ├── models.py       # Pydantic request schemas
│   │   ├── parser.py       # CSV/Excel ingestion & validation engine
│   │   ├── analytics.py    # Pandas/NumPy financial calculations
│   │   ├── sample_data.py  # Synthetic sample dataset generator (CSV & XLSX)
│   │   └── exporter.py     # Multi-sheet Excel & executive PDF report exporters
│   ├── tests/
│   │   └── test_analytics.py
│   └── requirements.txt
└── vercel.json             # Static frontend deployment config for Vercel
```

## Features

- **6 Dynamic KPI Cards:** Total Investment, Current Portfolio Value, Total Return %, Average Return, Portfolio Volatility, and Sharpe Ratio (with configurable risk-free rate).
- **5 Interactive Plotly.js Charts:**
  1. Portfolio Performance Line Chart (Market Value vs Invested Capital & Cumulative Return % toggle)
  2. Monthly Returns Bar Chart (cashflow-adjusted Modified Dietz returns)
  3. Asset Allocation Donut Chart (Asset & Category grouping toggle)
  4. Risk vs Return Scatter Plot (Volatility vs Return sized by portfolio weight)
  5. Asset Correlation Heatmap (pairwise Pearson correlation matrix)
- **Upload & Validation:** Drag-and-drop CSV/Excel upload, filename metadata, searchable dataset preview table, and itemized validation error reporting.
- **Date Range Filtering:** Dynamic Start/End date filtering recalculating all KPIs, tables, and charts via FastAPI.
- **Sample Dataset & Reports:** Downloadable synthetic sample datasets (`.csv` and `.xlsx`) plus PDF and multi-sheet Excel analytical report exports.

## Accepted Dataset Columns

Columns are matched case-insensitively with common aliases:

| Field | Required | Accepted Aliases |
| --- | --- | --- |
| `Date` | Yes | `Date`, `Valuation_Date`, `Trade_Date`, `Timestamp` |
| `Asset` | Yes | `Asset`, `Ticker`, `Symbol`, `Security`, `Holding` |
| `Invested_Amount` | Yes* | `Invested_Amount`, `Cost_Basis`, `Investment`, `Principal` |
| `Current_Value` | Yes* | `Current_Value`, `Market_Value`, `Portfolio_Value`, `Value` |
| `Category` | Optional | `Category`, `Asset_Class`, `Sector`, `Type` |

*Alternatively, supply `Quantity`, `Buy_Price`, and `Current_Price`.

## Local Development Setup

### 1. Start the Python FastAPI Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Serve the Static Frontend

In a second terminal from the repository root:

```powershell
python -m http.server 3000 --directory frontend
```

Open `http://127.0.0.1:3000` in your browser.

### 3. Run Automated Tests

```powershell
cd backend
pytest -v
```

## Deployment

- **Frontend (Vercel):** Deploy the repository to Vercel (`vercel.json` sets `"outputDirectory": "frontend"`). Use **Configure API Endpoint** in the sidebar (or `?api=https://your-fastapi-host.example.com`) to connect the deployed frontend to your hosted FastAPI service.
- **Backend (Separate Python Host):** Deploy `backend/` on Render, Railway, Fly.io, or Cloud Run with start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
