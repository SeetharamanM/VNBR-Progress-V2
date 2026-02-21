"""
Load work completed.xlsx (bills sheet + agreement sheet).
Latest Bill qty per item; physical progress. Item of work from agreement-sheet.
"""
import os
from collections import defaultdict
from pathlib import Path

import pandas as pd

# Allow override for deployment (e.g. Render, Streamlit Cloud); default: same folder as this file
_EXCEL_DEFAULT = Path(__file__).resolve().parent / "work completed.xlsx"
EXCEL_PATH = Path(os.environ.get("EXCEL_PATH", str(_EXCEL_DEFAULT)))

BILL_NO_NAMES = ["Bill No", "Bill No.", "BillNo", "bill no"]
BILL_QTY_NAMES = ["Bill qty", "Bill Qty", "Bill Qty.", "bill qty"]
AGT_QTY_NAMES = ["Agt Qty", "Agt qty", "Agt Qty.", "agt qty"]
ESTIMATE_NAMES = ["Estimate", "Estimate No", "Estimate No.", "Est"]
ITEM_NAMES = ["Item", "Description", "Item Description", "Particulars", "Item of work"]
ID_NAMES = ["Id", "ID", "id", "Sr No", "Sl No", "S.No"]
# Agreement sheet: column that holds item of work text for output
AGREEMENT_ITEM_NAMES = ["Item of work", "Item work", "Item of Work", "Description", "Particulars"]
# Agreement sheet: column that holds work group for filtering
WORK_GROUP_NAMES = ["Work", "Work group", "Work Group", "Group", "Package", "Work package"]
# Estimates sheet: column that holds full name for each estimate
ESTIMATE_NAME_NAMES = ["Full Name", "Name", "Estimate Name", "Description", "Title"]


def _find_col(df: pd.DataFrame, names: list) -> str | None:
    for n in names:
        for c in df.columns:
            if c and str(c).strip().lower() == n.lower():
                return c
    return None


def _normalize_full_id(val) -> str | None:
    """Normalize full id for mapping: consistent string key (5.0 and 5 match)."""
    if pd.isna(val):
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        f = float(s)
        return str(int(f)) if f == int(f) else s
    except (ValueError, TypeError):
        return s


def _int_part(val) -> int | None:
    """Integer part of id: 5.2 -> 5, '5' -> 5, NaN -> None."""
    if pd.isna(val):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        s = str(val).strip()
        for i, c in enumerate(s):
            if not c.isdigit() and c not in "-":
                s = s[:i]
                break
        try:
            return int(s) if s else None
        except ValueError:
            return None


def _normalize_estimate(val) -> str:
    """Normalize estimate for map key."""
    if pd.isna(val):
        return ""
    return str(val).strip()


def _get_agreement_sheet_name(xl: pd.ExcelFile) -> str | None:
    for name in xl.sheet_names:
        if "agreement" in name.strip().lower():
            return name
    return None


def _get_estimates_sheet_name(xl: pd.ExcelFile) -> str | None:
    """Sheet that lists estimates and their full names (e.g. 'Estimates', 'estimate list')."""
    for name in xl.sheet_names:
        n = name.strip().lower()
        if n == "estimates" or (n.startswith("estimate") and "agreement" not in n):
            return name
    return None


def _load_estimate_names(xl: pd.ExcelFile) -> dict[str, str]:
    """Load estimates sheet; return mapping normalized_estimate -> full_name."""
    out = {}
    sheet = _get_estimates_sheet_name(xl)
    if not sheet:
        return out
    df = pd.read_excel(xl, sheet_name=sheet, header=0)
    df.columns = [str(c).strip() if c else "" for c in df.columns]
    est_col = _find_col(df, ESTIMATE_NAMES)
    name_col = _find_col(df, ESTIMATE_NAME_NAMES)
    if not est_col:
        return out
    for _, row in df.iterrows():
        key = _normalize_estimate(row.get(est_col))
        if key not in out or (name_col and pd.notna(row.get(name_col))):
            full_name = ""
            if name_col:
                val = row.get(name_col)
                full_name = str(val).strip() if pd.notna(val) else ""
            out[key] = full_name
    return out


