"""
Web app: Physical progress of items from work completed.xlsx, grouped by estimate.
- Bills sheet: Bill qty from latest Bill No per item; Physical progress = Bill qty / Agt Qty.
"""
from pathlib import Path

import pandas as pd
from flask import Flask, render_template, jsonify

app = Flask(__name__)

EXCEL_PATH = Path(__file__).resolve().parent / "work completed.xlsx"

# Column name variants (first match wins)
BILL_NO_NAMES = ["Bill No", "Bill No.", "BillNo", "bill no"]
BILL_QTY_NAMES = ["Bill qty", "Bill Qty", "Bill Qty.", "bill qty"]
AGT_QTY_NAMES = ["Agt Qty", "Agt qty", "Agt Qty.", "agt qty"]
ESTIMATE_NAMES = ["Estimate", "Estimate No", "Estimate No.", "Estimate No", "Est"]
ITEM_NAMES = ["Item", "Description", "Item Description", "Particulars", "Sr No"]


def _find_col(df: pd.DataFrame, names: list) -> str | None:
    for n in names:
        for c in df.columns:
            if c and str(c).strip().lower() == n.lower():
                return c
    return None


def load_and_compute_progress():
    """Load bills sheet, take Bill qty from latest Bill No per item, compute progress = Bill qty / Agt Qty."""
    if not EXCEL_PATH.exists():
        return None, "File not found: work completed.xlsx"

    try:
        xl = pd.ExcelFile(EXCEL_PATH)
    except Exception as e:
        return None, str(e)

    # Prefer sheet named 'bills' or 'Bills' (case-insensitive)
    bills_sheet = None
    for name in xl.sheet_names:
        if name.strip().lower() == "bills":
            bills_sheet = name
            break
    if not bills_sheet:
        bills_sheet = xl.sheet_names[0]

    df = pd.read_excel(xl, sheet_name=bills_sheet, header=0)
    xl.close()

    # Normalize column names (strip whitespace)
    df.columns = [str(c).strip() if c else "" for c in df.columns]

    bill_no_col = _find_col(df, BILL_NO_NAMES) or (df.columns[0] if "bill" in str(df.columns[0]).lower() else None)
    bill_qty_col = _find_col(df, BILL_QTY_NAMES)
    agt_qty_col = _find_col(df, AGT_QTY_NAMES)
    est_col = _find_col(df, ESTIMATE_NAMES)
    item_col = _find_col(df, ITEM_NAMES)

    if not bill_qty_col:
        return None, "Could not find 'Bill qty' column. Columns: " + ", ".join(df.columns.astype(str))
    if not agt_qty_col:
        return None, "Could not find 'Agt Qty' column. Columns: " + ", ".join(df.columns.astype(str))

    # Fallback grouping/key columns
    if not est_col:
        est_col = [c for c in df.columns if "est" in str(c).lower()][:1]
        est_col = est_col[0] if est_col else "Estimate"
        if est_col not in df.columns:
            df["Estimate"] = "All"
    if not item_col:
        item_col = df.columns[0]

    # Ensure numeric for qty
    df[bill_qty_col] = pd.to_numeric(df[bill_qty_col], errors="coerce").fillna(0)
    df[agt_qty_col] = pd.to_numeric(df[agt_qty_col], errors="coerce").replace(0, pd.NA)

    # For "latest" Bill No: try numeric sort, else string
    if bill_no_col and bill_no_col in df.columns:
        df["_bill_no_sort"] = pd.to_numeric(df[bill_no_col], errors="coerce")
        if df["_bill_no_sort"].isna().all():
            df["_bill_no_sort"] = df[bill_no_col].astype(str)
        # Keep row with max Bill No per (estimate, item)
        idx = df.groupby([est_col, item_col], dropna=False)["_bill_no_sort"].idxmax()
        latest = df.loc[idx].copy()
        latest = latest.drop(columns=["_bill_no_sort"], errors="ignore")
    else:
        latest = df.groupby([est_col, item_col], dropna=False).tail(1).copy()

    # Physical progress = Bill qty / Agt Qty (0% when Agt Qty is 0 or missing)
    agt = latest[agt_qty_col].astype(float).replace(0, pd.NA)
    latest["physical_progress_pct"] = (
        (latest[bill_qty_col].astype(float) / agt).fillna(0) * 100
    ).clip(0, None)

    latest["bill_qty"] = latest[bill_qty_col]
    latest["agt_qty"] = latest[agt_qty_col]
    latest["bill_no"] = latest[bill_no_col].astype(str) if bill_no_col and bill_no_col in latest.columns else ""

    # Build list grouped by estimate
    by_estimate = []
    for est, grp in latest.groupby(est_col, sort=True):
        items = []
        for _, row in grp.iterrows():
            items.append({
                "item": str(row.get(item_col, "")),
                "bill_no": str(row.get("bill_no", "")),
                "bill_qty": float(row.get("bill_qty", 0)),
                "agt_qty": float(row.get("agt_qty", 0)) if pd.notna(row.get("agt_qty")) else 0,
                "physical_progress_pct": round(float(row.get("physical_progress_pct", 0)), 2),
            })
        by_estimate.append({"estimate": str(est), "items": items})

    return by_estimate, None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/progress")
def api_progress():
    data, err = load_and_compute_progress()
    if err:
        return jsonify({"error": err}), 400
    return jsonify({"groups": data})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
