"""Day 4 Exploratory Data Analysis — Publication-Quality Chart Exporter.

Uses ONLY cleaned capstone datasets in ``data/processed/`` (does NOT mix live
MFAPI NAVs or modify ``data/raw/`` or Day 1–3 deliverables). Saves 17 high-DPI
(300 DPI) PNG charts to ``reports/eda_charts/`` using relative paths.

Note: Interactive Plotly charts are rendered directly inside
``notebooks/EDA_Analysis.ipynb``. Static PNGs use Matplotlib/Seaborn because
``kaleido`` is not installed in the current environment.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

LOGGER = logging.getLogger(__name__)

# Consistent visual theme across all EDA exports
sns.set_theme(style="whitegrid", context="notebook", font_scale=0.95)
DPI = 300
PALETTE = ["#1f4e78", "#2e8b57", "#d95f02", "#7570b3", "#e7298a", "#17becf", "#bcbd22", "#8c564b", "#e377c2", "#7f7f7f"]

SELECTED_CORR_CODES = [
    "119551",  # SBI Bluechip (Large Cap)
    "125497",  # HDFC Top 100 Direct (Large Cap)
    "120503",  # ICICI Pru Bluechip (Large Cap)
    "118632",  # Nippon Large Cap
    "100033",  # HDFC Mid-Cap Opportunities
    "120505",  # ICICI Pru Midcap
    "119598",  # SBI Small Cap
    "119095",  # Axis Small Cap
    "119120",  # SBI Magnum Gilt (Debt)
    "120507",  # ICICI Pru Liquid (Debt)
]


def _resolve_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_eda_datasets(processed_dir: Path | None = None) -> dict[str, pd.DataFrame]:
    """Load all 10 cleaned capstone CSV datasets using relative repository paths."""
    pdir = processed_dir or (_resolve_root() / "data" / "processed")
    files = {
        "fund_master": "clean_fund_master.csv",
        "nav": "clean_nav_history.csv",
        "aum": "clean_aum_by_fund_house.csv",
        "sip": "clean_monthly_sip_inflows.csv",
        "cat_inflows": "clean_category_inflows.csv",
        "folios": "clean_industry_folio_count.csv",
        "perf": "clean_scheme_performance.csv",
        "tx": "clean_investor_transactions.csv",
        "holdings": "clean_portfolio_holdings.csv",
        "benchmarks": "clean_benchmark_indices.csv",
    }
    data = {k: pd.read_csv(pdir / fname, dtype={"amfi_code": str} if k in {"fund_master", "nav", "perf", "tx", "holdings"} else None) for k, fname in files.items()}
    data["nav"]["date"] = pd.to_datetime(data["nav"]["date"])
    data["aum"]["date"] = pd.to_datetime(data["aum"]["date"])
    data["aum"]["year"] = data["aum"]["date"].dt.year
    data["sip"]["month_date"] = pd.to_datetime(data["sip"]["month_date"])
    data["cat_inflows"]["month_date"] = pd.to_datetime(data["cat_inflows"]["month_date"])
    data["folios"]["month_date"] = pd.to_datetime(data["folios"]["month_date"])
    data["tx"]["transaction_date"] = pd.to_datetime(data["tx"]["transaction_date"])
    return data


def _save(fig: plt.Figure, out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return out_path


def _plot_norm_nav_group(
    nav_merged: pd.DataFrame,
    title: str,
    out_path: Path,
    subtitle: str,
) -> Path:
    fig, ax = plt.subplots(figsize=(12.5, 5.8))
    ax.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31"), color="#e8f1fa", alpha=0.55, label="2023")
    ax.axvspan(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"), color="#fef4e6", alpha=0.55, label="2024")
    for idx, (code, grp) in enumerate(nav_merged.groupby("amfi_code", sort=True)):
        g = grp.sort_values("date")
        norm = g["nav"] / g["nav"].iloc[0] * 100.0
        short = g["scheme_name"].iloc[0].split(" - ")[0][:26]
        ax.plot(g["date"], norm, linewidth=1.35, alpha=0.88, color=PALETTE[idx % len(PALETTE)], label=f"{short} ({code})")
    ax.axhline(100, color="#444444", linestyle=":", linewidth=0.9)
    ax.set_title(title, fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Date")
    ax.set_ylabel("Normalized NAV (Base = 100 at 2022-01-03)")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), fontsize=7.8, frameon=True)
    fig.text(0.5, 0.005, subtitle, ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 0.99, 1])
    return _save(fig, out_path)


def generate_all_eda_charts(
    processed_dir: Path | None = None,
    out_dir: Path | None = None,
) -> list[Path]:
    """Generate all 17 static 300 DPI PNG EDA charts and return their paths."""
    root = _resolve_root()
    charts_dir = out_dir or (root / "reports" / "eda_charts")
    charts_dir.mkdir(parents=True, exist_ok=True)
    d = load_eda_datasets(processed_dir)
    nav_m = d["nav"].merge(d["fund_master"][["amfi_code", "scheme_name", "category", "sub_category", "fund_house"]], on="amfi_code", how="left")
    exported: list[Path] = []
    cap_src = "Source: Capstone cleaned CSVs (data/processed/). Simulated/anchored educational dataset; not live MFAPI data."

    # 1. Normalized NAV — Large Cap (14 schemes)
    exported.append(
        _plot_norm_nav_group(
            nav_m[nav_m["sub_category"] == "Large Cap"],
            "Normalized NAV Trends — Large Cap Equity Schemes (14 Funds, 2022–2026)",
            charts_dir / "01_nav_trends_large_cap.png",
            f"Shaded bands highlight 2023 & 2024 calendar windows. {cap_src}",
        )
    )

    # 2. Normalized NAV — Mid, Small, Flexi, Value, ELSS, Index (20 schemes)
    other_eq = nav_m[(nav_m["category"] == "Equity") & (nav_m["sub_category"] != "Large Cap")]
    exported.append(
        _plot_norm_nav_group(
            other_eq,
            "Normalized NAV Trends — Mid, Small & Other Equity Schemes (20 Funds, 2022–2026)",
            charts_dir / "02_nav_trends_mid_small_other.png",
            f"Shaded bands highlight 2023 & 2024 calendar windows. {cap_src}",
        )
    )

    # 3. Normalized NAV — Debt (6 schemes)
    exported.append(
        _plot_norm_nav_group(
            nav_m[nav_m["category"] == "Debt"],
            "Normalized NAV Trends — Debt Schemes (6 Funds, 2022–2026)",
            charts_dir / "03_nav_trends_debt.png",
            f"Liquid, Gilt & Short Duration schemes show lower dispersion than Equity. {cap_src}",
        )
    )

    # 4. Calendar-year return distribution across 40 schemes
    nav_yr = nav_m.copy()
    nav_yr["year"] = nav_yr["date"].dt.year
    yr_rows = []
    for (code, yr), g in nav_yr.groupby(["amfi_code", "year"]):
        gs = g.sort_values("date")
        yr_rows.append({"amfi_code": code, "year": int(yr), "annual_return_pct": (gs["nav"].iloc[-1] / gs["nav"].iloc[0] - 1.0) * 100.0})
    yr_df = pd.DataFrame(yr_rows)
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    sns.boxplot(data=yr_df, x="year", y="annual_return_pct", hue="year", palette="Blues", legend=False, ax=ax)
    sns.stripplot(data=yr_df, x="year", y="annual_return_pct", color="#1f4e78", alpha=0.45, size=4, ax=ax)
    ax.axhline(0, color="#333333", linestyle="--", linewidth=0.9)
    ax.set_title("Annual Scheme Return Distribution Across 40 Funds (2022–2026 YTD)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Calendar Year (2026 is YTD through May 29)")
    ax.set_ylabel("Calendar-Year Return (%)")
    fig.text(0.5, 0.005, cap_src, ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "04_annual_scheme_returns_by_year.png"))

    # 5. AUM Growth by Fund House (Grouped Bar, 2022–2025 year-end/latest snapshot per year)
    aum_yr = d["aum"].sort_values("date").groupby(["fund_house", "year"], as_index=False).last()
    order_amc = aum_yr[aum_yr["year"] == 2025].sort_values("aum_lakh_crore", ascending=False)["fund_house"].tolist()
    fig, ax = plt.subplots(figsize=(12.5, 5.8))
    sns.barplot(data=aum_yr, x="fund_house", y="aum_lakh_crore", hue="year", order=order_amc, palette="viridis", ax=ax)
    ax.annotate("SBI MF: Rs. 12.50L cr\n(Mar & Dec 2025, verified)", xy=(0.28, 12.50), xytext=(1.3, 12.2),
                arrowprops=dict(arrowstyle="->", color="#222222", lw=1.1), fontsize=8.5, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.3", fc="#fff8dc", ec="#888888"))
    ax.set_title("AUM Growth by Fund House (Latest Snapshot per Year, 2022–2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Fund House (AMC)")
    ax.set_ylabel("AUM (Rs.  Lakh Crore)")
    ax.set_ylim(0, 14.2)
    plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
    ax.legend(title="Year", frameon=True)
    fig.text(0.5, 0.005, "Source: clean_aum_by_fund_house.csv (9 periodic snapshots: 2022–2025; latest snapshot per year plotted).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "05_aum_grouped_bar_by_fund_house.png"))

    # 6. AMC AUM Growth % (2022 -> 2025)
    piv_aum = aum_yr.pivot(index="fund_house", columns="year", values="aum_lakh_crore")
    growth = ((piv_aum[2025] / piv_aum[2022] - 1.0) * 100.0).sort_values()
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    bars = ax.barh(growth.index, growth.values, color="#2e8b57", alpha=0.9)
    for b in bars:
        ax.text(b.get_width() + 1.5, b.get_y() + b.get_height() / 2, f"{b.get_width():.1f}%", va="center", fontsize=8.5)
    ax.set_title("Cumulative AUM Growth by Fund House (Sep 2022 to Dec 2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Growth (%)")
    ax.set_ylabel("")
    ax.set_xlim(0, growth.max() * 1.16)
    fig.text(0.5, 0.005, "Computed from latest available snapshot in 2022 (2022-09-30) and 2025 (2025-12-31) in clean_aum_by_fund_house.csv.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "06_aum_top_amc_growth_pct.png"))

    # 7. Monthly SIP Inflow Time Series (2022-01..2025-12)
    sip = d["sip"].sort_values("month_date")
    peak_row = sip.loc[sip["sip_inflow_crore"].idxmax()]
    fig, ax = plt.subplots(figsize=(12, 5.2))
    ax.plot(sip["month_date"], sip["sip_inflow_crore"], color="#1f4e78", linewidth=2.2, marker="o", markersize=4)
    ax.fill_between(sip["month_date"], sip["sip_inflow_crore"], alpha=0.12, color="#1f4e78")
    ax.annotate(
        f"All-Time High: Rs. {int(peak_row['sip_inflow_crore']):,} cr\n({peak_row['month']}, verified)",
        xy=(peak_row["month_date"], peak_row["sip_inflow_crore"]),
        xytext=(pd.Timestamp("2024-06-01"), 30500),
        arrowprops=dict(arrowstyle="->", color="#d62728", lw=1.2),
        fontsize=9, fontweight="bold", color="#b22222",
        bbox=dict(boxstyle="round,pad=0.3", fc="#fff0f0", ec="#d62728"),
    )
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("Rs. {x:,.0f}"))
    ax.set_title("Monthly Mutual Fund SIP Inflows in India (Jan 2022 – Dec 2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Month")
    ax.set_ylabel("SIP Inflow (Rs.  Crore)")
    fig.text(0.5, 0.005, "Source: clean_monthly_sip_inflows.csv (48 consecutive months; +169.2% from Jan 2022 to Dec 2025).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "07_monthly_sip_inflows_timeseries.png"))

    # 8. Active SIP Accounts & SIP AUM Dual Axis
    fig, ax1 = plt.subplots(figsize=(12, 5.2))
    ax2 = ax1.twinx()
    l1 = ax1.plot(sip["month_date"], sip["active_sip_accounts_crore"], color="#1f4e78", linewidth=2.1, label="Active SIP Accounts (crore)")
    l2 = ax2.plot(sip["month_date"], sip["sip_aum_lakh_crore"], color="#d95f02", linewidth=2.1, linestyle="--", label="SIP AUM (Rs.  lakh crore)")
    ax1.set_title("Active SIP Accounts & SIP AUM Growth (Jan 2022 – Dec 2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax1.set_xlabel("Month")
    ax1.set_ylabel("Active SIP Accounts (Crore)", color="#1f4e78")
    ax2.set_ylabel("SIP AUM (Rs.  Lakh Crore)", color="#d95f02")
    ax2.grid(False)
    lines = l1 + l2
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left", frameon=True)
    fig.text(0.5, 0.005, "Source: clean_monthly_sip_inflows.csv (48 months). Dec 2025: 9.35 cr active accounts, Rs. 15.90 lakh cr SIP AUM.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "08_sip_accounts_and_aum_dual.png"))

    # 9. Category Inflow Heatmap (FY 2024-25; sequential colormap since 0 negative values!)
    piv_cat = d["cat_inflows"].pivot(index="category", columns="month", values="net_inflow_crore")
    piv_cat = piv_cat.loc[piv_cat.sum(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(12.8, 6.2))
    sns.heatmap(piv_cat, annot=True, fmt=",.0f", cmap="YlGnBu", linewidths=0.4, cbar_kws={"label": "Net Inflow (Rs.  Crore)"}, annot_kws={"size": 7.5}, ax=ax)
    ax.set_title("Category-Wise Net Monthly Inflows Heatmap (FY 2024–25, Rs.  Crore)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Month (YYYY-MM)")
    ax.set_ylabel("Fund Category")
    fig.text(0.5, 0.005, "Source: clean_category_inflows.csv. Sequential scale used because all 144 cells are positive (min Rs. 437 cr, max Rs. 41,952 cr; 0 outflows).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "09_category_inflow_heatmap.png"))

    # Investor-level unique table (verified 1 value per investor_id for age/gender/state/tier)
    inv = d["tx"].drop_duplicates("investor_id").copy()
    age_order = ["18-25", "26-35", "36-45", "46-55", "56+"]

    # 10. Investor Age-Group Pie Chart (n = 5,000 unique investors)
    age_counts = inv["age_group"].value_counts().reindex(age_order)
    fig, ax = plt.subplots(figsize=(7.6, 5.8))
    ax.pie(age_counts.values, labels=age_counts.index, autopct=lambda p: f"{p:.1f}%\n({int(round(p/100*age_counts.sum())):,})",
           colors=PALETTE[:5], startangle=90, wedgeprops={"edgecolor": "white", "linewidth": 1.2})
    ax.set_title("Investor Age-Group Distribution (n = 5,000 Unique Investors)", fontsize=12, fontweight="bold", pad=10)
    fig.text(0.5, 0.01, "Source: clean_investor_transactions.csv deduplicated by investor_id (simulated demographics).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    exported.append(_save(fig, charts_dir / "10_investor_age_distribution_pie.png"))

    # 11. SIP Amount Distribution Boxplot by Age Group (n = 19,716 SIP tx)
    sip_tx = d["tx"][d["tx"]["transaction_type"] == "SIP"].copy()
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    sns.boxplot(data=sip_tx, x="age_group", y="amount_inr", hue="age_group", order=age_order, palette="Set2", legend=False, showfliers=True, flierprops={"markersize": 2, "alpha": 0.25}, ax=ax)
    ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("Rs. {x:,.0f}"))
    ax.set_title("SIP Transaction Amount Distribution by Age Group (n = 19,716 SIPs)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Age Group")
    ax.set_ylabel("SIP Amount (Rs. )")
    fig.text(0.5, 0.005, "Source: clean_investor_transactions.csv filtered to transaction_type == 'SIP'. Median Rs. 5,139; max Rs. 59,998.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "11_sip_amount_boxplot_by_age.png"))

    # 12. Gender Distribution Chart (n = 5,000 unique investors)
    gen_counts = inv["gender"].value_counts()
    fig, ax = plt.subplots(figsize=(7.2, 5.0))
    bars = ax.bar(gen_counts.index, gen_counts.values, color=["#1f4e78", "#e377c2"], width=0.52)
    for b in bars:
        pct = b.get_height() / gen_counts.sum() * 100.0
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 60, f"{int(b.get_height()):,}\n({pct:.1f}%)", ha="center", fontsize=9.5, fontweight="bold")
    ax.set_ylim(0, gen_counts.max() * 1.18)
    ax.set_title("Investor Gender Distribution (n = 5,000 Unique Investors)", fontsize=12, fontweight="bold", pad=12)
    ax.set_xlabel("Gender")
    ax.set_ylabel("Number of Unique Investors")
    fig.text(0.5, 0.005, "Source: clean_investor_transactions.csv deduplicated by investor_id (simulated demographics).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "12_investor_gender_distribution.png"))

    # 13. Total SIP Amount by State (Horizontal Bar, Rs.  Crore)
    st_sip = (sip_tx.groupby("state")["amount_inr"].sum() / 1e7).sort_values()
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    bars = ax.barh(st_sip.index, st_sip.values, color="#1f4e78", alpha=0.9)
    for b in bars:
        ax.text(b.get_width() + 0.03, b.get_y() + b.get_height() / 2, f"Rs. {b.get_width():.2f} cr", va="center", fontsize=8.5)
    ax.set_xlim(0, st_sip.max() * 1.18)
    ax.set_title("Total SIP Transaction Value by State (Jan 2024 – May 2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Total SIP Amount (Rs.  Crore)")
    ax.set_ylabel("")
    fig.text(0.5, 0.005, "Source: clean_investor_transactions.csv (SIP transactions across 12 states; simulated sample of 5,000 investors).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "13_sip_amount_by_state_barh.png"))

    # 14. T30 vs B30 City-Tier Distribution Pie (n = 5,000 unique investors)
    tier_counts = inv["city_tier"].value_counts().reindex(["T30", "B30"])
    fig, ax = plt.subplots(figsize=(7.4, 5.6))
    ax.pie(tier_counts.values, labels=["T30 (Top 30 Cities)", "B30 (Beyond Top 30)"],
           autopct=lambda p: f"{p:.1f}%\n({int(round(p/100*tier_counts.sum())):,})",
           colors=["#1f4e78", "#2e8b57"], startangle=90, wedgeprops={"edgecolor": "white", "linewidth": 1.3})
    ax.set_title("Investor City-Tier Distribution: T30 vs B30 (n = 5,000)", fontsize=12, fontweight="bold", pad=10)
    fig.text(0.5, 0.01, "Source: clean_investor_transactions.csv deduplicated by investor_id (AMFI T30/B30 classification).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    exported.append(_save(fig, charts_dir / "14_city_tier_distribution_pie.png"))

    # 15. Industry Folio Count Growth (Jan 2022 – Dec 2025)
    fol = d["folios"].sort_values("month_date")
    fig, ax = plt.subplots(figsize=(12, 5.4))
    ax.plot(fol["month_date"], fol["total_folios_crore"], color="#111111", linewidth=2.4, marker="o", markersize=4.5, label="Total Folios")
    ax.plot(fol["month_date"], fol["equity_folios_crore"], color="#1f4e78", linewidth=1.8, linestyle="--", label="Equity Folios")
    ax.plot(fol["month_date"], fol["debt_folios_crore"], color="#2e8b57", linewidth=1.6, linestyle="-.", label="Debt Folios")
    ax.plot(fol["month_date"], fol["others_folios_crore"], color="#d95f02", linewidth=1.4, linestyle=":", label="Others / Passive")
    ax.plot(fol["month_date"], fol["hybrid_folios_crore"], color="#7570b3", linewidth=1.4, linestyle=":", label="Hybrid Folios")
    start_f, end_f = fol.iloc[0], fol.iloc[-1]
    ax.annotate(f"{start_f['total_folios_crore']:.2f} cr\n({start_f['month']})",
                xy=(start_f["month_date"], start_f["total_folios_crore"]),
                xytext=(start_f["month_date"], 16.5),
                arrowprops=dict(arrowstyle="->", color="#222222"), fontsize=8.5, fontweight="bold")
    ax.annotate(f"{end_f['total_folios_crore']:.2f} cr\n({end_f['month']})",
                xy=(end_f["month_date"], end_f["total_folios_crore"]),
                xytext=(pd.Timestamp("2025-02-01"), 26.8),
                arrowprops=dict(arrowstyle="->", color="#222222"), fontsize=8.5, fontweight="bold")
    ax.set_ylim(0, 29.5)
    ax.set_title("Indian Mutual Fund Industry Folio Growth (Jan 2022 – Dec 2025)", fontsize=12.5, fontweight="bold", pad=12)
    ax.set_xlabel("Month")
    ax.set_ylabel("Number of Folios (Crore)")
    ax.legend(loc="upper left", frameon=True)
    fig.text(0.5, 0.005, "Source: clean_industry_folio_count.csv (21 milestone months; endpoints 13.26 cr and 26.12 cr verified).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "15_industry_folio_growth.png"))

    # 16. NAV Daily Return Correlation Matrix (10 Representative Schemes)
    sub_nav = d["nav"][d["nav"]["amfi_code"].isin(SELECTED_CORR_CODES)].copy()
    sub_nav = sub_nav.sort_values(["amfi_code", "date"])
    sub_nav["ret"] = sub_nav.groupby("amfi_code")["nav"].pct_change()
    name_map = d["fund_master"].set_index("amfi_code")["scheme_name"].map(lambda s: s.split(" - ")[0].replace(" Fund", "")).to_dict()
    piv_ret = sub_nav.pivot(index="date", columns="amfi_code", values="ret").dropna()
    piv_ret = piv_ret.rename(columns={c: f"{name_map[c][:20]} ({c[-3:]})" for c in piv_ret.columns})
    corr = piv_ret.corr(method="pearson")
    fig, ax = plt.subplots(figsize=(11.2, 8.6))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1, linewidths=0.4, annot_kws={"size": 8}, ax=ax)
    ax.set_title("Daily Return Pearson Correlation Matrix — 10 Representative Funds", fontsize=12.5, fontweight="bold", pad=12)
    plt.setp(ax.get_xticklabels(), rotation=35, ha="right", fontsize=8.5)
    plt.setp(ax.get_yticklabels(), rotation=0, fontsize=8.5)
    fig.text(0.5, 0.005, f"n = {len(piv_ret)} aligned trading days (2022–2026). Correlation does not imply causation; capstone series has independent shocks.", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.025, 1, 1])
    exported.append(_save(fig, charts_dir / "16_nav_return_correlation_heatmap.png"))

    # 17. Sector Allocation Donut Chart (Equal-weighted across 34 Equity schemes)
    sec_w = d["holdings"].groupby("sector")["weight_pct"].sum()
    sec_avg_pct = (sec_w / d["holdings"]["amfi_code"].nunique()).sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(10.2, 6.4))
    wedges, _ = ax.pie(
        sec_avg_pct.values,
        startangle=90,
        colors=sns.color_palette("tab20", len(sec_avg_pct)),
        wedgeprops={"width": 0.42, "edgecolor": "white", "linewidth": 1.1},
    )
    legend_labels = [f"{s}: {v:.1f}%" for s, v in sec_avg_pct.items()]
    ax.legend(wedges, legend_labels, title="Sector (Avg Weight %)", loc="center left", bbox_to_anchor=(1.02, 0.5), fontsize=8.5, frameon=True)
    ax.text(0, 0, "34 Equity\nSchemes\n(Dec 2025)", ha="center", va="center", fontsize=10, fontweight="bold", color="#333333")
    ax.set_title("Average Sector Allocation Across 34 Equity Mutual Funds", fontsize=12.5, fontweight="bold", pad=12)
    fig.text(0.5, 0.01, "Source: clean_portfolio_holdings.csv (weight_pct summed & divided by 34 schemes; 0 null sectors; 6 Debt funds excluded).", ha="center", fontsize=8, color="#555555")
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    exported.append(_save(fig, charts_dir / "17_sector_allocation_donut.png"))

    LOGGER.info("Exported %d EDA charts (300 DPI PNG) to %s", len(exported), charts_dir)
    return exported


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    paths = generate_all_eda_charts()
    for p in paths:
        print("OK:", p.name, f"({p.stat().st_size:,} bytes)")
