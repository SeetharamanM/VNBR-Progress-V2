"""
Progress Chart page: visualise physical progress by estimate and by item of work.
"""
from collections import defaultdict

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data_loader import load_all_agreement_items_with_progress, load_and_compute_progress, load_estimates_sheet_order

st.set_page_config(page_title="Progress Chart", layout="wide")
st.title("Progress Chart")
st.caption("Physical progress by estimate and by item of work")

# Data source: same as main page
view_mode = st.radio(
    "Data",
    options=["Items with progress (from bills)", "All agreement items (with group average)"],
    horizontal=True,
    label_visibility="collapsed",
)

if view_mode == "All agreement items (with group average)":
    data, err = load_all_agreement_items_with_progress()
else:
    data, err = load_and_compute_progress()
    if not err and data:
        # Add avg_progress_pct per group for consistency
        for group in data:
            items = group["items"]
            if items:
                pcts = [it["physical_progress_pct"] for it in items]
                group["avg_progress_pct"] = round(sum(pcts) / len(pcts), 2)
            else:
                group["avg_progress_pct"] = 0

if err:
    st.error(err)
    st.stop()

if not data:
    st.info("No data to chart. Load agreement/bills data from the main page.")
    st.stop()

# Flatten for by-item aggregation
all_rows = []
for group in data:
    for it in group["items"]:
        all_rows.append({
            **it,
            "estimate": group["estimate"],
            "avg_progress_pct": group.get("avg_progress_pct"),
        })

# For Overall progress fallback when agreement data not used
by_item_for_overall = defaultdict(list)
for row in all_rows:
    label = (row.get("item_of_work") or "").strip() or "(no description)"
    by_item_for_overall[label].append(row["physical_progress_pct"])
est_avgs_for_overall = [g.get("avg_progress_pct") or 0 for g in data]

# --- Overall progress (at top) ---
st.subheader("Overall progress")
data_agreement, err_agreement = load_all_agreement_items_with_progress()
if not err_agreement and data_agreement:
    est_group_avgs = [g.get("avg_progress_pct") or 0 for g in data_agreement]
    avg_of_estimate_groups = round(sum(est_group_avgs) / len(est_group_avgs), 2) if est_group_avgs else 0
    by_item_agreement = defaultdict(list)
    by_work_agreement = defaultdict(list)
    for group in data_agreement:
        for it in group["items"]:
            label = (it.get("item_of_work") or "").strip() or "(no description)"
            by_item_agreement[label].append(it["physical_progress_pct"])
            wg = (it.get("work_group") or "").strip()
            by_work_agreement[wg].append(it["physical_progress_pct"])
    item_group_avgs = [sum(pcts) / len(pcts) for pcts in by_item_agreement.values() if pcts]
    avg_of_item_groups = round(sum(item_group_avgs) / len(item_group_avgs), 2) if item_group_avgs else 0
    work_group_avgs = [sum(pcts) / len(pcts) for pcts in by_work_agreement.values() if pcts]
    avg_of_work_groups = round(sum(work_group_avgs) / len(work_group_avgs), 2) if work_group_avgs else 0
else:
    avg_of_estimate_groups = round(sum(est_avgs_for_overall) / len(est_avgs_for_overall), 2) if est_avgs_for_overall else 0
    item_group_avgs_list = [sum(pcts) / len(pcts) for pcts in by_item_for_overall.values() if pcts]
    avg_of_item_groups = round(sum(item_group_avgs_list) / len(item_group_avgs_list), 2) if item_group_avgs_list else 0
    by_work_fallback = defaultdict(list)
    for group in data:
        for it in group["items"]:
            wg = (it.get("work_group") or "").strip()
            by_work_fallback[wg].append(it["physical_progress_pct"])
    work_avgs_fallback = [sum(pcts) / len(pcts) for pcts in by_work_fallback.values() if pcts]
    avg_of_work_groups = round(sum(work_avgs_fallback) / len(work_avgs_fallback), 2) if work_avgs_fallback else 0

st.caption("Based on all items of work in agreement sheet and progress from bills sheet (0% where no bill).")
st.markdown("""
<style>
div[data-testid="stMetric"] {
    padding: 1.25rem 1.5rem;
    border-radius: 10px;
    border: 1px solid rgba(0,0,0,0.08);
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
div[data-testid="stMetric"]:nth-of-type(1) { background: linear-gradient(135deg, #cfe2ff 0%, #9ec5fe 100%); }
div[data-testid="stMetric"]:nth-of-type(2) { background: linear-gradient(135deg, #d3e9d6 0%, #a3cfb4 100%); }
div[data-testid="stMetric"]:nth-of-type(3) { background: linear-gradient(135deg, #e2d9f3 0%, #c9b8f0 100%); }
div[data-testid="stMetric"] label { font-size: 0.85rem !important; color: #1a1d21 !important; font-weight: 500 !important; }
div[data-testid="stMetric"] div { font-size: 1.6rem !important; font-weight: 600 !important; color: #0d0d0d !important; }
</style>
""", unsafe_allow_html=True)
col1, col2, col3 = st.columns(3)
with col1:
    st.metric("Average of estimate groups (physical progress)", f"{avg_of_estimate_groups:.1f}%")
with col2:
    st.metric("Average of item of work groups (physical progress)", f"{avg_of_item_groups:.1f}%")
with col3:
    st.metric("Average of work groups (physical progress)", f"{avg_of_work_groups:.1f}%")