def load_estimates_sheet_order():
    """Return list of estimate ids in the order they appear in the estimates sheet (first occurrence).
    Returns (order_list, error). order_list is empty if no estimates sheet or on error."""
    if not EXCEL_PATH.exists():
        return [], "File not found: work completed.xlsx"
    try:
        xl = pd.ExcelFile(EXCEL_PATH)
    except Exception as e:
        return [], str(e)
    sheet = _get_estimates_sheet_name(xl)
    if not sheet:
        xl.close()
        return [], None
    df = pd.read_excel(xl, sheet_name=sheet, header=0)
    xl.close()
    df.columns = [str(c).strip() if c else "" for c in df.columns]
    est_col = _find_col(df, ESTIMATE_NAMES)
    if not est_col:
        return [], None
    seen = set()
    order_list = []
    for _, row in df.iterrows():
        key = _normalize_estimate(row.get(est_col))
        if key and key not in seen:
            seen.add(key)
            order_list.append(key)
    return order_list, None


def _load_agreement_by_full_id(xl: pd.ExcelFile) -> dict[str, tuple[str, str, str]]:
    """Load agreement sheet; return mapping full_id -> (estimate, item_of_work, work_group).
    Match by id: bills id matches agreement id -> get estimate, item of work, and Work from that agreement row.
    Work column is in the agreement sheet; if row has no Work, use work for that estimate from another row.
    """
    out = {}
    agreement_sheet = _get_agreement_sheet_name(xl)
    if not agreement_sheet:
        return out
    df = pd.read_excel(xl, sheet_name=agreement_sheet, header=0)
    df.columns = [str(c).strip() if c else "" for c in df.columns]
    id_col = _find_col(df, ID_NAMES)
    item_col = _find_col(df, AGREEMENT_ITEM_NAMES)
    est_col = _find_col(df, ESTIMATE_NAMES)
    work_col = _find_col(df, WORK_GROUP_NAMES)
    if not id_col or not item_col:
        return out
    # Fallback: estimate -> work from agreement (when a row's Work is empty)
    estimate_to_work = {}
    if est_col and work_col:
        for _, row in df.iterrows():
            est = _normalize_estimate(row.get(est_col))
            wg = str(row.get(work_col, "")).strip() if pd.notna(row.get(work_col)) else ""
            if wg and est not in estimate_to_work:
                estimate_to_work[est] = wg
    for _, row in df.iterrows():
        full_id = _normalize_full_id(row.get(id_col))
        if full_id is not None and full_id not in out:
            est = _normalize_estimate(row.get(est_col)) if est_col else ""
            val = row.get(item_col)
            item = str(val).strip() if pd.notna(val) else ""
            wg = str(row.get(work_col, "")).strip() if work_col and pd.notna(row.get(work_col)) else ""
            if not wg and est:
                wg = estimate_to_work.get(est, "")
            out[full_id] = (est, item, wg)
    return out


def _load_all_agreement_items(xl: pd.ExcelFile) -> list[dict]:
    """Load agreement sheet; return list of all items: estimate, full_id, id_int, item_of_work, work_group.
    Work column is in the agreement sheet; use row's Work value, or work for that estimate if row's is empty.
    """
    agreement_sheet = _get_agreement_sheet_name(xl)
    if not agreement_sheet:
        return []
    df = pd.read_excel(xl, sheet_name=agreement_sheet, header=0)
    df.columns = [str(c).strip() if c else "" for c in df.columns]
    id_col = _find_col(df, ID_NAMES)
    item_col = _find_col(df, AGREEMENT_ITEM_NAMES)
    est_col = _find_col(df, ESTIMATE_NAMES)
    work_col = _find_col(df, WORK_GROUP_NAMES)
    if not id_col or not item_col:
        return []
    estimate_to_work = {}
    if est_col and work_col:
        for _, row in df.iterrows():
            est = _normalize_estimate(row.get(est_col))
            wg = str(row.get(work_col, "")).strip() if pd.notna(row.get(work_col)) else ""
            if wg and est not in estimate_to_work:
                estimate_to_work[est] = wg
    seen = set()
    out = []
    for _, row in df.iterrows():
        full_id = _normalize_full_id(row.get(id_col))
        if full_id is None or full_id in seen:
            continue
        seen.add(full_id)
        est = _normalize_estimate(row.get(est_col)) if est_col else ""
        val = row.get(item_col)
        item = str(val).strip() if pd.notna(val) else ""
        id_int = _int_part(row.get(id_col))
        wg = str(row.get(work_col, "")).strip() if work_col and pd.notna(row.get(work_col)) else ""
        if not wg and est:
            wg = estimate_to_work.get(est, "")
        out.append({
            "estimate": est,
            "full_id": full_id,
            "id_int": id_int,
            "item_of_work": item,
            "work_group": wg,
        })
    return out


