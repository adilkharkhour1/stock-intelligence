from pathlib import Path
import os, sys
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

from engine import (load_report as engine_load_report, validate_report, REQUIRED_COLUMNS,
                    apply_filters, calculate_kpis, build_merch_analysis,
                    build_sku_analysis, build_action_lists, build_ai_context,
                    DataValidationError)
from exports import make_excel_export


def load_report(uploaded_file, filename=None):
    """Load Report 1 without requiring a specific Excel worksheet name.

    This wrapper is deliberately inside app.py so users only need to replace
    this file; it does not depend on updating src/engine.py.
    """
    file_name = (filename or getattr(uploaded_file, "name", "") or "").lower()
    if file_name.endswith(".csv"):
        return engine_load_report(uploaded_file, filename)

    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        workbook = pd.ExcelFile(uploaded_file)
        # Prefer the expected tab, but accept exports named Sheet1 or anything else.
        candidates = []
        if "Daily Report" in workbook.sheet_names:
            candidates.append("Daily Report")
        candidates.extend(name for name in workbook.sheet_names if name not in candidates)

        missing_by_sheet = {}
        for sheet_name in candidates:
            headers = pd.read_excel(workbook, sheet_name=sheet_name, nrows=0).columns
            normalized_headers = {str(column).strip() for column in headers}
            missing = [column for column in REQUIRED_COLUMNS if column not in normalized_headers]
            if not missing:
                raw = pd.read_excel(workbook, sheet_name=sheet_name)
                return validate_report(raw)
            missing_by_sheet[sheet_name] = missing

        details = "; ".join(
            f"{sheet}: missing {', '.join(columns[:6])}" +
            (f" (+{len(columns)-6} more)" if len(columns) > 6 else "")
            for sheet, columns in missing_by_sheet.items()
        )
        raise DataValidationError(
            "The Excel file was opened, but no worksheet contains all required Report 1 columns. "
            f"Worksheets checked: {details}"
        )
    except DataValidationError:
        raise
    except Exception as exc:
        raise DataValidationError(
            f"Could not read the uploaded Excel file. Check that it is a valid, unprotected Excel workbook. Details: {exc}"
        ) from exc

