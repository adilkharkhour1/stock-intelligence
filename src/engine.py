from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable
import pandas as pd
import numpy as np

REQUIRED_COLUMNS = [
    "Region", "Store Name", "Store Code", "Specialcode1", "Merch Group",
    "Merch Sub Group", "Season", "Name", "Buyer Group", "Classification",
    "Line", "Barcode", "Color", "Sıze", "Length", "Customer deposit",
    "Warehouse", "RAYON", "Pasif Depo", "Location: Quantity", "Total Stock",
    "İnstallment", "Cash", "Is Triple Size", "Master Option Ref",
    "Last Sub-Warehouse Movement Date", "Last Acceptance Date",
    "Last 7 Days Sales Quantity", "Label Type", "Price Change Date",
    "Is Restricted",
]
NUMERIC_COLUMNS = [
    "Warehouse", "RAYON", "Total Stock", "Cash",
    "Last 7 Days Sales Quantity", "Customer deposit", "Pasif Depo",
    "Location: Quantity", "Is Restricted",
]
DISCOUNT_LABELS = {"KIRMIZI", "ILK FIYAT DEGISIM"}

class DataValidationError(ValueError):
    pass

def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Keep source terminology, but normalize accidental leading/trailing spaces.
    df.columns = [str(c).strip() for c in df.columns]
    return df