def load_and_compute_progress():
    """
    Load bills sheet; take Bill qty from latest Bill No per (estimate, item/id).
    Physical progress = Bill qty / Agt Qty.
    Returns (by_estimate, error): by_estimate is list of {estimate, items} with id_int and item_of_work.
    """
    if not EXCEL_PATH.exists():
        return None, "File not found: work completed.xlsx"

    try:
        xl = pd.ExcelFile(EXCEL_PATH)
    except Exception as e:
        return None, str(e)

    bills_sheet = None
    for name in xl.sheet_names:
        if name.strip().lower() == "bills":
            bills_sheet = name
            break
    if not bills_sheet:
        bills_sheet = xl.sheet_names[0]

    df = pd.read_excel(xl, sheet_name=bills_sheet, header=0)
    agreement_by_full_id = _load_agreement_by_full_id(xl)
    estimate_names = _load_estimate_names(xl)
    xl.close()

    df.columns = [str(c).strip() if c else "" for c in df.columns]

    bill_no_col = _find_col(df, BILL_NO_NAMES) or (
        df.columns[0] if "bill" in str(df.columns[0]).lower() else None
    )
    bill_qty_col = _find_col(df, BILL_QTY_NAMES)
    agt_qty_col = _find_col(df, AGT_QTY_NAMES)
    est_col = _find_col(df, ESTIMATE_NAMES)
    item_col = _find_col(df, ITEM_NAMES)
    id_col = _find_col(df, ID_NAMES)

    if not bill_qty_col:
        return None, "Could not find 'Bill qty' column. Columns: " + ", ".join(df.columns.astype(str))
    if not agt_qty_col:
        return None, "Could not find 'Agt Qty' column. Columns: " + ", ".join(df.columns.astype(str))

    if not est_col:
        cand = [c for c in df.columns if "est" in str(c).lower()]
        est_col = cand[0] if cand else "Estimate"
        if est_col not in df.columns:
            df["Estimate"] = "All"
    if not item_col:
        item_col = df.columns[0]

    # Full id from bills-sheet for grouping (latest bill per estimate + full id) and linking to agreement
    if id_col:
        df["_id_int"] = df[id_col].apply(_int_part)
        df["_id_full"] = df[id_col].apply(_normalize_full_id)
        # Use full id so 5.1 and 5.2 are separate; fallback to id_int or item
        if df["_id_full"].notna().any():
            group_key = ["_id_full"]
        elif df["_id_int"].notna().any():
            group_key = ["_id_int"]
        else:
            group_key = [item_col]
    else:
        df["_id_full"] = None
        group_key = [item_col]

    df[bill_qty_col] = pd.to_numeric(df[bill_qty_col], errors="coerce").fillna(0)
    df[agt_qty_col] = pd.to_numeric(df[agt_qty_col], errors="coerce").replace(0, pd.NA)

    if bill_no_col and bill_no_col in df.columns:
        df["_bill_no_sort"] = pd.to_numeric(df[bill_no_col], errors="coerce")
        if df["_bill_no_sort"].isna().all():
            df["_bill_no_sort"] = df[bill_no_col].astype(str)
        idx = df.groupby([est_col] + group_key, dropna=False)["_bill_no_sort"].idxmax()
        latest = df.loc[idx].copy()
        latest = latest.drop(columns=["_bill_no_sort"], errors="ignore")
    else:
        latest = df.groupby([est_col] + group_key, dropna=False).tail(1).copy()

    agt = latest[agt_qty_col].astype(float).replace(0, pd.NA)
    latest["physical_progress_pct"] = (
        (latest[bill_qty_col].astype(float) / agt).fillna(0) * 100
    ).clip(0, None)

    latest["bill_qty"] = latest[bill_qty_col]
    latest["agt_qty"] = latest[agt_qty_col]
    latest["bill_no"] = (
        latest[bill_no_col].astype(str) if bill_no_col and bill_no_col in latest.columns else ""
    )
    # Look up estimate, item of work, work_group from agreement-sheet by full id
    def _agreement_lookup(row):
        full_id = row.get("_id_full") or (_normalize_full_id(row.get(id_col)) if id_col else None)
        if full_id is not None and full_id in agreement_by_full_id:
            t = agreement_by_full_id[full_id]
            return (t[0], t[1], t[2] if len(t) > 2 else "")
        bills_est = _normalize_estimate(row.get(est_col))
        bills_item = str(row.get(item_col, ""))
        return (bills_est, bills_item, "")

    if id_col:
        latest["id_int"] = latest["_id_int"] if "_id_int" in latest.columns else None
        latest["id_full"] = latest[id_col].apply(lambda v: "" if pd.isna(v) else str(v).strip())
        lookup = latest.apply(_agreement_lookup, axis=1)
        latest["_est_from_agreement"] = [x[0] for x in lookup]
        latest["item_of_work"] = [x[1] for x in lookup]
        latest["work_group"] = [x[2] for x in lookup]
    else:
        latest["id_int"] = None
        latest["id_full"] = ""
        latest["_est_from_agreement"] = latest[est_col].apply(_normalize_estimate)
        latest["item_of_work"] = latest[item_col].astype(str)
        latest["work_group"] = ""

    # Group by estimate from agreement-sheet
    by_estimate = []
    for est, grp in latest.groupby("_est_from_agreement", sort=True):
        items = []
        for _, row in grp.iterrows():
            items.append({
                "id_int": row.get("id_int"),
                "id_full": str(row.get("id_full", "")),
                "item_of_work": str(row.get("item_of_work", "")),
                "work_group": str(row.get("work_group", "")),
                "bill_no": str(row.get("bill_no", "")),
                "bill_qty": float(row.get("bill_qty", 0)),
                "agt_qty": float(row.get("agt_qty", 0)) if pd.notna(row.get("agt_qty")) else 0,
                "physical_progress_pct": round(float(row.get("physical_progress_pct", 0)), 2),
            })
        by_estimate.append({
            "estimate": str(est),
            "estimate_name": estimate_names.get(str(est), ""),
            "items": items,
        })

    return by_estimate, None


