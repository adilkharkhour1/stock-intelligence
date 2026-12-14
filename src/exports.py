from io import BytesIO
import pandas as pd

def make_excel_export(data: dict[str, pd.DataFrame]) -> bytes:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, frame in data.items():
            safe = name[:31]
            frame.to_excel(writer, sheet_name=safe, index=False)
            ws = writer.sheets[safe]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col_cells in ws.columns:
                width = min(max(max(len(str(c.value or "")) for c in col_cells[:200]) + 2, 12), 36)
                ws.column_dimensions[col_cells[0].column_letter].width = width
    return buffer.getvalue()