st.set_page_config(page_title="Stock Intelligence", page_icon="📦", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] {font-family: 'Inter', sans-serif;}
.stApp {background: linear-gradient(180deg,#f5f8fc 0%,#f8fafc 42%,#ffffff 100%);}
.block-container {padding: 1.4rem 2.2rem 2.4rem 2.2rem; max-width: 1800px;}
#MainMenu, footer {visibility:hidden;}
header[data-testid="stHeader"] {background:rgba(255,255,255,.78);}
.si-hero {background:linear-gradient(115deg,#102a43 0%,#155e75 52%,#0f766e 100%); color:white;padding:26px 30px;border-radius:22px;margin:0 0 18px 0; box-shadow:0 12px 30px rgba(15,50,70,.16);}
.si-eyebrow {font-size:12px;letter-spacing:2px;text-transform:uppercase; color:#b8e5e2;font-weight:700;margin-bottom:7px;}
.si-title {font-size:32px;font-weight:800;line-height:1.15;margin:0;}
.si-subtitle {font-size:14px;color:#d8e8ee;margin-top:8px;}
.si-pill {display:inline-block;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.22); padding:7px 12px;border-radius:30px;font-size:12px;margin-top:14px;color:#f0fdfa;}
.si-section {font-size:19px;font-weight:750;color:#102a43;margin:8px 0 12px 0;}
[data-testid="stMetric"] {background:linear-gradient(145deg,#ffffff,#f2f7fa); border:1px solid #e2eaf0;padding:16px 18px;border-radius:16px; box-shadow:0 5px 16px rgba(15,23,42,.045);min-height:112px;}
[data-testid="stMetricLabel"] {font-weight:650;color:#526477;font-size:13px;}
[data-testid="stMetricValue"] {font-weight:800;color:#102a43;}
div[data-testid="stDataFrame"] {border:1px solid #e3eaf1;border-radius:14px;overflow:hidden;}
.stButton>button, .stDownloadButton>button {border-radius:11px;font-weight:650; border:1px solid #d8e3eb;padding:.55rem 1rem;}
.stButton>button[kind="primary"] {background:linear-gradient(100deg,#0f766e,#155e75);border:0;}
.stTabs [data-baseweb="tab-list"] {gap:8px;}
.stTabs [data-baseweb="tab"] {background:#edf3f7;border-radius:10px 10px 0 0;padding:10px 16px;}
div[data-testid="stFileUploader"] {background:white;border:1px dashed #a9bbc9;border-radius:15px;padding:10px;}
div[data-testid="stMultiSelect"] [data-baseweb="select"] {background:#fff;border-radius:10px;}
hr {border-color:#e5edf3;}
@media(max-width:900px){.block-container{padding:1rem .8rem;}.si-title{font-size:25px;}}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="si-hero">
  <div class="si-eyebrow">Retail operations intelligence</div>
  <div class="si-title">📦 Stock Intelligence</div>
  <div class="si-subtitle">Turn stock data into clear, prioritized store actions.</div>
  <div class="si-pill">REPORT 1 ANALYTICS&nbsp;&nbsp; • &nbsp;&nbsp;BARCODE-LEVEL CONTROL&nbsp;&nbsp; • &nbsp;&nbsp;SKU INSIGHTS</div>
</div>
""", unsafe_allow_html=True)

# Start with an empty workspace. The user must upload the latest report explicitly.
if "stock_df" not in st.session_state:
    st.session_state.stock_df = None
    st.session_state.source_name = ""
if "upload_widget_version" not in st.session_state:
    st.session_state.upload_widget_version = 0
if st.session_state.get("source_name") == "Stock Intelligence Dashboard - sample.xlsx":
    st.session_state.stock_df = None
    st.session_state.source_name = ""

# Upload is placed in the main workspace, not in the sidebar.
upload_col, source_col = st.columns([1.35, 2.65], gap="large")
with upload_col:
    st.markdown('<div class="si-section">01 · Data workspace</div>', unsafe_allow_html=True)
    if st.button("Reset Workspace", key="reset_workspace"):
        for key in ["stock_df", "source_name", "upload_signature", "ai_result"]:
            st.session_state.pop(key, None)
        st.session_state.stock_df = None
        st.session_state.source_name = ""
        st.session_state.upload_widget_version += 1
        st.rerun()

    upload = st.file_uploader("Upload latest Report 1", type=["xlsx", "xls", "csv"],
        help="Excel files can use Daily Report or another worksheet such as Sheet1, provided the required Report 1 columns are present.",
        key=f"report_upload_{st.session_state.upload_widget_version}")
    if upload is not None:
        try:
            signature = (upload.name, upload.size)
            if st.session_state.get("upload_signature") != signature:
                st.session_state.stock_df = load_report(upload, upload.name)
                st.session_state.source_name = upload.name
                st.session_state.upload_signature = signature
                st.session_state.ai_result = None
                st.success(f"Loaded {len(st.session_state.stock_df):,} product rows.")
        except Exception as exc:
            st.error(str(exc))
with source_col:
    st.markdown('<div class="si-section">02 · Current data status</div>', unsafe_allow_html=True)
    if st.session_state.stock_df is not None:
        _loaded = st.session_state.stock_df
        _a, _b, _c = st.columns(3)
        _a.metric("Source file", st.session_state.source_name, help="Currently loaded Report 1 file")
        _b.metric("Barcode rows", f"{len(_loaded):,}")
        _c.metric("Stores", f"{_loaded['Store Code'].nunique():,}")
        st.success("Report loaded successfully · Dashboard and analysis are ready.")
    else:
        st.info("No report loaded yet. Upload your latest Report 1 file to populate the dashboard. The workspace starts empty.")

page = st.radio("WORKSPACE", [
    "Executive Dashboard", "Warehouse Push", "Rayon Overload & Returns",
    "SKU Variety", "Merch Analysis", "AI Stock Analyst"
], horizontal=True, label_visibility="collapsed")

df = st.session_state.stock_df
if df is None:
    st.markdown('<div class="si-section">Your workspace is ready</div>', unsafe_allow_html=True)
    st.info("Upload the latest Report 1 above. The application will validate the columns and build your stock dashboard automatically.")
    st.stop()

st.markdown('<div class="si-section">03 · Analysis filters</div>', unsafe_allow_html=True)
with st.container(border=True):
    _f1, _f2, _f3, _f4 = st.columns([1, 1.2, 1.4, 1])
    store_options = sorted(df["Store Code"].dropna().astype(str).unique().tolist())
    merch_options = sorted(df["Merch Group"].dropna().astype(str).unique().tolist())
    with _f1:
        selected_stores = st.multiselect("Store", store_options, default=store_options)
    with _f2:
        selected_merch = st.multiselect("Merch Group", merch_options, default=merch_options)
    filtered_merch = df[df["Merch Group"].isin(selected_merch)] if selected_merch else df.iloc[0:0]
    subgroup_options = sorted(filtered_merch["Merch Sub Group"].dropna().astype(str).unique().tolist())
    with _f3:
        selected_subgroups = st.multiselect("Sub Merch Group", subgroup_options, default=subgroup_options)
    season_options = sorted(df["Season"].dropna().astype(str).unique().tolist())
    with _f4:
        selected_seasons = st.multiselect("Season", season_options, default=season_options)
    st.caption("Filters apply to every page. Clear a selection to exclude that category; reselect all values to restore the full report.")

view = apply_filters(df, selected_stores, selected_merch, selected_subgroups, selected_seasons)
k = calculate_kpis(view)
merch = build_merch_analysis(view)
sku = build_sku_analysis(view)
actions = build_action_lists(view)

def metric_row(items):
    cols = st.columns(len(items), gap="medium")
    for col, (label, value, help_text) in zip(cols, items):
        col.metric(label, value, help=help_text)

def show_table(frame, height=440):
    st.dataframe(frame, use_container_width=True, height=height, hide_index=True)

if page == "Executive Dashboard":
    # Executive overview only: this block is intentionally self-contained so
    # the other workspace pages and their behaviour remain unchanged.
    st.markdown("""
    <div style="background:linear-gradient(110deg,#e8f5f4 0%,#f2f7fb 60%,#ffffff 100%);
                border:1px solid #dcebe9;border-radius:18px;padding:20px 24px;margin:4px 0 18px 0;">
      <div style="font-size:11px;font-weight:800;letter-spacing:1.5px;color:#0f766e;text-transform:uppercase;">
        Executive overview · Current filtered report</div>
      <div style="font-size:23px;font-weight:800;color:#102a43;margin-top:5px;">
        Stock position & priority actions</div>
      <div style="font-size:13px;color:#526477;margin-top:6px;">
        Monitor inventory distribution, identify excess sales-area quantities and prioritize stock movements.
      </div>
    </div>
    """, unsafe_allow_html=True)
    st.caption(f"Analysis covers {len(view):,} barcode rows across {view['Store Code'].nunique()} store(s), based on the filters above.")

    # Primary operational objective
    st.markdown('<div class="si-section">01 · Sales area transfer priority</div>', unsafe_allow_html=True)
    st.caption("Main objective: identify barcode-level quantities above 4 pcs in RAYON and transfer the excess to the warehouse.")
    p1, p2, p3 = st.columns([1, 1, 1])
    p1.metric("Transfer candidates", f"{k['sales_area_transfer_barcodes']:,}", help="Barcode rows with RAYON quantity greater than 4 pcs")
    p2.metric("Suggested transfer quantity", f"{k['sales_area_transfer_qty']:,.0f} pcs", help="Excess above 4 pcs per eligible barcode")
    p3.metric("Warehouse push opportunities", f"{k['push_opportunities']:,}", help="Warehouse-only barcodes that may need replenishment to RAYON")

    st.markdown('<div class="si-section">02 · Inventory position</div>', unsafe_allow_html=True)
    inv1, inv2, inv3, inv4 = st.columns(4)
    inv1.metric("Total stock", f"{k['total_stock']:,.0f} pcs", help="Sum of Total Stock")
    inv2.metric("Rayon stock", f"{k['rayon_stock']:,.0f} pcs", help="Sum of RAYON")
    inv3.metric("Warehouse stock", f"{k['warehouse_stock']:,.0f} pcs", help="Sum of Warehouse")
    inv4.metric("Warehouse-only barcodes", f"{k['warehouse_only_barcodes']:,}", help="Warehouse greater than zero and RAYON equal to zero")

    st.markdown('<div class="si-section">03 · Stock distribution</div>', unsafe_allow_html=True)
    chart_left, chart_right = st.columns([0.9, 1.5], gap="large")
    with chart_left:
        st.markdown("**Stock by location**")
        loc = pd.DataFrame({"Location": ["RAYON", "Warehouse"],
                            "Quantity": [k["rayon_stock"], k["warehouse_stock"]]})
        fig_loc = px.pie(loc, names="Location", values="Quantity", hole=0.68,
                         template="plotly_white")
        fig_loc.update_traces(textposition="inside", textinfo="percent+label",
                              marker=dict(line=dict(color="white", width=3)))
        fig_loc.update_layout(height=330, margin=dict(l=8, r=8, t=12, b=8),
                              showlegend=False, paper_bgcolor="rgba(0,0,0,0)",
                              plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_loc, use_container_width=True, config={"displayModeBar": False})
    with chart_right:
        st.markdown("**Stock by merch group**")
        mg = view.groupby("Merch Group", as_index=False)[["Total Stock", "RAYON", "Warehouse"]].sum()
        mg_long = mg.melt(id_vars="Merch Group", var_name="Stock location", value_name="Quantity")
        fig_merch = px.bar(mg_long, x="Quantity", y="Merch Group", color="Stock location",
                           barmode="group", orientation="h", template="plotly_white",
                           color_discrete_sequence=["#0f766e", "#8ba5b8", "#d5a64a"])
        fig_merch.update_layout(height=330, margin=dict(l=8, r=8, t=12, b=8),
                                legend_title_text="", paper_bgcolor="rgba(0,0,0,0)",
                                plot_bgcolor="rgba(0,0,0,0)", yaxis_title="", xaxis_title="Pieces")
        st.plotly_chart(fig_merch, use_container_width=True, config={"displayModeBar": False})

    st.markdown('<div class="si-section">04 · Returns & discount indicators</div>', unsafe_allow_html=True)
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Smart return quantity", f"{k['smart_return_qty']:,.0f} pcs", help="Demand-aware return quantity")
    r2.metric("Discounted stock quantity", f"{k['discounted_stock_qty']:,.0f} pcs", help="KIRMIZI or ILK FIYAT DEGISIM labels")
    r3.metric("Discounted stock value", f"{k['discounted_stock_value']:,.0f}", help="Total Stock multiplied by Cash for flagged rows")
    r4.metric("No-sale discounted stock", f"{k['no_sale_discounted_qty']:,.0f} pcs", help="Discount-flagged stock with zero sales in the last 7 days")

    st.markdown('<div class="si-section">05 · Product assortment</div>', unsafe_allow_html=True)
    st.metric("Active SKUs", f"{k['active_skus']:,}", help="Distinct Specialcode1 references with Total Stock greater than zero")

    st.markdown('<div class="si-section">06 · Priority action queue</div>', unsafe_allow_html=True)
    queue = pd.concat([
        actions["Sales Area to Warehouse"].head(8).assign(Action="TRANSFER TO WAREHOUSE"),
        actions["Warehouse Push"].head(8).assign(Action="PUSH TO RAYON"),
    ], ignore_index=True)
    if not queue.empty:
        show_table(queue[["Action", "Specialcode1", "Merch Group", "Merch Sub Group", "Name",
                          "Warehouse", "RAYON", "Last 7 Days Sales Quantity",
                          "Push Priority Score", "Suggested Transfer to Warehouse Qty", "Smart Return Qty"]], height=390)
    else:
        st.info("No priority actions were found for the selected filters.")

    st.download_button("⬇️ Download current dashboard data", make_excel_export({
        "Filtered Source": view, "Merch Analysis": merch, "SKU Analysis": sku,
        **actions
    }), file_name="stock_intelligence_export.xlsx",
       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "Warehouse Push":
    st.markdown('<div class="si-section">Warehouse → Rayon · Push opportunities</div>', unsafe_allow_html=True)
    st.info("Priority score: 3 = at least 3 sales in the last 7 days; 2 = 1–2 sales; 1 = no sales. Only warehouse-only barcodes are included.")
    push = actions["Warehouse Push"]
    metric_row([("Push candidates", f"{len(push):,}", "Warehouse > 0 and Rayon <= 0"),
                ("High priority", f"{k['push_priority_high']:,}", "3+ sales in last 7 days"),
                ("Medium priority", f"{k['push_priority_medium']:,}", "1–2 sales in last 7 days")])
    if not push.empty:
        st.plotly_chart(px.histogram(push, x="Push Priority Score", nbins=3,
                                     title="Push candidates by demand priority",
                                     template="plotly_white"), use_container_width=True)
    show_table(push)
    st.download_button("Export push list", make_excel_export({"Warehouse Push": push}),
                       "warehouse_push.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "Rayon Overload & Returns":
    st.markdown('<div class="si-section">Rayon overload & smart return review</div>', unsafe_allow_html=True)
    st.caption("Two distinct rules are shown: basic overload return = Rayon − 2; smart return keeps the higher of 2 pcs or observed 7-day sales.")
    basic = actions["Rayon Overload"]
    smart = actions["Smart Returns"]
    c1,c2 = st.columns(2)
    c1.metric("Rayon ≥ 3 barcode rows", f"{len(basic):,}")
    c2.metric("Smart return candidates", f"{len(smart):,}")
    tab1, tab2 = st.tabs(["Overload ≥ 3 pcs", "Demand-aware smart returns"])
    with tab1: show_table(basic)
    with tab2: show_table(smart)
    st.download_button("Export return review", make_excel_export({"Rayon Overload": basic, "Smart Returns": smart}),
                       "rayon_return_review.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "SKU Variety":
    st.markdown('<div class="si-section">SKU-level variety optimization</div>', unsafe_allow_html=True)
    st.caption("SKU identity is Specialcode1, not Barcode. Barcode rows are aggregated before evaluating SKU coverage.")
    a,b,c,d = st.columns(4)
    a.metric("Active SKUs", f"{int(sku['Active SKU'].sum()):,}")
    b.metric("SKUs on Rayon", f"{int(sku['SKU on Rayon'].sum()):,}")
    c.metric("Warehouse-only SKUs", f"{int(sku['Warehouse-only SKU'].sum()):,}")
    d.metric("Rayon SKU coverage", f"{(sku['SKU on Rayon'].sum()/max(sku['Active SKU'].sum(),1)):.1%}")
    by_merch = sku.groupby("Merch_Group", as_index=False).agg(
        Active_SKUs=("Active SKU","sum"), SKUs_on_Rayon=("SKU on Rayon","sum"),
        Warehouse_only_SKUs=("Warehouse-only SKU","sum"))
    st.plotly_chart(px.bar(by_merch, x="Merch_Group",
                           y=["SKUs_on_Rayon","Warehouse_only_SKUs"],
                           barmode="group", title="SKU coverage by merch group",
                           template="plotly_white"), use_container_width=True)
    st.markdown("**Warehouse-only SKU opportunities**")
    show_table(sku[sku["Warehouse-only SKU"]].sort_values("Warehouse_Stock", ascending=False))
    st.download_button("Export SKU analysis", make_excel_export({"SKU Analysis": sku, "Merch Coverage": by_merch}),
                       "sku_variety.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "Merch Analysis":
    st.markdown('<div class="si-section">Merch group & sub-group analysis</div>', unsafe_allow_html=True)
    show_table(merch, height=560)
    st.download_button("Export merch analysis", make_excel_export({"Merch Analysis": merch}),
                       "merch_analysis.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "AI Stock Analyst":
    st.markdown('<div class="si-section">AI stock analyst</div>', unsafe_allow_html=True)
    st.warning("AI analysis sends a limited summary and selected top action rows to the OpenAI API. It does not send the full source report. Use only if your company permits external AI processing.")
    st.markdown("The AI will review the current filters and provide an operational brief. It will not automatically change stock or create transactions.")
    if not os.getenv("OPENAI_API_KEY"):
        st.info("To enable AI, add OPENAI_API_KEY to the local .env file. See .env.example.")
    if st.button("Generate AI stock brief", type="primary"):
        with st.spinner("Analyzing selected stock summary..."):
            try:
                from ai_assistant import generate_stock_brief
                result = generate_stock_brief(build_ai_context(view))
                st.session_state.ai_result = result
            except Exception as exc:
                st.error(f"AI request failed: {exc}")
    if st.session_state.get("ai_result"):
        st.markdown(st.session_state.ai_result)

st.divider()
st.caption("Stock Intelligence · Validate operational actions before execution.")
