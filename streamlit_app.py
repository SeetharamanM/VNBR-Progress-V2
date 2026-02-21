"""
Streamlit app: Physical progress for all items of work and all estimates.
Group by Estimate or by Item of work.
"""
from collections import defaultdict

import streamlit as st

from data_loader import load_and_compute_progress, load_all_agreement_items_with_progress

st.set_page_config(page_title="Physical Progress", layout="wide")
st.title("Physical Progress")
st.caption("Latest Bill No per full Id (bills) · Item of work from agreement sheet")

# Mode: items with bills only vs all agreement items (with group average)
view_mode = st.radio(
    "View",
    options=["Items with progress (from bills)", "All agreement items (with bill qty & group average)"],
    horizontal=True,
    label_visibility="collapsed",
)

if view_mode == "All agreement items (with bill qty & group average)":
    data, err = load_all_agreement_items_with_progress()
    if err:
        st.error(err)
        st.stop()
    if not data:
        st.info("No agreement sheet or no items in agreement sheet.")
        st.stop()
    # Flatten for filters; each item has estimate, id_int, id_full, item_of_work, bill_no, bill_qty, agt_qty, physical_progress_pct
    all_rows = []
    for group in data:
        for it in group["items"]:
            all_rows.append({**it, "estimate": group["estimate"], "avg_progress_pct": group["avg_progress_pct"]})
else:
    data, err = load_and_compute_progress()
    if err:
        st.error(err)
        st.stop()
    if not data:
        st.info("No data in bills sheet.")
        st.stop()
    all_rows = []
    for group in data:
        for it in group["items"]:
            all_rows.append({**it, "estimate": group["estimate"]})

# Filter by estimate, item of work, and work group (from agreement sheet)
estimates_options = sorted({g["estimate"] for g in data}, key=str)
items_options = sorted({(r.get("item_of_work") or "").strip() or "(blank)" for r in all_rows}, key=str)
work_groups_options = sorted({(r.get("work_group") or "").strip() or "(blank)" for r in all_rows}, key=str)

def _item_display_to_value(s):
    return "" if s == "(blank)" else s

with st.sidebar:
    st.subheader("Filters")
    filter_estimates = st.multiselect(
        "Filter by estimate",
        options=estimates_options,
        default=[],
        help="Leave empty to show all estimates",
    )
    filter_items = st.multiselect(
        "Filter by item of work",
        options=items_options,
        default=[],
        help="Leave empty to show all items of work",
    )
    filter_work_groups = st.multiselect(
        "Filter by work",
        options=work_groups_options,
        default=[],
        help="Leave empty to show all (work from agreement sheet)",
    )

def _apply_filters(rows, estimate_set, item_set, work_group_set):
    """estimate_set / item_set / work_group_set None or empty = no filter."""
    out = []
    for r in rows:
        est_ok = not estimate_set or (r.get("estimate") or "") in estimate_set
        item_val = (r.get("item_of_work") or "").strip()
        item_ok = not item_set or item_val in item_set
        wg_val = (r.get("work_group") or "").strip()
        wg_ok = not work_group_set or wg_val in work_group_set
        if est_ok and item_ok and wg_ok:
            out.append(r)
    return out

# Apply filters: use sets (empty = show all)
estimate_set = set(filter_estimates) if filter_estimates else None
item_set = set(_item_display_to_value(x) for x in filter_items) if filter_items else None
work_group_set = set(_item_display_to_value(x) for x in filter_work_groups) if filter_work_groups else None
filtered_rows = _apply_filters(all_rows, estimate_set, item_set, work_group_set)
# Rebuild data grouped by estimate (for group_by == "Estimate" view)
_by_est = defaultdict(list)
for r in filtered_rows:
    item_dict = {k: v for k, v in r.items() if k not in ("estimate", "avg_progress_pct")}
    _by_est[r["estimate"]].append((item_dict, r.get("avg_progress_pct")))
# Keep avg_progress_pct and estimate_name per group when present
estimate_to_name = {g["estimate"]: g.get("estimate_name", "") for g in data}
filtered_data = []
for est, pairs in sorted(_by_est.items(), key=lambda x: str(x[0])):
    items = [p[0] for p in pairs]
    avg_pct = pairs[0][1] if pairs and pairs[0][1] is not None else None
    group = {"estimate": est, "items": items, "estimate_name": estimate_to_name.get(est, "")}
    if avg_pct is not None:
        group["avg_progress_pct"] = avg_pct
    filtered_data.append(group)

total_estimates = len(filtered_data)
total_items = len(filtered_rows)