def validate_report(df: pd.DataFrame) -> pd.DataFrame:
    df = normalize_columns(df)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(
            "The uploaded file does not match the expected Report 1 structure. "
            "Missing columns: " + ", ".join(missing)
        )
    if df.empty:
        raise DataValidationError("The report contains headers but no data rows.")
    df = df.loc[:, REQUIRED_COLUMNS].copy()
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    for col in ["Specialcode1", "Merch Group", "Merch Sub Group", "Store Code",
                "Store Name", "Barcode", "Name", "Color", "Sıze", "Season",
                "Label Type"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    # Remove completely blank SKU/barcode rows without changing negative stock values.
    df = df[(df["Specialcode1"] != "") | (df["Barcode"] != "")]
    if df.empty:
        raise DataValidationError("No usable product rows were found.")
    return add_derived_fields(df)

def add_derived_fields(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    wh = out["Warehouse"]
    rayon = out["RAYON"]
    sales7 = out["Last 7 Days Sales Quantity"]
    out["Warehouse Only Barcode"] = ((wh > 0) & (rayon <= 0)).astype(int)
    # Primary operational objective: move excess barcode-level stock from sales area to warehouse.
    out["Sales Area Transfer Flag"] = (rayon > 4).astype(int)
    out["Suggested Transfer to Warehouse Qty"] = np.where(rayon > 4, rayon - 4, 0)
    # Legacy workbook analysis is retained as a separate reference rule.
    out["Rayon Overload Flag"] = (rayon >= 3).astype(int)
    out["Suggested Return Qty"] = np.where(rayon >= 3, rayon - 2, 0)
    label = out["Label Type"].str.upper().str.strip()
    out["Discount Flag"] = label.isin(DISCOUNT_LABELS).astype(int)
    out["Push Priority Score"] = np.select(
        [out["Warehouse Only Barcode"].eq(1) & sales7.ge(3),
         out["Warehouse Only Barcode"].eq(1) & sales7.gt(0)],
        [3, 2], default=np.where(out["Warehouse Only Barcode"].eq(1), 1, 0)
    ).astype(int)
    keep_qty = np.maximum(2, sales7)
    out["Smart Return Qty"] = np.where(
        (rayon >= 3) & (rayon > keep_qty), rayon - keep_qty, 0
    )
    out["Smart Push Flag"] = (out["Push Priority Score"] > 0).astype(int)
    out["Smart Return Flag"] = (out["Smart Return Qty"] > 0).astype(int)
    out["Discounted Stock Value"] = out["Total Stock"] * out["Cash"]
    out["No-Sale Discount Flag"] = (
        out["Discount Flag"].eq(1) & sales7.le(0)
    ).astype(int)
    return out

def load_report(file, filename: str | None = None) -> pd.DataFrame:
    name = (filename or getattr(file, "name", "") or "").lower()
    if name.endswith(".csv"):
        # Try UTF-8 first, then common Windows export encoding.
        try:
            raw = pd.read_csv(file, low_memory=False)
        except UnicodeDecodeError:
            if hasattr(file, "seek"): file.seek(0)
            raw = pd.read_csv(file, encoding="cp1252", low_memory=False)
    else:
        raw = pd.read_excel(file, sheet_name="Daily Report")
    return validate_report(raw)

def apply_filters(df: pd.DataFrame, store_codes=None, merch_groups=None, sub_groups=None,
                  seasons=None, search: str = "") -> pd.DataFrame:
    out = df
    if store_codes:
        out = out[out["Store Code"].isin(store_codes)]
    if merch_groups:
        out = out[out["Merch Group"].isin(merch_groups)]
    if sub_groups:
        out = out[out["Merch Sub Group"].isin(sub_groups)]
    if seasons:
        out = out[out["Season"].isin(seasons)]
    if search and search.strip():
        q = search.strip().lower()
        mask = (
            out["Specialcode1"].str.lower().str.contains(q, na=False) |
            out["Barcode"].str.lower().str.contains(q, na=False) |
            out["Name"].str.lower().str.contains(q, na=False)
        )
        out = out[mask]
    return out.copy()

def calculate_kpis(df: pd.DataFrame) -> dict:
    return {
        "total_stock": float(df["Total Stock"].sum()),
        "rayon_stock": float(df["RAYON"].sum()),
        "warehouse_stock": float(df["Warehouse"].sum()),
        "warehouse_only_barcodes": int(df["Warehouse Only Barcode"].sum()),
        "sales_area_transfer_barcodes": int(df["Sales Area Transfer Flag"].sum()),
        "sales_area_transfer_qty": float(df["Suggested Transfer to Warehouse Qty"].sum()),
        "rayon_overload_barcodes": int(df["Rayon Overload Flag"].sum()),
        "suggested_return_qty": float(df["Suggested Return Qty"].sum()),
        "smart_return_qty": float(df["Smart Return Qty"].sum()),
        "discounted_stock_qty": float(df.loc[df["Discount Flag"].eq(1), "Total Stock"].sum()),
        "discounted_stock_value": float(df.loc[df["Discount Flag"].eq(1), "Discounted Stock Value"].sum()),
        "no_sale_discounted_qty": float(df.loc[df["No-Sale Discount Flag"].eq(1), "Total Stock"].sum()),
        "push_opportunities": int(df["Smart Push Flag"].sum()),
        "push_priority_high": int(df["Push Priority Score"].eq(3).sum()),
        "push_priority_medium": int(df["Push Priority Score"].eq(2).sum()),
        "active_skus": int(df.loc[df["Total Stock"].gt(0), "Specialcode1"].replace("", np.nan).nunique()),
    }

def build_merch_analysis(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["Merch Group", "Merch Sub Group"], dropna=False, as_index=False).agg(
        **{
            "Total Stock": ("Total Stock", "sum"),
            "Rayon Stock": ("RAYON", "sum"),
            "Warehouse Stock": ("Warehouse", "sum"),
            "Warehouse-only Barcodes": ("Warehouse Only Barcode", "sum"),
            "Sales Area Transfer Barcodes": ("Sales Area Transfer Flag", "sum"),
            "Suggested Transfer to Warehouse Qty": ("Suggested Transfer to Warehouse Qty", "sum"),
            "Rayon Overload Barcodes": ("Rayon Overload Flag", "sum"),
            "Suggested Return Qty": ("Suggested Return Qty", "sum"),
            "Discounted Stock Qty": ("Total Stock", lambda s: s[df.loc[s.index, "Discount Flag"].eq(1)].sum()),
            "Avg Unit Price (Cash)": ("Cash", lambda s: s[df.loc[s.index, "Discount Flag"].eq(1)].mean() if df.loc[s.index, "Discount Flag"].eq(1).any() else 0),
        }
    )
    return g.sort_values(["Merch Group", "Merch Sub Group"])

def build_sku_analysis(df: pd.DataFrame) -> pd.DataFrame:
    sku = df[df["Specialcode1"].ne("")].groupby("Specialcode1", as_index=False).agg(
        Product=("Name", "first"),
        Merch_Group=("Merch Group", "first"),
        Merch_Sub_Group=("Merch Sub Group", "first"),
        Total_Stock=("Total Stock", "sum"),
        Rayon_Stock=("RAYON", "sum"),
        Warehouse_Stock=("Warehouse", "sum"),
        Sales_7D=("Last 7 Days Sales Quantity", "sum"),
    )
    sku["SKU on Rayon"] = sku["Rayon_Stock"].gt(0)
    sku["Warehouse-only SKU"] = sku["Warehouse_Stock"].gt(0) & sku["Rayon_Stock"].le(0)
    sku["Active SKU"] = sku["Total_Stock"].gt(0)
    return sku

def build_action_lists(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    cols = ["Barcode", "Specialcode1", "Merch Group", "Merch Sub Group", "Name",
            "Color", "Sıze", "Warehouse", "RAYON", "Last 7 Days Sales Quantity",
            "Push Priority Score", "Sales Area Transfer Flag", "Suggested Transfer to Warehouse Qty",
            "Suggested Return Qty", "Smart Return Qty",
            "Cash", "Total Stock", "Label Type"]
    push = df[df["Smart Push Flag"].eq(1)].copy()
    push = push.sort_values(["Push Priority Score", "Last 7 Days Sales Quantity", "Warehouse"],
                            ascending=[False, False, False])
    transfer = df[df["Sales Area Transfer Flag"].eq(1)].copy()
    transfer = transfer.sort_values(["Suggested Transfer to Warehouse Qty", "RAYON", "Last 7 Days Sales Quantity"], ascending=[False, False, True])
    overload = df[df["Rayon Overload Flag"].eq(1)].copy()
    overload = overload.sort_values(["RAYON", "Last 7 Days Sales Quantity"], ascending=[False, True])
    smart_return = df[df["Smart Return Flag"].eq(1)].copy()
    smart_return = smart_return.sort_values(["Smart Return Qty", "RAYON"], ascending=False)
    discounts = df[df["Discount Flag"].eq(1)].copy()
    discounts = discounts.sort_values(["Discounted Stock Value", "Total Stock"], ascending=False)
    return {
        "Sales Area to Warehouse": transfer[cols],
        "Warehouse Push": push[cols],
        "Rayon Overload": overload[cols],
        "Smart Returns": smart_return[cols],
        "Discount Intelligence": discounts[cols + ["Discounted Stock Value", "No-Sale Discount Flag"]],
    }

def build_ai_context(df: pd.DataFrame) -> dict:
    k = calculate_kpis(df)
    merch = build_merch_analysis(df)
    actions = build_action_lists(df)
    return {
        "kpis": k,
        "merch_groups": merch.head(15).to_dict(orient="records"),
        "top_sales_area_transfers": actions["Sales Area to Warehouse"].head(10).drop(columns=["Barcode"], errors="ignore").to_dict(orient="records"),
        "top_push": actions["Warehouse Push"].head(10).drop(columns=["Barcode"], errors="ignore").to_dict(orient="records"),
        "top_smart_returns": actions["Smart Returns"].head(10).drop(columns=["Barcode"], errors="ignore").to_dict(orient="records"),
        "top_discount_exposure": actions["Discount Intelligence"].head(10).drop(columns=["Barcode"], errors="ignore").to_dict(orient="records"),
        "note": "Aggregated KPIs and limited top action rows only. No full raw report is sent."
    }