def _build_bills_lookup_by_estimate_and_full_id(xl: pd.ExcelFile) -> dict[tuple[str, str], dict]:
    """
    Build lookup (estimate, full_id) -> {bill_qty, agt_qty, bill_no, physical_progress_pct}.
    Uses agreement sheet for estimate; bills sheet for quantities. Latest Bill No per (est, full_id).
    """
    agreement_by_full_id = _load_agreement_by_full_id(xl)
    bills_sheet = None
    for name in xl.sheet_names:
        if name.strip().lower() == "bills":
            bills_sheet = name
            break
    if not bills_sheet:
        bills_sheet = xl.sheet_names[0]
    df = pd.read_excel(xl, sheet_name=bills_sheet, header=0)
    df.columns = [str(c).strip() if c else "" for c in df.columns]
    bill_no_col = _find_col(df, BILL_NO_NAMES) or (
        df.columns[0] if "bill" in str(df.columns[0]).lower() else None
    )
    bill_qty_col = _find_col(df, BILL_QTY_NAMES)
    agt_qty_col = _find_col(df, AGT_QTY_NAMES)
    est_col = _find_col(df, ESTIMATE_NAMES)
    item_col = _find_col(df, ITEM_NAMES)
    id_col = _find_col(df, ID_NAMES)
    if not bill_qty_col or not agt_qty_col:
        return {}
    if id_col:
        df["_id_full"] = df[id_col].apply(_normalize_full_id)
        df["_id_int"] = df[id_col].apply(_int_part)
        group_key = ["_id_full"]
    else:
        df["_id_full"] = None
        group_key = [item_col]
    df[bill_qty_col] = pd.to_numeric(df[bill_qty_col], errors="coerce").fillna(0)
    df[agt_qty_col] = pd.to_numeric(df[agt_qty_col], errors="coerce").replace(0, pd.NA)

    def _agreement_est(row):
        full_id = row.get("_id_full") or (_normalize_full_id(row.get(id_col)) if id_col else None)
        if full_id is not None and full_id in agreement_by_full_id:
            return agreement_by_full_id[full_id][0]
        return _normalize_estimate(row.get(est_col))

    df["_est_from_agreement"] = df.apply(_agreement_est, axis=1)
    if bill_no_col and bill_no_col in df.columns:
        df["_bill_no_sort"] = pd.to_numeric(df[bill_no_col], errors="coerce")
        if df["_bill_no_sort"].isna().all():
            df["_bill_no_sort"] = df[bill_no_col].astype(str)
        idx = df.groupby(["_est_from_agreement"] + group_key, dropna=False)["_bill_no_sort"].idxmax()
        latest = df.loc[idx].copy()
    else:
        latest = df.groupby(["_est_from_agreement"] + group_key, dropna=False).tail(1).copy()
    agt = latest[agt_qty_col].astype(float).replace(0, pd.NA)
    latest["physical_progress_pct"] = (
        (latest[bill_qty_col].astype(float) / agt).fillna(0) * 100
    ).clip(0, None)
    lookup = {}
    for _, row in latest.iterrows():
        est = str(row.get("_est_from_agreement", ""))
        full_id = row.get("_id_full")
        if full_id is None:
            continue
        key = (est, full_id)
        lookup[key] = {
            "bill_qty": float(row.get(bill_qty_col, 0)),
            "agt_qty": float(row.get(agt_qty_col, 0)) if pd.notna(row.get(agt_qty_col)) else 0,
            "bill_no": str(row.get(bill_no_col, "")) if bill_no_col and bill_no_col in row else "",
            "physical_progress_pct": round(float(row.get("physical_progress_pct", 0)), 2),
        }
    return lookup