# Overall average by aggregating groupwise averages (mean of each group's average)
def _group_avgs_by_estimate():
    avgs = []
    for group in filtered_data:
        a = group.get("avg_progress_pct")
        if a is not None:
            avgs.append(a)
        elif group["items"]:
            pcts = [it["physical_progress_pct"] for it in group["items"]]
            avgs.append(sum(pcts) / len(pcts))
    return avgs

def _group_avgs_by_item():
    by_item = defaultdict(list)
    for row in filtered_rows:
        key = (row.get("id_int"), (row.get("item_of_work") or "").strip())
        by_item[key].append(row["physical_progress_pct"])
    return [sum(pcts) / len(pcts) for pcts in by_item.values() if pcts]

def _group_avgs_by_work():
    by_work = defaultdict(list)
    for row in filtered_rows:
        wg = (row.get("work_group") or "").strip()
        by_work[wg].append(row["physical_progress_pct"])
    return [sum(pcts) / len(pcts) for pcts in by_work.values() if pcts]

all_item_pcts = [r["physical_progress_pct"] for r in filtered_rows]
group_avgs_estimate = _group_avgs_by_estimate()
group_avgs_item = _group_avgs_by_item()
group_avgs_work = _group_avgs_by_work()
overall_from_estimate_groups = round(sum(group_avgs_estimate) / len(group_avgs_estimate), 2) if group_avgs_estimate else 0
overall_from_item_groups = round(sum(group_avgs_item) / len(group_avgs_item), 2) if group_avgs_item else 0
overall_from_work_groups = round(sum(group_avgs_work) / len(group_avgs_work), 2) if group_avgs_work else 0
min_progress = min(all_item_pcts) if all_item_pcts else 0
max_progress = max(all_item_pcts) if all_item_pcts else 0
mean_progress = round(sum(all_item_pcts) / len(all_item_pcts), 2) if all_item_pcts else 0

# Summary: key metrics in tiles
st.subheader("Summary of Physical Progress")
overall_avg_est = overall_from_estimate_groups
overall_avg_item = overall_from_item_groups
overall_avg_work = overall_from_work_groups
items_metric_label = "Items of work (all from agreement)" if view_mode == "All agreement items (with bill qty & group average)" else "Items of work (with progress)"

st.markdown("""
<style>
div[data-testid="stMetric"] {
    padding: 1rem 1.25rem;
    border-radius: 10px;
    border: 1px solid rgba(0,0,0,0.08);
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
div[data-testid="stMetric"]:nth-of-type(1) { background: linear-gradient(135deg, #cfe2ff 0%, #9ec5fe 100%); }
div[data-testid="stMetric"]:nth-of-type(2) { background: linear-gradient(135deg, #d3e9d6 0%, #a3cfb4 100%); }
div[data-testid="stMetric"]:nth-of-type(3) { background: linear-gradient(135deg, #cff4fc 0%, #99e9f2 100%); }
div[data-testid="stMetric"]:nth-of-type(4) { background: linear-gradient(135deg, #e2d9f3 0%, #c9b8f0 100%); }
div[data-testid="stMetric"]:nth-of-type(5) { background: linear-gradient(135deg, #fff3cd 0%, #ffe69c 100%); }
div[data-testid="stMetric"]:nth-of-type(6) { background: linear-gradient(135deg, #f8d7da 0%, #f5c2c7 100%); }
div[data-testid="stMetric"]:nth-of-type(7) { background: linear-gradient(135deg, #e7f1ff 0%, #cce5ff 100%); }
div[data-testid="stMetric"]:nth-of-type(8) { background: linear-gradient(135deg, #d1ecf1 0%, #bee5eb 100%); }
div[data-testid="stMetric"] label { font-size: 0.8rem !important; color: #1a1d21 !important; font-weight: 500 !important; }
div[data-testid="stMetric"] div { font-size: 1.5rem !important; font-weight: 600 !important; color: #0d0d0d !important; }
</style>
""", unsafe_allow_html=True)

# Three tiles per row
r1c1, r1c2, r1c3 = st.columns(3)
with r1c1:
    st.metric("Estimates", total_estimates)
with r1c2:
    st.metric(items_metric_label, total_items)
with r1c3:
    st.metric("by Estimate", f"{overall_avg_est:.1f}%")

r2c1, r2c2, r2c3 = st.columns(3)
with r2c1:
    st.metric("by Item", f"{overall_avg_item:.1f}%")
with r2c2:
    st.metric("by Work", f"{overall_avg_work:.1f}%")
with r2c3:
    st.metric("Mean progress", f"{mean_progress:.1f}%")

r3c1, r3c2, r3c3 = st.columns(3)
with r3c1:
    st.metric("Progress range (minimum – maximum percentage)", f"{min_progress:.1f}% – {max_progress:.1f}%")
with r3c2:
    st.caption("Overall average = average of each group’s average. Mean = average over all items.")
st.divider()