fig_gauge_est = go.Figure(
    go.Indicator(
        mode="gauge+number",
        value=avg_of_estimate_groups,
        number=dict(suffix="%"),
        gauge=dict(
            axis=dict(range=[0, 100]),
            bar=dict(color="darkblue"),
            steps=[dict(range=[0, 33], color="lightgray"), dict(range=[33, 66], color="gray"), dict(range=[66, 100], color="lightsteelblue")],
            threshold=dict(line=dict(color="red", width=4), value=100),
        ),
        title=dict(text="Average of estimate groups"),
    )
)
fig_gauge_est.update_layout(height=260, margin=dict(l=20, r=20))
fig_gauge_item = go.Figure(
    go.Indicator(
        mode="gauge+number",
        value=avg_of_item_groups,
        number=dict(suffix="%"),
        gauge=dict(
            axis=dict(range=[0, 100]),
            bar=dict(color="darkgreen"),
            steps=[dict(range=[0, 33], color="lightgray"), dict(range=[33, 66], color="gray"), dict(range=[66, 100], color="lightgreen")],
            threshold=dict(line=dict(color="red", width=4), value=100),
        ),
        title=dict(text="Average of item of work groups"),
    )
)
fig_gauge_item.update_layout(height=260, margin=dict(l=20, r=20))
fig_gauge_work = go.Figure(
    go.Indicator(
        mode="gauge+number",
        value=avg_of_work_groups,
        number=dict(suffix="%"),
        gauge=dict(
            axis=dict(range=[0, 100]),
            bar=dict(color="purple"),
            steps=[dict(range=[0, 33], color="lightgray"), dict(range=[33, 66], color="gray"), dict(range=[66, 100], color="lavender")],
            threshold=dict(line=dict(color="red", width=4), value=100),
        ),
        title=dict(text="Average of work groups"),
    )
)
fig_gauge_work.update_layout(height=260, margin=dict(l=20, r=20))
g1, g2, g3 = st.columns(3)
with g1:
    st.plotly_chart(fig_gauge_est, use_container_width=True)
with g2:
    st.plotly_chart(fig_gauge_item, use_container_width=True)
with g3:
    st.plotly_chart(fig_gauge_work, use_container_width=True)

st.divider()

# --- Chart 1: Average progress by estimate (bar) ---
st.subheader("Average progress by estimate")
# Order x-axis by estimates sheet sort order
estimate_to_avg = {g["estimate"]: g.get("avg_progress_pct") or 0 for g in data}
sheet_order, _ = load_estimates_sheet_order()
est_labels = []
est_avgs = []
for est in sheet_order:
    if est in estimate_to_avg:
        est_labels.append(est or "(blank)")
        est_avgs.append(estimate_to_avg[est])
        del estimate_to_avg[est]
for est, avg in estimate_to_avg.items():
    est_labels.append(est or "(blank)")
    est_avgs.append(avg)
fig_est = go.Figure(
    data=[go.Bar(x=est_labels, y=est_avgs, text=[f"{v:.1f}%" for v in est_avgs], textposition="outside")],
    layout=go.Layout(
        xaxis_title="Estimate",
        yaxis_title="Physical progress %",
        yaxis=dict(range=[0, min(105, max(est_avgs) + 10) if est_avgs else 100]),
        margin=dict(b=120),
        showlegend=False,
    ),
)
fig_est.update_traces(marker_color="steelblue", textfont_size=11)
st.plotly_chart(fig_est, use_container_width=True)

# --- Chart 2: Progress by item of work (grouped by estimate) ---
st.subheader("Progress by item of work")
# Group rows by estimate, then within each estimate by item of work
by_estimate_then_item = defaultdict(lambda: defaultdict(list))
for row in all_rows:
    est = row.get("estimate") or ""
    label = (row.get("item_of_work") or "").strip() or "(no description)"
    by_estimate_then_item[est][label].append(row["physical_progress_pct"])

# Order estimates by sheet order, then rest
sheet_order, _ = load_estimates_sheet_order()
estimate_order = [e for e in sheet_order if e in by_estimate_then_item]
for e in by_estimate_then_item:
    if e not in estimate_order:
        estimate_order.append(e)

max_items = st.slider("Max items to show per estimate", min_value=5, max_value=50, value=15)

if not estimate_order:
    st.info("No items to display.")

for idx, est in enumerate(estimate_order):
    by_item = by_estimate_then_item[est]
    item_avg = [(label, sum(pcts) / len(pcts)) for label, pcts in by_item.items() if pcts]
    item_avg.sort(key=lambda x: -x[1])
    item_avg = item_avg[:max_items]
    if not item_avg:
        continue
    labels, avgs = zip(*item_avg)
    st.caption(f"**Estimate: {est or '(blank)'}**")
    fig_item = go.Figure(
        data=[go.Bar(x=list(avgs), y=list(labels), orientation="h", text=[f"{v:.1f}%" for v in avgs], textposition="outside")],
        layout=go.Layout(
            xaxis_title="Physical progress %",
            yaxis_title="Item of work",
            xaxis=dict(range=[0, 105]),
            margin=dict(l=200),
            height=min(500, 200 + len(labels) * 22),
            showlegend=False,
        ),
    )
    fig_item.update_traces(marker_color="seagreen", textfont_size=10)
    st.plotly_chart(fig_item, use_container_width=True, key=f"progress_by_item_{idx}")
    st.divider()