def load_all_agreement_items_with_progress():
    """
    Load all items of work from agreement sheet; for each, look up bill qty (and progress)
    from bills sheet. Return groups by estimate with avg progress % per group.
    Returns (by_estimate, error). Each group: estimate, avg_progress_pct, items (all agreement
    items for that estimate with bill_qty, agt_qty, physical_progress_pct from bills or 0).
    """
    if not EXCEL_PATH.exists():
        return None, "File not found: work completed.xlsx"
    try:
        xl = pd.ExcelFile(EXCEL_PATH)
    except Exception as e:
        return None, str(e)
    agreement_items = _load_all_agreement_items(xl)
    bills_lookup = _build_bills_lookup_by_estimate_and_full_id(xl)
    estimate_names = _load_estimate_names(xl)
    xl.close()
    if not agreement_items:
        return [], None
    # Merge bill data into each agreement item
    merged = []
    for a in agreement_items:
        key = (a["estimate"], a["full_id"])
        bill = bills_lookup.get(key)
        if bill:
            merged.append({
                "id_int": a["id_int"],
                "id_full": a["full_id"],
                "item_of_work": a["item_of_work"],
                "work_group": a.get("work_group", ""),
                "bill_no": bill["bill_no"],
                "bill_qty": bill["bill_qty"],
                "agt_qty": bill["agt_qty"],
                "physical_progress_pct": bill["physical_progress_pct"],
                "estimate": a["estimate"],
            })
        else:
            merged.append({
                "id_int": a["id_int"],
                "id_full": a["full_id"],
                "item_of_work": a["item_of_work"],
                "work_group": a.get("work_group", ""),
                "bill_no": "",
                "bill_qty": 0.0,
                "agt_qty": 0.0,
                "physical_progress_pct": 0.0,
                "estimate": a["estimate"],
            })
    # Group by estimate and compute average progress per group
    by_est = defaultdict(list)
    for row in merged:
        by_est[row["estimate"]].append(row)
    by_estimate = []
    for est in sorted(by_est.keys(), key=str):
        items = by_est[est]
        pcts = [x["physical_progress_pct"] for x in items]
        avg_pct = round(sum(pcts) / len(pcts), 2) if pcts else 0.0
        by_estimate.append({
            "estimate": str(est),
            "estimate_name": estimate_names.get(str(est), ""),
            "avg_progress_pct": avg_pct,
            "items": items,
        })
    return by_estimate, None