# Group by selector
group_by = st.radio(
    "Group by",
    options=["Estimate", "Item of work", "Work"],
    horizontal=True,
    label_visibility="collapsed",
)


if not filtered_rows:
    st.info("No rows match the current filters. Adjust filters in the sidebar.")
    st.stop()

if group_by == "Estimate":
    for group in filtered_data:
        name = (group.get("estimate_name") or "").strip()
        st.subheader(name if name else group["estimate"])
        items = group["items"]
        if not items:
            st.caption("No items")
            continue
        rows = []
        for it in items:
            id_full = (it.get("id_full") or "").strip() or "–"
            item_text = it["item_of_work"] or "–"
            rows.append({
                "Id (full, from bills)": id_full,
                "Item of work (from agreement)": item_text,
                "Bill No": it["bill_no"],
                "Bill qty": it["bill_qty"],
                "Agt Qty": it["agt_qty"],
                "Physical progress %": it["physical_progress_pct"],
            })
        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Item of work (from agreement)": st.column_config.TextColumn("Item of work (from agreement)", width="large"),
                "Physical progress %": st.column_config.ProgressColumn(
                    "Physical progress %",
                    format="%.1f%%",
                    min_value=0,
                    max_value=100,
                ),
            },
        )
        avg_pct = group.get("avg_progress_pct")
        if avg_pct is None:
            pcts = [it["physical_progress_pct"] for it in items]
            avg_pct = round(sum(pcts) / len(pcts), 2) if pcts else 0
        st.caption(f"**Average physical progress (this group): {avg_pct:.1f}%**")
        st.divider()

elif group_by == "Work":
    # Group by work (from agreement sheet)
    by_work = defaultdict(list)
    for row in filtered_rows:
        wg = (row.get("work_group") or "").strip()
        by_work[wg].append(row)
    for work_name in sorted(by_work.keys(), key=str):
        rows_list = by_work[work_name]
        st.subheader(work_name or "(blank)")
        rows = []
        for r in rows_list:
            rows.append({
                "Estimate": r["estimate"],
                "Id (full, from bills)": (r.get("id_full") or "").strip() or "–",
                "Item of work (from agreement)": (r.get("item_of_work") or "").strip() or "–",
                "Bill No": r["bill_no"],
                "Bill qty": r["bill_qty"],
                "Agt Qty": r["agt_qty"],
                "Physical progress %": r["physical_progress_pct"],
            })
        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Item of work (from agreement)": st.column_config.TextColumn("Item of work (from agreement)", width="large"),
                "Physical progress %": st.column_config.ProgressColumn(
                    "Physical progress %",
                    format="%.1f%%",
                    min_value=0,
                    max_value=100,
                ),
            },
        )
        pcts = [r["physical_progress_pct"] for r in rows_list]
        avg_pct = round(sum(pcts) / len(pcts), 2) if pcts else 0
        st.caption(f"**Average physical progress (this group): {avg_pct:.1f}%**")
        st.divider()

else:
    # Group by Item of work: key = (id_int, item_of_work) so all estimates linked to same integer part of id are together
    # Estimate shown is from agreement-sheet (already in row["estimate"])
    by_item = defaultdict(list)
    for row in filtered_rows:
        id_int = row.get("id_int")
        item_of_work = (row.get("item_of_work") or "").strip()
        key = (id_int, item_of_work)
        by_item[key].append(row)

    # Sort by integer part of id then item of work
    def _sort_key(k):
        id_int, item = k
        i = id_int if id_int is not None else -1
        return (i, item)

    for key in sorted(by_item.keys(), key=_sort_key):
        id_int, item_of_work = key
        rows_list = by_item[key]
        item_header = item_of_work or "(no description)"
        st.subheader(item_header)
        st.caption(f"Item of work (id integer part: {id_int if id_int is not None else '–'})")
        rows = []
        for r in rows_list:
            rows.append({
                "Estimate (from agreement)": r["estimate"],
                "Id (full, from bills)": (r.get("id_full") or "").strip() or "–",
                "Bill No": r["bill_no"],
                "Bill qty": r["bill_qty"],
                "Agt Qty": r["agt_qty"],
                "Physical progress %": r["physical_progress_pct"],
            })
        st.dataframe(
            rows,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Estimate (from agreement)": st.column_config.TextColumn("Estimate (from agreement)", width="medium"),
                "Physical progress %": st.column_config.ProgressColumn(
                    "Physical progress %",
                    format="%.1f%%",
                    min_value=0,
                    max_value=100,
                ),
            },
        )
        pcts = [r["physical_progress_pct"] for r in rows_list]
        avg_pct = round(sum(pcts) / len(pcts), 2) if pcts else 0
        st.caption(f"**Average physical progress (this group): {avg_pct:.1f}%**")
        st.divider()
