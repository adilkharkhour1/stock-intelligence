# Stock Intelligence — Local Python Project

A local Streamlit application that converts the supplied Excel stock dashboard into a modular Python application. Its primary operational purpose is to detect barcode-level products with more than 4 pcs in the sales area (RAYON) and recommend transferring the excess quantity to the warehouse.

## What is included

- Executive dashboard with stock, warehouse, rayon, push, return and discount KPIs.
- **Primary action list: Sales Area → Warehouse** — detects each barcode with `RAYON > 4` and recommends transferring `RAYON - 4`, leaving 4 pcs in the sales area.
- Report 1 upload from Excel (`Daily Report` sheet) or CSV.
- Stock Explorer with SKU/barcode/product search.
- Warehouse → Rayon push opportunities with demand priority.
- Rayon overload and demand-aware smart return review.
- Discount / price-change intelligence.
- SKU variety optimization using `Specialcode1` as the SKU key.
- Merch group and sub-group analysis.
- Excel exports for each workspace.
- Optional AI stock brief. The AI call is manual and sends only a compact summary plus limited top action rows, not the full source file.

## Important source logic carried into the redesigned engine

The engine is based on the rules found in the supplied workbook:

1. Warehouse-only barcode: `Warehouse > 0` and `RAYON <= 0`.
2. **Primary transfer rule:** barcode-level sales-area stock is eligible when `RAYON > 4`.
3. Suggested transfer to warehouse: `RAYON - 4`, leaving 4 pcs in the sales area.
4. Legacy workbook rayon overload reference: `RAYON >= 3`; basic suggested return: `RAYON - 2` when Rayon is at least 3. This is retained as a separate analysis and does not replace the primary >4 transfer rule.
5. Discount / price-change labels: `KIRMIZI` and `ILK FIYAT DEGISIM`.
6. Push priority for warehouse-only barcodes: 3 when 7-day sales >= 3; 2 when sales > 0; otherwise 1.
7. Smart return keeps at least `max(2 pcs, Last 7 Days Sales Quantity)` on Rayon.
8. SKU variety is evaluated on `Specialcode1`, not Barcode.
9. Discount stock value is calculated as `Total Stock × Cash`. The source report does not contain original price or markdown percentage.

The primary business workflow is **Sales Area → Warehouse** using the strict `RAYON > 4` barcode threshold. The legacy overload and demand-aware smart-return calculations are retained separately for comparison and should not be confused with the primary transfer rule.

## Run on Windows

1. Install Python 3.11 or newer.
2. Extract this project folder.
3. Double-click `run_windows.bat`.
4. On first launch, the script creates a virtual environment and installs the requirements.
5. The app opens in your browser at `http://localhost:8501`.

You can also run manually:

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
streamlit run app.py
```

## Data input

The included workbook in `data/` is a demo snapshot from the uploaded file. It is included so the app can start immediately.

For real use, upload the latest Report 1 file:
- Excel: must contain a worksheet named `Daily Report`.
- CSV: must contain the same source column headers as the `Daily Report` source sheet.
- The source structure must include columns A:AE from the workbook. Helper formula columns AF:AU are not required; Python recalculates the derived fields.

The app validates required column names before analysis. It does not overwrite the source workbook.

## AI setup and privacy

AI is optional. To enable it:

1. Copy `.env.example` to `.env`.
2. Add your own `OPENAI_API_KEY`.
3. Restart the app.
4. Open **AI Stock Analyst** and click **Generate AI stock brief**.

The AI request is manual. The app sends aggregated KPIs and a limited selection of top action rows. It does not send the full raw report or barcode field. Do not use external AI with company data unless your organization's data policy allows it. Never share or commit `.env`.

## Project structure

```text
stock_intelligence_project/
├── app.py                 # Streamlit UI and page navigation
├── src/
│   ├── engine.py           # Validation, calculations, analysis and action lists
│   ├── ai_assistant.py     # Optional OpenAI integration
│   └── exports.py          # Excel export generation
├── data/
│   └── Stock Intelligence Dashboard - sample.xlsx
├── tests/
│   └── test_engine.py
├── .env.example
├── requirements.txt
└── run_windows.bat
```

## Current prototype boundaries

- This is a local, single-user prototype. It does not write back to LCW systems or execute stock transfers.
- No historical trend analysis is calculated from one snapshot. Historical comparisons require storing multiple dated Report 1 snapshots.
- "Push" and "return" are recommendations for manager review, not confirmed transactions.
- Store-level, merch and season filters are applied before calculating the visible KPIs.
- Validate the calculated outputs against a fresh operational report before using them for stock decisions.
