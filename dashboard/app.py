"""Interactive 4-Page Bluestock Mutual Fund Analytics Dashboard (Streamlit + Plotly).

Supplementary interactive fallback because Power BI Desktop (.pbix) and Tableau
Desktop (.twbx) are unavailable on macOS Apple Silicon (see
reports/day4_discovery_and_platform.md).

Run from repository root:
    /opt/anaconda3/bin/streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import compute_page1_kpis, load_dashboard_data  # noqa: E402

st.set_page_config(
    page_title="Bluestock MF Analytics Dashboard",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Bluestock-inspired palette (no fabricated logo)
NAVY = "#102A43"
BLUE = "#1F4E78"
TEAL = "#2E8B57"
AMBER = "#D95F02"
PURPLE = "#7570B3"
SLATE = "#627D98"

st.markdown(
    f"""
    <style>
        .main-header {{
            background: linear-gradient(90deg, {NAVY} 0%, {BLUE} 100%);
            color: white;
            padding: 14px 20px;
            border-radius: 8px;
            margin-bottom: 14px;
        }}
        .main-header h2 {{ margin: 0; font-size: 1.45rem; color: white; }}
        .main-header p {{ margin: 4px 0 0 0; font-size: 0.85rem; color: #DCEEFB; }}
        .kpi-note {{ font-size: 0.78rem; color: #486581; margin-top: -8px; }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def get_data() -> dict:
    return load_dashboard_data(PROJECT_ROOT)


data = get_data()
kpis = compute_page1_kpis(data)

# Sidebar navigation
st.sidebar.markdown(f"### Bluestock MF Analytics")
st.sidebar.caption("Interactive Fallback (Streamlit + Plotly) • Capstone Educational Data")
page = st.sidebar.radio(
    "Navigate Pages",
    [
        "1. Industry Overview",
        "2. Fund Performance",
        "3. Investor Analytics",
        "4. SIP & Market Trends",
        "Drill-Through: NAV Detail",
    ],
)
st.sidebar.markdown("---")
st.sidebar.info(
    "Power BI Desktop (.pbix) is unavailable on macOS M4. "
    "See `reports/day4_discovery_and_platform.md` for Windows `.pbix` status."
)


def header(title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="main-header"><h2>{title}</h2><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


# =============================================================================
# PAGE 1: INDUSTRY OVERVIEW
# =============================================================================
if page == "1. Industry Overview":
    header(
        "Industry Overview — Indian Mutual Fund Snapshot",
        "Verified KPIs, Top-10 AMC periodic AUM trends (2022–2025), and market share",
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        "Top-10 AMC AUM (Dec 2025)",
        f"Rs. {kpis['top10_amc_aum_lakh_cr']:.2f} L cr",
        help="Sum of 10 AMCs in fact_aum (2025-12-31). Capstone PDF prose cites Rs. 81L cr for the full industry.",
    )
    c2.metric(
        "Monthly SIP Inflow (Dec 2025)",
        f"Rs. {kpis['sip_inflow_crore']:,.0f} cr",
        help="Verified all-time high in clean_monthly_sip_inflows.csv (2025-12).",
    )
    c3.metric(
        "Industry Folios (Dec 2025)",
        f"{kpis['folios_crore']:.2f} cr",
        help="Verified endpoint in clean_industry_folio_count.csv (2025-12).",
    )
    c4.metric(
        "Top-10 AMC Schemes (Dec 2025)",
        f"{kpis['top10_amc_schemes']:,}",
        help="Sum of num_schemes across 10 AMCs in fact_aum. Capstone PDF prose cites 1,908 industry-wide.",
    )
    st.caption(
        "Data scope note: `fact_aum` covers **10 AMCs** (`Rs. 62.74 L cr`, `1,522` schemes on `2025-12-31`) — "
        "not the full industry totals (`Rs. 81 L cr`, `1,908` schemes) cited in capstone PDF prose."
    )

    # Slicers (2 interactive filters)
    f1, f2 = st.columns(2)
    years = sorted(data["fact_aum"]["year"].unique())
    sel_years = f1.multiselect("Filter Years", years, default=years)
    amcs = sorted(data["fact_aum"]["fund_house"].unique())
    sel_amcs = f2.multiselect("Filter Fund Houses (AMCs)", amcs, default=amcs)

    aum_f = data["fact_aum"][
        data["fact_aum"]["year"].isin(sel_years) & data["fact_aum"]["fund_house"].isin(sel_amcs)
    ]

    if aum_f.empty:
        st.warning("Select at least one year and one AMC.")
    else:
        col_l, col_r = st.columns([1.2, 1])
        trend = aum_f.groupby("date", as_index=False)["aum_lakh_crore"].sum().sort_values("date")
        fig_t = px.line(
            trend,
            x="date",
            y="aum_lakh_crore",
            markers=True,
            title="Top-10 AMC AUM Trend (9 Periodic Snapshots, 2022–2025)",
            labels={"date": "Snapshot Date", "aum_lakh_crore": "AUM (Rs. Lakh Crore)"},
        )
        fig_t.update_traces(line_color=BLUE, line_width=2.5)
        col_l.plotly_chart(fig_t, use_container_width=True)

        latest_dt = aum_f["date"].max()
        snap = aum_f[aum_f["date"] == latest_dt].sort_values("aum_lakh_crore", ascending=True)
        fig_b = px.bar(
            snap,
            x="aum_lakh_crore",
            y="fund_house",
            orientation="h",
            title=f"AUM by AMC (Snapshot: {latest_dt.date()})",
            labels={"aum_lakh_crore": "AUM (Rs. Lakh Crore)", "fund_house": ""},
            text_auto=".2f",
        )
        fig_b.update_traces(marker_color=TEAL)
        col_r.plotly_chart(fig_b, use_container_width=True)

        fig_sh = px.pie(
            snap,
            names="fund_house",
            values="aum_lakh_crore",
            hole=0.45,
            title=f"Share of Selected AMC AUM ({latest_dt.date()})",
        )
        st.plotly_chart(fig_sh, use_container_width=True)

# =============================================================================
# PAGE 2: FUND PERFORMANCE
# =============================================================================
elif page == "2. Fund Performance":
    header(
        "Fund Performance — Revised Scorecard (Alpha Excluded)",
        "Risk vs. return scatter, sortable Day 3 revised scorecard, NAV vs. synthetic PRI-scale benchmark",
    )
    st.warning(
        "Educational synthetic dataset notice: Capstone `NIFTY100` / `NIFTY50` are **synthetic PRI-scale** series "
        "(0/40 regressions with p < 0.05, max R² = 0.0028). Alpha is excluded from the revised score "
        "(37.5% 3Y CAGR, 31.25% Sharpe, 18.75% inv. Expense Ratio, 12.5% inv. Max DD). Not investment advice."
    )

    sc = data["scorecard_revised"].copy()
    s1, s2, s3 = st.columns(3)
    sel_fh = s1.multiselect("Fund House", sorted(sc["fund_house"].unique()), default=sorted(sc["fund_house"].unique()))
    sel_cat = s2.multiselect("Category", sorted(sc["category"].unique()), default=sorted(sc["category"].unique()))
    sel_plan = s3.multiselect("Plan", sorted(sc["plan"].unique()), default=sorted(sc["plan"].unique()))

    sc_f = sc[sc["fund_house"].isin(sel_fh) & sc["category"].isin(sel_cat) & sc["plan"].isin(sel_plan)].copy()
    if sc_f.empty:
        st.warning("No schemes match the current filters.")
    else:
        sc_f["cagr_3yr_pct"] = sc_f["cagr_3yr"] * 100.0
        sc_f["ann_vol_pct"] = sc_f["ann_volatility"] * 100.0
        fig_sc = px.scatter(
            sc_f,
            x="cagr_3yr_pct",
            y="ann_vol_pct",
            size="aum_crore",
            color="sub_category",
            hover_name="scheme_name",
            hover_data={
                "amfi_code": True,
                "revised_composite_score": ":.2f",
                "sharpe_ratio": ":.3f",
                "expense_ratio_pct": ":.2f",
                "aum_crore": ":,.0f",
            },
            title="3-Year CAGR vs. Annualised Volatility (Bubble Size = Scheme AUM in Rs. cr)",
            labels={"cagr_3yr_pct": "3-Year CAGR (%)", "ann_vol_pct": "Annualised Volatility (%)"},
            height=430,
        )
        st.plotly_chart(fig_sc, use_container_width=True)

        st.subheader("Sortable Revised Scorecard (Day 3 — Alpha Excluded)")
        display_cols = [
            "revised_score_rank", "amfi_code", "scheme_name", "fund_house", "category",
            "sub_category", "plan", "cagr_3yr", "sharpe_ratio", "expense_ratio_pct",
            "max_drawdown", "aum_crore", "revised_composite_score",
        ]
        st.dataframe(sc_f[display_cols].sort_values("revised_score_rank"), use_container_width=True, hide_index=True)

        with st.expander("View Retained Alpha/Beta Regression Diagnostics (Synthetic PRI-scale NIFTY 100)"):
            st.dataframe(
                sc_f[["amfi_code", "scheme_name", "beta", "annualised_alpha", "r_squared", "p_value", "regression_n", "benchmark_type"]],
                use_container_width=True,
                hide_index=True,
            )

        # Normalized NAV vs synthetic PRI-scale NIFTY 100
        top_pick = st.selectbox(
            "Compare Scheme vs. Synthetic PRI-scale NIFTY 100 (Base = 100) — or open Drill-Through page",
            options=sc_f["amfi_code"].tolist(),
            format_func=lambda c: f"{c} — {sc_f.loc[sc_f['amfi_code'] == c, 'scheme_name'].iloc[0]}",
        )
        s_nav = data["fact_nav"][data["fact_nav"]["amfi_code"].astype(str) == str(top_pick)].set_index("date")["nav"]
        n100 = data["benchmarks"][data["benchmarks"]["index_name"] == "NIFTY100"].set_index("date")["close_value"]
        comp_df = pd.DataFrame({"Selected Scheme": s_nav, "NIFTY 100 (Synthetic PRI-scale)": n100}).dropna()
        norm_df = (comp_df / comp_df.iloc[0] * 100.0).reset_index().melt("date", var_name="Series", value_name="Index")
        fig_bm = px.line(norm_df, x="date", y="Index", color="Series", title=f"Normalized Growth ({top_pick} vs. Synthetic PRI-scale NIFTY 100)")
        st.plotly_chart(fig_bm, use_container_width=True)

# =============================================================================
# PAGE 3: INVESTOR ANALYTICS
# =============================================================================
elif page == "3. Investor Analytics":
    header(
        "Investor Analytics — Simulated 5,000-Investor Transaction Sample",
        "State SIP totals, transaction mix, age-group SIP averages, and monthly transaction volume",
    )
    st.caption(
        "Limitation: `fact_transactions` is a synthetically generated sample (`5,000` unique investors, `32,778` rows, "
        "`2024-01-01`..`2025-05-30`). Demographics always deduplicate by `investor_id`."
    )

    tx = data["fact_transactions"]
    f1, f2, f3 = st.columns(3)
    sel_st = f1.multiselect("State", sorted(tx["state"].unique()), default=sorted(tx["state"].unique()))
    sel_age = f2.multiselect("Age Group", ["18-25", "26-35", "36-45", "46-55", "56+"], default=["18-25", "26-35", "36-45", "46-55", "56+"])
    sel_tier = f3.multiselect("City Tier", ["T30", "B30"], default=["T30", "B30"])

    tx_f = tx[tx["state"].isin(sel_st) & tx["age_group"].isin(sel_age) & tx["city_tier"].isin(sel_tier)]
    if tx_f.empty:
        st.warning("No transactions match the selected filters.")
    else:
        inv_u = tx_f["investor_id"].nunique()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Unique Investors", f"{inv_u:,}")
        m2.metric("Transactions", f"{len(tx_f):,}")
        m3.metric("Total Value", f"Rs. {tx_f['amount_inr'].sum() / 1e7:,.2f} cr")
        m4.metric("KYC Verified %", f"{(tx_f['kyc_status'] == 'Verified').mean() * 100:.1f}%")

        c1, c2 = st.columns(2)
        st_amt = (tx_f.groupby("state", as_index=False)["amount_inr"].sum()).assign(amount_cr=lambda d: d["amount_inr"] / 1e7).sort_values("amount_cr")
        fig_st = px.bar(st_amt, x="amount_cr", y="state", orientation="h", title="Total Transaction Value by State (Rs. Crore)", labels={"amount_cr": "Amount (Rs. Crore)", "state": ""})
        fig_st.update_traces(marker_color=BLUE)
        c1.plotly_chart(fig_st, use_container_width=True)

        tx_split = tx_f.groupby("transaction_type", as_index=False).agg(tx_count=("tx_id", "count"), amount_cr=("amount_inr", lambda s: s.sum() / 1e7))
        fig_tp = px.pie(tx_split, names="transaction_type", values="tx_count", hole=0.42, title="Transaction Count Split (SIP / Lumpsum / Redemption)")
        c2.plotly_chart(fig_tp, use_container_width=True)

        c3, c4 = st.columns(2)
        sip_f = tx_f[tx_f["transaction_type"] == "SIP"]
        if not sip_f.empty:
            age_avg = sip_f.groupby("age_group", as_index=False)["amount_inr"].mean()
            fig_ag = px.bar(
                age_avg, x="age_group", y="amount_inr",
                category_orders={"age_group": ["18-25", "26-35", "36-45", "46-55", "56+"]},
                title="Average SIP Amount by Age Group (Rs.)",
                labels={"age_group": "Age Group", "amount_inr": "Avg SIP Amount (Rs.)"},
                text_auto=",.0f",
            )
            fig_ag.update_traces(marker_color=TEAL)
            c3.plotly_chart(fig_ag, use_container_width=True)
        else:
            c3.info("No SIP rows in filtered selection.")

        vol = tx_f.groupby("year_month", as_index=False).agg(tx_count=("tx_id", "count")).sort_values("year_month")
        fig_vol = px.line(vol, x="year_month", y="tx_count", markers=True, title="Monthly Transaction Volume Trend", labels={"year_month": "Month", "tx_count": "Transaction Count"})
        fig_vol.update_traces(line_color=AMBER, line_width=2.3)
        c4.plotly_chart(fig_vol, use_container_width=True)

# =============================================================================
# PAGE 4: SIP & MARKET TRENDS
# =============================================================================
elif page == "4. SIP & Market Trends":
    header(
        "SIP & Market Trends — Industry Flows & Category Heatmap",
        "Monthly SIP inflow bars vs. synthetic PRI-scale Nifty 50 (2022–2025) & FY 2024–25 category flows",
    )
    st.caption(
        "Benchmark & causality notice: `NIFTY50` (`10_benchmark_indices.csv`) is a **synthetic PRI-scale series** "
        "(not official NSE TRI). Plotting together shows time alignment only — **SIP inflows do not imply causation**."
    )

    sm = data["sip_market"].copy()
    sm["year"] = sm["month_date"].dt.year
    cat = data["cat_inflows"].copy()

    s1, s2 = st.columns(2)
    sel_yrs = s1.multiselect("SIP / Nifty Years", sorted(sm["year"].unique()), default=sorted(sm["year"].unique()))
    sel_cats = s2.multiselect("FY 2024–25 Categories", sorted(cat["category"].unique()), default=sorted(cat["category"].unique()))

    sm_f = sm[sm["year"].isin(sel_yrs)].sort_values("month_date")
    if not sm_f.empty:
        fig_dual = make_subplots(specs=[[{"secondary_y": True}]])
        fig_dual.add_trace(
            go.Bar(x=sm_f["month_date"], y=sm_f["sip_inflow_crore"], name="Monthly SIP Inflow (Rs. cr)", marker_color=BLUE, opacity=0.82),
            secondary_y=False,
        )
        fig_dual.add_trace(
            go.Scatter(x=sm_f["month_date"], y=sm_f["nifty50_close_eom"], name="NIFTY 50 (Synthetic PRI-scale, EOM)", mode="lines+markers", line=dict(color=AMBER, width=2.3)),
            secondary_y=True,
        )
        fig_dual.update_layout(title="Monthly SIP Inflows vs. Synthetic PRI-scale NIFTY 50 (2022–2025)", height=430, legend=dict(orientation="h", y=1.08))
        fig_dual.update_yaxes(title_text="SIP Inflow (Rs. Crore)", secondary_y=False)
        fig_dual.update_yaxes(title_text="NIFTY 50 Level (PRI-scale)", secondary_y=True)
        st.plotly_chart(fig_dual, use_container_width=True)

    cat_f = cat[cat["category"].isin(sel_cats)]
    if not cat_f.empty:
        c1, c2 = st.columns([1.35, 1])
        piv = cat_f.pivot(index="category", columns="month", values="net_inflow_crore")
        fig_hm = px.imshow(piv, aspect="auto", color_continuous_scale="YlGnBu", text_auto=",.0f", title="Category Net Inflows Heatmap (FY 2024–25, Rs. cr; all positive)")
        c1.plotly_chart(fig_hm, use_container_width=True)

        top5_cat = cat_f.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore", ascending=False).head(5)
        fig_t5 = px.bar(top5_cat.sort_values("net_inflow_crore"), x="net_inflow_crore", y="category", orientation="h", title="Top 5 Categories by FY 2024–25 Net Inflow (Rs. cr)", text_auto=",.0f")
        fig_t5.update_traces(marker_color=TEAL)
        c2.plotly_chart(fig_t5, use_container_width=True)

# =============================================================================
# DRILL-THROUGH: NAV DETAIL
# =============================================================================
else:
    header("Drill-Through: Scheme NAV & Drawdown Detail", "Granular daily NAV, drawdown trajectory, and metadata")
    sc = data["scorecard_revised"]
    pick = st.selectbox(
        "Select Scheme",
        options=sc["amfi_code"].tolist(),
        format_func=lambda c: f"{c} — {sc.loc[sc['amfi_code'] == c, 'scheme_name'].iloc[0]}",
    )
    row = sc[sc["amfi_code"] == pick].iloc[0]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Revised Rank", f"#{int(row['revised_score_rank'])} / 40")
    m2.metric("Revised Score", f"{row['revised_composite_score']:.2f}")
    m3.metric("3Y CAGR / Sharpe", f"{row['cagr_3yr']*100:.2f}% / {row['sharpe_ratio']:.2f}")
    m4.metric("Max Drawdown", f"{row['max_drawdown']*100:.2f}% ({row['recovery_status']})")

    n_df = data["fact_nav"][data["fact_nav"]["amfi_code"].astype(str) == str(pick)].sort_values("date").copy()
    n_df["running_max"] = n_df["nav"].cummax()
    n_df["drawdown_pct"] = (n_df["nav"] / n_df["running_max"] - 1.0) * 100.0
    fig_d = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, subplot_titles=("Daily NAV (Rs.)", "Drawdown from Peak (%)"))
    fig_d.add_trace(go.Scatter(x=n_df["date"], y=n_df["nav"], name="NAV (Rs.)", line=dict(color=BLUE)), row=1, col=1)
    fig_d.add_trace(go.Scatter(x=n_df["date"], y=n_df["drawdown_pct"], name="Drawdown (%)", fill="tozeroy", line=dict(color="#D62728")), row=2, col=1)
    fig_d.update_layout(height=540, showlegend=False)
    st.plotly_chart(fig_d, use_container_width=True)
    st.caption(
        f"Fund House: {row['fund_house']} | Category: {row['category']} / {row['sub_category']} | Plan: {row['plan']} | "
        f"Expense Ratio: {row['expense_ratio_pct']:.2f}% | Retained OLS (synthetic PRI-scale NIFTY100): "
        f"Beta={row['beta']:.4f}, R²={row['r_squared']:.6f}, p={row['p_value']:.4f}"
    )
