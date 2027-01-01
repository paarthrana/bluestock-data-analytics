"""Render 4 publication-grade dashboard page PNGs and multi-page reports/Dashboard.pdf.

Uses ``dashboard/data_loader.py`` directly so every KPI, chart, and footnote
matches the interactive Streamlit app (``dashboard/app.py``) exactly.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import compute_page1_kpis, load_dashboard_data  # noqa: E402

LOGGER = logging.getLogger(__name__)
NAVY = "#102A43"
BLUE = "#1F4E78"
TEAL = "#2E8B57"
AMBER = "#D95F02"
PURPLE = "#7570B3"
BG = "#F5F7FA"
DPI = 200

sns.set_theme(style="whitegrid", context="notebook", font_scale=0.88)


def _page_canvas(title: str, subtitle: str, kpis: list[tuple[str, str, str]] | None = None) -> tuple[plt.Figure, gridspec.GridSpec]:
    fig = plt.figure(figsize=(16, 9), facecolor=BG)
    # Top banner
    banner = fig.add_axes([0.02, 0.90, 0.96, 0.08], facecolor=NAVY)
    banner.set_xticks([])
    banner.set_yticks([])
    for sp in banner.spines.values():
        sp.set_visible(False)
    banner.text(0.015, 0.62, title, color="white", fontsize=16, fontweight="bold", va="center")
    banner.text(0.015, 0.23, subtitle, color="#DCEEFB", fontsize=9.5, va="center")
    banner.text(0.985, 0.50, "Bluestock MF Analytics  |  Capstone Dashboard", color="#BCCCDC", fontsize=9.5, ha="right", va="center", fontweight="bold")

    top = 0.875
    if kpis:
        n = len(kpis)
        gap = 0.015
        w = (0.96 - gap * (n - 1)) / n
        for i, (label, value, note) in enumerate(kpis):
            ax_k = fig.add_axes([0.02 + i * (w + gap), 0.77, w, 0.105], facecolor="white")
            ax_k.set_xticks([])
            ax_k.set_yticks([])
            for sp in ax_k.spines.values():
                sp.set_color("#D9E2EC")
                sp.set_linewidth(1.0)
            ax_k.text(0.06, 0.74, label, color="#486581", fontsize=8.8, fontweight="bold", va="center")
            ax_k.text(0.06, 0.40, value, color=NAVY, fontsize=15, fontweight="bold", va="center")
            ax_k.text(0.06, 0.13, note, color="#627D98", fontsize=7.2, va="center")
        top = 0.74

    gs = gridspec.GridSpec(2, 2, figure=fig, left=0.095, right=0.93, top=top, bottom=0.09, wspace=0.28, hspace=0.36)
    return fig, gs


def _footer(fig: plt.Figure, text: str) -> None:
    fig.text(0.5, 0.018, text, ha="center", fontsize=8, color="#486581")


def export_all_pages(out_dir: Path | None = None) -> tuple[list[Path], Path]:
    reports_dir = out_dir or (PROJECT_ROOT / "reports")
    reports_dir.mkdir(parents=True, exist_ok=True)
    data = load_dashboard_data(PROJECT_ROOT)
    k = compute_page1_kpis(data)
    png_paths: list[Path] = []

    # ---- PAGE 1: INDUSTRY OVERVIEW ----
    fig1, gs1 = _page_canvas(
        "Page 1: Industry Overview — Indian Mutual Fund Landscape",
        "Verified KPIs with exact reporting dates/scopes • Top-10 AMC periodic AUM snapshots (2022–2025)",
        kpis=[
            ("TOP-10 AMC AUM (DEC 2025)", f"Rs. {k['top10_amc_aum_lakh_cr']:.2f} L cr", "10 AMCs in fact_aum (PDF full industry: Rs. 81L cr)"),
            ("MONTHLY SIP INFLOW (DEC 2025)", f"Rs. {k['sip_inflow_crore']:,.0f} cr", f"All-time high • {k['sip_active_accts_cr']:.2f} cr active accounts"),
            ("INDUSTRY FOLIOS (DEC 2025)", f"{k['folios_crore']:.2f} cr", "Up from 13.26 cr in Jan 2022 (+97.0%)"),
            ("TOP-10 AMC SCHEMES (DEC 2025)", f"{k['top10_amc_schemes']:,}", "10 AMCs in fact_aum (PDF full industry: 1,908)"),
        ],
    )
    aum = data["fact_aum"]
    trend = aum.groupby("date", as_index=False)["aum_lakh_crore"].sum().sort_values("date")
    ax1 = fig1.add_subplot(gs1[0, 0])
    ax1.plot(trend["date"], trend["aum_lakh_crore"], color=BLUE, linewidth=2.4, marker="o", markersize=5)
    ax1.fill_between(trend["date"], trend["aum_lakh_crore"], alpha=0.12, color=BLUE)
    ax1.set_title("Top-10 AMC AUM Trend (9 Periodic Snapshots, 2022–2025)", fontweight="bold")
    ax1.set_ylabel("AUM (Rs. Lakh Crore)")
    ax1.set_xlabel("")
    ax1.yaxis.set_major_formatter(mticker.FormatStrFormatter("Rs. %.0fL"))

    latest_aum = aum[aum["date"] == aum["date"].max()].sort_values("aum_lakh_crore")
    ax2 = fig1.add_subplot(gs1[0, 1])
    bars = ax2.barh(latest_aum["fund_house"], latest_aum["aum_lakh_crore"], color=TEAL, alpha=0.9)
    for b in bars:
        ax2.text(b.get_width() + 0.15, b.get_y() + b.get_height() / 2, f"{b.get_width():.2f}", va="center", fontsize=7.5)
    ax2.set_xlim(0, latest_aum["aum_lakh_crore"].max() * 1.18)
    ax2.set_title("AUM by AMC (Dec 2025, Rs. Lakh Crore)", fontweight="bold")
    ax2.set_xlabel("AUM (Rs. Lakh Crore)")

    ax3 = fig1.add_subplot(gs1[1, 0])
    ax3.pie(latest_aum["aum_lakh_crore"], labels=[s.replace(" Mutual Fund", "").replace(" MF", "") for s in latest_aum["fund_house"]],
            autopct="%1.1f%%", startangle=90, wedgeprops={"width": 0.44, "edgecolor": "white"}, textprops={"fontsize": 7.5},
            colors=sns.color_palette("tab10", len(latest_aum)))
    ax3.set_title("Share Within Top-10 Tracked AMCs (Dec 2025)", fontweight="bold")

    fol = data["folios"].sort_values("month_date")
    ax4 = fig1.add_subplot(gs1[1, 1])
    ax4.plot(fol["month_date"], fol["total_folios_crore"], color=NAVY, linewidth=2.2, label="Total")
    ax4.plot(fol["month_date"], fol["equity_folios_crore"], color=BLUE, linestyle="--", linewidth=1.7, label="Equity")
    ax4.plot(fol["month_date"], fol["debt_folios_crore"], color=TEAL, linestyle="-.", linewidth=1.5, label="Debt")
    ax4.set_title("Industry Folio Growth (2022–2025, Crore)", fontweight="bold")
    ax4.set_ylabel("Folios (Crore)")
    ax4.legend(frameon=True, fontsize=8)
    _footer(fig1, "Source: database/bluestock_mf.db (fact_aum, fact_sip_industry) & clean_industry_folio_count.csv • Slicers in interactive app: Years, Fund House.")
    p1 = reports_dir / "dashboard_page_1_industry_overview.png"
    fig1.savefig(p1, dpi=DPI, facecolor=BG)
    plt.close(fig1)
    png_paths.append(p1)

    # ---- PAGE 2: FUND PERFORMANCE ----
    fig2, gs2 = _page_canvas(
        "Page 2: Fund Performance — Revised Scorecard (Alpha Excluded)",
        "Weights: 37.5% 3Y CAGR • 31.25% Sharpe • 18.75% Inv. Expense Ratio • 12.5% Inv. Max DD  |  Not investment advice",
    )
    sc = data["scorecard_revised"].copy()
    sc["cagr_3yr_pct"] = sc["cagr_3yr"] * 100.0
    sc["ann_vol_pct"] = sc["ann_volatility"] * 100.0

    ax1 = fig2.add_subplot(gs2[0, 0])
    sc_plot = ax1.scatter(sc["cagr_3yr_pct"], sc["ann_vol_pct"], s=sc["aum_crore"] / 120.0,
                          c=sc["revised_composite_score"], cmap="viridis", alpha=0.82, edgecolors="white", linewidth=0.6)
    fig2.colorbar(sc_plot, ax=ax1, label="Revised Score")
    ax1.set_title("3Y CAGR vs. Annualised Volatility (Size = Scheme AUM)", fontweight="bold")
    ax1.set_xlabel("3-Year CAGR (%)")
    ax1.set_ylabel("Annualised Volatility (%)")

    ax2 = fig2.add_subplot(gs2[0, 1])
    top5 = sc.sort_values("revised_score_rank").head(5)
    n100 = data["benchmarks"][data["benchmarks"]["index_name"] == "NIFTY100"].set_index("date")["close_value"]
    series_d = {f"{r['scheme_name'].split(' - ')[0][:20]}": data["fact_nav"][data["fact_nav"]["amfi_code"].astype(str) == r["amfi_code"]].set_index("date")["nav"] for _, r in top5.iterrows()}
    series_d["NIFTY 100 (PRI-scale)"] = n100
    comb = pd.DataFrame(series_d).dropna()
    norm = comb / comb.iloc[0] * 100.0
    for col in norm.columns:
        if "NIFTY 100" in col:
            ax2.plot(norm.index, norm[col], color="#D62728", linestyle="--", linewidth=2.0, label=col)
        else:
            ax2.plot(norm.index, norm[col], linewidth=1.35, label=col)
    ax2.set_title("Top 5 Revised Funds vs. Synthetic PRI-scale NIFTY 100", fontweight="bold")
    ax2.set_ylabel("Normalized (Base = 100)")
    ax2.legend(fontsize=6.8, loc="upper left", frameon=True)

    # Bottom spanning table: Top 10 revised scorecard
    ax_tbl = fig2.add_subplot(gs2[1, :])
    ax_tbl.axis("off")
    top10 = sc.sort_values("revised_score_rank").head(10)
    tbl_data = [
        [
            int(r["revised_score_rank"]), r["amfi_code"], r["scheme_name"][:36], r["category"], r["plan"],
            f"{r['cagr_3yr']*100:.2f}%", f"{r['sharpe_ratio']:.2f}", f"{r['expense_ratio_pct']:.2f}%",
            f"{r['max_drawdown']*100:.2f}%", f"{r['aum_crore']:,.0f}", f"{r['revised_composite_score']:.2f}",
        ]
        for _, r in top10.iterrows()
    ]
    tbl = ax_tbl.table(
        cellText=tbl_data,
        colLabels=["Rank", "Code", "Scheme Name", "Category", "Plan", "3Y CAGR", "Sharpe", "Exp. Ratio", "Max DD", "AUM (cr)", "Rev. Score"],
        colWidths=[0.04, 0.06, 0.27, 0.07, 0.06, 0.08, 0.065, 0.08, 0.08, 0.085, 0.08],
        loc="center", cellLoc="center",
    )
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(7.4)
    tbl.scale(1, 1.38)
    for (row_i, col_i), cell in tbl.get_celld().items():
        if row_i == 0:
            cell.set_facecolor(NAVY)
            cell.get_text().set_color("white")
            cell.get_text().set_weight("bold")
        elif row_i % 2 == 0:
            cell.set_facecolor("#EDF2F7")
    ax_tbl.set_title("Top 10 Funds — Revised Day 3 Scorecard (Alpha Excluded; OLS Diagnostics: 0/40 p < 0.05, Max R² = 0.0028)", fontweight="bold", pad=8)
    _footer(fig2, "Source: fund_scorecard_revised.csv, fact_nav, fact_performance & synthetic PRI-scale NIFTY100 • Slicers in app: Fund House, Category, Plan + Drill-Through NAV Detail.")
    p2 = reports_dir / "dashboard_page_2_fund_performance.png"
    fig2.savefig(p2, dpi=DPI, facecolor=BG)
    plt.close(fig2)
    png_paths.append(p2)

    # ---- PAGE 3: INVESTOR ANALYTICS ----
    tx = data["fact_transactions"]
    fig3, gs3 = _page_canvas(
        "Page 3: Investor Analytics — Simulated 5,000-Investor Transaction Sample",
        "State transaction value, transaction-type mix, age-group SIP averages, and monthly transaction volume (2024–2025)",
        kpis=[
            ("UNIQUE INVESTORS", f"{tx['investor_id'].nunique():,}", "Deduplicated on investor_id"),
            ("TOTAL TRANSACTIONS", f"{len(tx):,}", "Jan 2024 – May 2025"),
            ("TOTAL VALUE", f"Rs. {tx['amount_inr'].sum()/1e7:,.2f} cr", "All tx types (SIP + Lumpsum + Red.)"),
            ("KYC VERIFIED SHARE", f"{(tx['kyc_status']=='Verified').mean()*100:.1f}%", "Synthetic sample"),
        ],
    )
    st_amt = (tx.groupby("state")["amount_inr"].sum() / 1e7).sort_values()
    ax1 = fig3.add_subplot(gs3[0, 0])
    ax1.barh(st_amt.index, st_amt.values, color=BLUE, alpha=0.9)
    ax1.set_title("Total Transaction Amount by State (Rs. Crore)", fontweight="bold")
    ax1.set_xlabel("Amount (Rs. Crore)")

    tp = tx.groupby("transaction_type").size()
    ax2 = fig3.add_subplot(gs3[0, 1])
    ax2.pie(tp.values, labels=tp.index, autopct="%1.1f%%", startangle=90, wedgeprops={"width": 0.44, "edgecolor": "white"},
            colors=[BLUE, TEAL, AMBER])
    ax2.set_title("Transaction Count Split (SIP / Lumpsum / Redemption)", fontweight="bold")

    sip_tx = tx[tx["transaction_type"] == "SIP"]
    age_order = ["18-25", "26-35", "36-45", "46-55", "56+"]
    age_avg = sip_tx.groupby("age_group")["amount_inr"].mean().reindex(age_order)
    ax3 = fig3.add_subplot(gs3[1, 0])
    bars3 = ax3.bar(age_avg.index, age_avg.values, color=TEAL, width=0.58)
    for b in bars3:
        ax3.text(b.get_x() + b.get_width() / 2, b.get_height() + 200, f"Rs. {b.get_height():,.0f}", ha="center", fontsize=7.5)
    ax3.set_ylim(0, age_avg.max() * 1.18)
    ax3.set_title("Average SIP Amount by Age Group (Rs.)", fontweight="bold")
    ax3.set_ylabel("Average SIP (Rs.)")

    vol = tx.groupby("year_month").size().sort_index()
    ax4 = fig3.add_subplot(gs3[1, 1])
    ax4.plot(vol.index, vol.values, color=AMBER, linewidth=2.2, marker="o", markersize=4)
    ax4.set_title("Monthly Transaction Volume Trend", fontweight="bold")
    ax4.set_ylabel("Transactions")
    plt.setp(ax4.get_xticklabels(), rotation=35, ha="right", fontsize=7.5)
    _footer(fig3, "Source: database/bluestock_mf.db (fact_transactions, synthetic 5,000-investor sample) • Slicers in app: State, Age Group, City Tier (T30/B30).")
    p3 = reports_dir / "dashboard_page_3_investor_analytics.png"
    fig3.savefig(p3, dpi=DPI, facecolor=BG)
    plt.close(fig3)
    png_paths.append(p3)

    # ---- PAGE 4: SIP & MARKET TRENDS ----
    fig4, gs4 = _page_canvas(
        "Page 4: SIP & Market Trends — Industry Flows & Category Heatmap",
        "Monthly SIP inflow bars vs. synthetic PRI-scale Nifty 50 (2022–2025) • FY 2024–25 category flows (all positive, no causation implied)",
    )
    sm = data["sip_market"].sort_values("month_date")
    ax1 = fig4.add_subplot(gs4[0, :])
    ax1_r = ax1.twinx()
    ax1.bar(sm["month_date"], sm["sip_inflow_crore"], width=20, color=BLUE, alpha=0.80, label="Monthly SIP Inflow (Rs. cr)")
    ax1_r.plot(sm["month_date"], sm["nifty50_close_eom"], color=AMBER, linewidth=2.3, marker="o", markersize=3.5, label="NIFTY 50 (Synthetic PRI-scale, EOM)")
    ax1.set_title("Monthly SIP Inflows vs. Synthetic PRI-scale NIFTY 50 (Jan 2022 – Dec 2025)", fontweight="bold")
    ax1.set_ylabel("SIP Inflow (Rs. Crore)", color=BLUE)
    ax1_r.set_ylabel("NIFTY 50 Level (PRI-scale)", color=AMBER)
    ax1_r.grid(False)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True)

    piv_cat = data["cat_inflows"].pivot(index="category", columns="month", values="net_inflow_crore")
    piv_cat = piv_cat.loc[piv_cat.sum(axis=1).sort_values(ascending=False).index]
    ax2 = fig4.add_subplot(gs4[1, 0])
    sns.heatmap(piv_cat, cmap="YlGnBu", cbar_kws={"label": "Rs. cr"}, linewidths=0.3, ax=ax2)
    ax2.set_title("Category Net Inflows Heatmap (FY 2024–25, Rs. cr)", fontweight="bold")
    ax2.set_xlabel("")
    ax2.set_ylabel("")
    plt.setp(ax2.get_xticklabels(), rotation=40, ha="right", fontsize=7)
    plt.setp(ax2.get_yticklabels(), fontsize=7)

    top5_cat = data["cat_inflows"].groupby("category")["net_inflow_crore"].sum().sort_values(ascending=False).head(5).sort_values()
    ax3 = fig4.add_subplot(gs4[1, 1])
    b4 = ax3.barh(top5_cat.index, top5_cat.values, color=TEAL, alpha=0.9)
    for b in b4:
        ax3.text(b.get_width() + 5000, b.get_y() + b.get_height() / 2, f"Rs. {b.get_width():,.0f} cr", va="center", fontsize=8)
    ax3.set_xlim(0, top5_cat.max() * 1.24)
    ax3.set_title("Top 5 Categories by Net Inflow (FY 2024–25)", fontweight="bold")
    ax3.set_xlabel("Cumulative Net Inflow (Rs. Crore)")
    _footer(fig4, "Source: fact_sip_industry, clean_category_inflows.csv & synthetic PRI-scale NIFTY50 • Time alignment only; SIP inflows do not imply causation.")
    p4 = reports_dir / "dashboard_page_4_sip_market_trends.png"
    fig4.savefig(p4, dpi=DPI, facecolor=BG)
    plt.close(fig4)
    png_paths.append(p4)

    # Compile 4-page PDF via Pillow
    pdf_path = reports_dir / "Dashboard.pdf"
    pil_pages = [Image.open(p).convert("RGB") for p in png_paths]
    pil_pages[0].save(pdf_path, save_all=True, append_images=pil_pages[1:], resolution=DPI)
    LOGGER.info("Exported 4 dashboard PNGs and %s (%d bytes)", pdf_path, pdf_path.stat().st_size)
    return png_paths, pdf_path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    pngs, pdf = export_all_pages()
    for p in pngs:
        print("PNG:", p.name, f"({p.stat().st_size:,} bytes)")
    print("PDF:", pdf.name, f"({pdf.stat().st_size:,} bytes)")
