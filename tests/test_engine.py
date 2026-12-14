import sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from engine import validate_report, calculate_kpis, build_sku_analysis, build_action_lists

def sample():
    return pd.DataFrame({
        "Region":["N","N","N"], "Store Name":["Store"]*3, "Store Code":["MA09"]*3,
        "Specialcode1":["SKU1","SKU1","SKU2"], "Merch Group":["BU","BU","BG"],
        "Merch Sub Group":["BUA","BUA","BGA"], "Season":["S5"]*3, "Name":["A","A","B"],
        "Buyer Group":[""]*3, "Classification":[""]*3, "Line":[""]*3,
        "Barcode":["1","2","3"], "Color":[""]*3, "Sıze":["M","L","S"],
        "Length":[None]*3, "Customer deposit":[0]*3, "Warehouse":[5,0,0],
        "RAYON":[0,4,1], "Pasif Depo":[0]*3, "Location: Quantity":[0]*3,
        "Total Stock":[5,4,1], "İnstallment":[None]*3, "Cash":[100,100,50],
        "Is Triple Size":[0]*3, "Master Option Ref":[None]*3,
        "Last Sub-Warehouse Movement Date":[None]*3, "Last Acceptance Date":[None]*3,
        "Last 7 Days Sales Quantity":[4,1,0], "Label Type":["KIRMIZI","ILK FIYAT DEGISIM","NORMAL"],
        "Price Change Date":[None]*3, "Is Restricted":[0]*3,
    })

def test_rules_and_kpis():
    df = validate_report(sample())
    assert df["Warehouse Only Barcode"].tolist() == [1,0,0]
    assert df["Push Priority Score"].tolist() == [3,0,0]
    assert df["Suggested Return Qty"].tolist() == [0,2,0]
    assert df["Smart Return Qty"].tolist() == [0,2,0]
    assert df["Discount Flag"].tolist() == [1,1,0]
    k = calculate_kpis(df)
    assert k["total_stock"] == 10
    assert k["warehouse_only_barcodes"] == 1
    assert k["discounted_stock_qty"] == 9

def test_sku_uses_specialcode1_not_barcode():
    df = validate_report(sample())
    sku = build_sku_analysis(df)
    assert len(sku) == 2
    assert sku.loc[sku["Specialcode1"] == "SKU1", "Total_Stock"].iloc[0] == 9

def test_action_lists():
    df = validate_report(sample())
    actions = build_action_lists(df)
    assert len(actions["Warehouse Push"]) == 1
    assert len(actions["Smart Returns"]) == 1

def test_primary_sales_area_to_warehouse_rule_is_strictly_more_than_four():
    data = sample()
    data.loc[1, "RAYON"] = 4
    data.loc[2, "RAYON"] = 5
    df = validate_report(data)
    assert df["Sales Area Transfer Flag"].tolist() == [0, 0, 1]
    assert df["Suggested Transfer to Warehouse Qty"].tolist() == [0, 0, 1]
    actions = build_action_lists(df)
    assert actions["Sales Area to Warehouse"]["Barcode"].tolist() == ["3"]
