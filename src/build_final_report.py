"""Build the polished 25-35 page Bluestock Capstone Final Report PDF (ReportLab).

Reads verified data directly from project CSV/JSON exports and embeds genuine
project charts/screenshots — zero fabricated numbers or charts.

Run from repository root:
    /opt/anaconda3/bin/python3 src/build_final_report.py
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    Frame,
)

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "reports" / "Final_Report.pdf"

# Bluestock-inspired executive palette
NAVY = colors.HexColor("#102A43")
BLUE = colors.HexColor("#1F4E78")
TEAL = colors.HexColor("#2E8B57")
AMBER = colors.HexColor("#D95F02")
LIGHT_BG = colors.HexColor("#F0F4F8")
ALT_ROW = colors.HexColor("#F7FAFC")
BORDER = colors.HexColor("#BCCCDC")
MUTED = colors.HexColor("#486581")
WARN_BG = colors.HexColor("#FFF8E6")
WARN_BORDER = colors.HexColor("#D97706")

PAGE_W, PAGE_H = A4
MARGIN = 1.65 * cm
CONTENT_W = PAGE_W - 2 * MARGIN


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_kicker": ParagraphStyle("ck", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=11, textColor=colors.HexColor("#9FB3C8"), alignment=TA_CENTER, spaceAfter=12),
        "cover_title": ParagraphStyle("ct", parent=base["Title"], fontName="Helvetica-Bold", fontSize=28, leading=34, textColor=colors.white, alignment=TA_CENTER, spaceAfter=10),
        "cover_sub": ParagraphStyle("cs", parent=base["Normal"], fontName="Helvetica", fontSize=14, leading=19, textColor=colors.HexColor("#DCEEFB"), alignment=TA_CENTER, spaceAfter=24),
        "cover_meta": ParagraphStyle("cm", parent=base["Normal"], fontName="Helvetica", fontSize=11, leading=17, textColor=colors.white, alignment=TA_CENTER),
        "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=17, leading=21, textColor=NAVY, spaceBefore=4, spaceAfter=8),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, leading=16, textColor=BLUE, spaceBefore=10, spaceAfter=5),
        "body": ParagraphStyle("body", parent=base["Normal"], fontName="Helvetica", fontSize=9.3, leading=13.5, textColor=colors.HexColor("#1F2933"), alignment=TA_JUSTIFY, spaceAfter=6),
        "bullet": ParagraphStyle("bul", parent=base["Normal"], fontName="Helvetica", fontSize=9.1, leading=13, leftIndent=14, firstLineIndent=-8, textColor=colors.HexColor("#1F2933"), spaceAfter=3),
        "caption": ParagraphStyle("cap", parent=base["Italic"], fontName="Helvetica-Oblique", fontSize=8.0, leading=10.5, textColor=MUTED, alignment=TA_CENTER, spaceBefore=3, spaceAfter=8),
        "callout": ParagraphStyle("call", parent=base["Normal"], fontName="Helvetica", fontSize=8.8, leading=12.5, textColor=colors.HexColor("#3E2700")),
        "th": ParagraphStyle("th", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=7.4, leading=9.5, textColor=colors.white, alignment=TA_CENTER),
        "td": ParagraphStyle("td", parent=base["Normal"], fontName="Helvetica", fontSize=7.2, leading=9.3, textColor=colors.HexColor("#1F2933"), alignment=TA_LEFT),
        "td_r": ParagraphStyle("td_r", parent=base["Normal"], fontName="Helvetica", fontSize=7.2, leading=9.3, textColor=colors.HexColor("#1F2933"), alignment=TA_CENTER),
        "mono": ParagraphStyle("mono", parent=base["Code"], fontName="Courier", fontSize=7.2, leading=9.6, textColor=colors.HexColor("#102A43"), backColor=LIGHT_BG),
    }


def _cover_bg(canvas: Any, doc: Any) -> None:
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    # Accent bars
    canvas.setFillColor(TEAL)
    canvas.rect(0, PAGE_H - 0.55 * cm, PAGE_W, 0.55 * cm, stroke=0, fill=1)
    canvas.setFillColor(BLUE)
    canvas.rect(0, 0, PAGE_W, 2.2 * cm, stroke=0, fill=1)
    canvas.setFillColor(colors.HexColor("#DCEEFB"))
    canvas.setFont("Helvetica", 8.5)
    canvas.drawCentredString(PAGE_W / 2, 1.05 * cm, "Educational Capstone Project • Public/Simulated Data • Not Financial Advice")
    canvas.restoreState()


def _content_hf(canvas: Any, doc: Any) -> None:
    canvas.saveState()
    # Header bar
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.6)
    canvas.line(MARGIN, PAGE_H - 1.15 * cm, PAGE_W - MARGIN, PAGE_H - 1.15 * cm)
    canvas.setFont("Helvetica-Bold", 7.8)
    canvas.setFillColor(NAVY)
    canvas.drawString(MARGIN, PAGE_H - 0.98 * cm, "BLUESTOCK FINTECH  |  MUTUAL FUND ANALYTICS CAPSTONE")
    canvas.setFont("Helvetica", 7.6)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 0.98 * cm, "Data Analyst Internship — Final Report")
    # Footer
    canvas.line(MARGIN, 1.15 * cm, PAGE_W - MARGIN, 1.15 * cm)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 0.75 * cm, "Paarth Rana  •  Submitted: 31 December 2026")
    canvas.drawRightString(PAGE_W - MARGIN, 0.75 * cm, f"Page {doc.page}")
    canvas.restoreState()


def _img(path: Path, max_w: float, max_h: float) -> Image:
    with PILImage.open(path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    return Image(str(path), width=iw * scale, height=ih * scale, hAlign="CENTER")


def _styled_table(rows: list[list[Any]], col_widths: list[float], st: dict[str, ParagraphStyle], center_from: int = 99) -> Table:
    data = []
    for r_idx, row in enumerate(rows):
        row_cells = []
        for c_idx, val in enumerate(row):
            if r_idx == 0:
                row_cells.append(Paragraph(str(val), st["th"]))
            else:
                sty = st["td_r"] if c_idx >= center_from else st["td"]
                row_cells.append(Paragraph(str(val), sty))
        data.append(row_cells)
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ALT_ROW]),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3.2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
        ])
    )
    return tbl


def _callout(text: str, st: dict[str, ParagraphStyle]) -> Table:
    t = Table([[Paragraph(text, st["callout"])]], colWidths=[CONTENT_W])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WARN_BG),
        ("BOX", (0, 0), (-1, -1), 0.8, WARN_BORDER),
        ("LINEBEFORE", (0, 0), (0, -1), 3.2, WARN_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


def _kpi_strip(items: list[tuple[str, str, str]], st: dict[str, ParagraphStyle]) -> Table:
    n = len(items)
    cw = CONTENT_W / n
    cells = []
    for label, val, note in items:
        p = Paragraph(
            f"<font size=7 color='#486581'><b>{label}</b></font><br/>"
            f"<font size=13 color='#102A43'><b>{val}</b></font><br/>"
            f"<font size=6.6 color='#627D98'>{note}</font>",
            ParagraphStyle("kp", alignment=TA_CENTER, leading=13.5),
        )
        cells.append(p)
    t = Table([cells], colWidths=[cw] * n)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
        ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


def _section_title(num: str, title: str, st: dict[str, ParagraphStyle]) -> list[Any]:
    return [
        Paragraph(f"<font color='#2E8B57'>SECTION {num}</font>  |  {title}", st["h1"]),
        Table([[""]], colWidths=[CONTENT_W], rowHeights=[2], style=[("BACKGROUND", (0, 0), (-1, -1), BLUE)]),
        Spacer(1, 8),
    ]


def build_final_report(out_path: Path = OUT_PDF) -> Path:
    st = _styles()
    # Load verified data
    sc_rev = pd.read_csv(ROOT / "fund_scorecard_revised.csv", dtype={"amfi_code": str}).sort_values("revised_score_rank")
    comp = pd.read_csv(ROOT / "reports" / "scorecard_comparison.csv", dtype={"amfi_code": str})
    ab = pd.read_csv(ROOT / "alpha_beta.csv", dtype={"amfi_code": str})
    dd = pd.read_csv(ROOT / "reports" / "drawdown_summary.csv", dtype={"amfi_code": str})
    vc = pd.read_csv(ROOT / "data" / "processed" / "var_cvar_results.csv", dtype={"amfi_code": str})
    recs = pd.read_csv(ROOT / "data" / "processed" / "fund_recommendations.csv", dtype={"amfi_code": str})
    coh = pd.read_csv(ROOT / "data" / "processed" / "investor_cohort_summary.csv")
    dqc = pd.read_csv(ROOT / "reports" / "data_quality_summary.csv")
    recon = json.loads((ROOT / "reports" / "day2_db_reconciliation.json").read_text())
    mfapi_rep = json.loads((ROOT / "reports" / "live_nav_fetch_report.json").read_text())
    qres = json.loads((ROOT / "reports" / "day2_sql_query_results.json").read_text())

    story: list[Any] = []

    # =========================================================================
    # PAGE 1: COVER PAGE
    # =========================================================================
    story.append(Spacer(1, 4.2 * cm))
    story.append(Paragraph("BLUESTOCK FINTECH  •  DATA ANALYST INTERNSHIP CAPSTONE", st["cover_kicker"]))
    story.append(Paragraph("Mutual Fund Analytics &amp;<br/>Investor Insights Platform", st["cover_title"]))
    story.append(Paragraph("End-to-End ETL Pipeline, SQLite Star Schema, Exploratory Data Analysis,<br/>Risk-Adjusted Performance, Interactive Dashboard &amp; Advanced Analytics", st["cover_sub"]))
    story.append(Spacer(1, 1.4 * cm))
    story.append(Table([[""]], colWidths=[7 * cm], rowHeights=[3], style=[("BACKGROUND", (0, 0), (-1, -1), TEAL)]))
    story.append(Spacer(1, 1.5 * cm))
    story.append(Paragraph(
        "<b>Student:</b> Paarth Rana<br/>"
        "<b>Organisation:</b> Bluestock Fintech Pvt. Ltd.<br/>"
        "<b>Project Type:</b> Individual Capstone Project (D1–D7)<br/>"
        "<b>Submission Date:</b> 31 December 2026<br/>"
        "<b>Stack:</b> Python 3.13 • Pandas • SQLite • SQLAlchemy • SciPy • Plotly • Streamlit",
        st["cover_meta"],
    ))
    story.append(NextPageTemplate("Content"))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 2: TABLE OF CONTENTS
    # =========================================================================
    story.extend(_section_title("00", "Table of Contents", st))
    toc_rows = [
        ["Section", "Title", "Core Focus"],
        ["01", "Executive Summary", "Objectives, deliverables, headline verified metrics & limitations"],
        ["02", "Introduction & Business Context", "Indian MF landscape, fintech analytics, scope & business questions"],
        ["03", "Data Sources & Understanding", "10 core CSVs, 6 live MFAPI files, provenance & quality audit"],
        ["04", "ETL Pipeline & Data Cleaning", "Ingestion, MFAPI scheme correction, cleaning & DB reconciliation"],
        ["05", "Database Design & SQL Analysis", "SQLite 7-table star schema, grains & 10 analytical SQL queries"],
        ["06", "Exploratory Data Analysis (EDA)", "NAV, AUM, SIP, folios, demographics, geography, sectors & correlation"],
        ["07", "Performance Analytics & Scorecard", "CAGR, Sharpe, Sortino, Alpha/Beta, drawdown & revised scorecard"],
        ["08", "Interactive 4-Page Dashboard", "Streamlit + Plotly fallback, slicers, drill-through & PNG/PDF exports"],
        ["09", "Advanced Analytics (D6)", "Historical VaR/CVaR, investor cohorts & rule-based recommender"],
        ["10", "Key Business Insights", "Cross-phase synthesis across all six completed deliverables"],
        ["11", "Limitations & Risk Disclosures", "Synthetic data, PRI-scale benchmarks, KYC & platform constraints"],
        ["12", "Conclusion & Future Scope", "Achievements, skills demonstrated, roadmap & next steps"],
        ["13", "Appendix", "Folder tree, formulas, tech stack, 37-test summary & references"],
    ]
    story.append(_styled_table(toc_rows, [1.6 * cm, 6.2 * cm, CONTENT_W - 7.8 * cm], st, center_from=99))
    story.append(Spacer(1, 16))
    story.append(_kpi_strip([
        ("SCHEMES ANALYSED", "40", "Capstone universe (Equity: 34, Debt: 6)"),
        ("RAW CORE RECORDS", "87,533", "Across 10 CSV datasets"),
        ("LIVE MFAPI VERIFIED", "6 / 6", "25,993 raw rows (1 flagged zero)"),
        ("AUTOMATED TESTS", "37 / 37", "100% passing in 0.245s"),
    ], st))
    story.append(Spacer(1, 12))
    story.append(_callout(
        "<b>Data Provenance Statement:</b> This report strictly separates (a) the 40-scheme capstone dataset "
        "(educational anchored/simulated NAVs and synthetic 5,000-investor transactions), (b) 6 independently verified "
        "live <code>api.mfapi.in</code> NAV histories, and (c) synthetic PRI-scale benchmark series "
        "(<code>NIFTY50</code> / <code>NIFTY100</code>). Native Power BI <code>.pbix</code> remains outstanding due to "
        "macOS Apple Silicon platform availability; a fully interactive Streamlit + Plotly dashboard and 4-page PDF are delivered instead.",
        st,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 3: EXECUTIVE SUMMARY
    # =========================================================================
    story.extend(_section_title("01", "Executive Summary", st))
    story.append(Paragraph(
        "The Bluestock Fintech Mutual Fund Analytics Platform consolidates fragmented mutual fund data — NAV histories, "
        "AMC-level AUM snapshots, monthly industry SIP inflows, category flows, investor folio milestones, portfolio "
        "holdings, scheme performance metrics, synthetic investor transactions, and benchmark indices — into a single, "
        "reproducible, quality-verified analytics pipeline.",
        st["body"],
    ))
    story.append(Paragraph(
        "Over seven capstone stages (D1–D7), this project delivered an automated Python ETL &amp; live MFAPI integration "
        "client, a normalised SQLite star schema with enforced foreign keys, 10 analytical SQL queries, a 17-chart "
        "exploratory data analysis notebook, risk-adjusted performance analytics with a statistically defensible revised "
        "scorecard, an interactive four-page (+ drill-through) Streamlit/Plotly dashboard, historical VaR/CVaR risk "
        "modelling, investor cohort segmentation, and a peer-grouped rule-based recommendation engine.",
        st["body"],
    ))
    story.append(Paragraph("Headline Verified Findings", st["h2"]))
    for bullet in [
        "<b>AMFI Scheme Verification (D1):</b> Independent live MFAPI search caught mismatches across all 6 prompt/capstone codes (e.g., <code>125497</code> resolved to SBI Small Cap instead of HDFC Top 100 Direct). Verified codes (<code>119018</code>, <code>103504</code>, <code>108466</code>, <code>106235</code>, <code>112277</code>, <code>114458</code>) were validated by fund house, plan, option, and ISIN; Axis <code>112277</code>'s Sunday zero NAV (<code>2013-04-07</code>) was preserved raw and quarantined in cleaning.",
        "<b>Database Integrity (D2):</b> <code>database/bluestock_mf.db</code> loaded 7 tables (<code>dim_fund</code>: 40, <code>dim_date</code>: 1,612, <code>fact_nav</code>: 46,000, <code>fact_transactions</code>: 32,778, <code>fact_performance</code>: 40, <code>fact_aum</code>: 90, <code>fact_sip_industry</code>: 48) with <b>0 foreign-key violations</b> and 100% row-count reconciliation.",
        "<b>Industry Growth Milestones (D3/EDA):</b> SBI MF reached <b>Rs. 12.50 lakh crore</b> AUM (Mar &amp; Dec 2025); monthly SIP inflows peaked at <b>Rs. 31,002 crore</b> (Dec 2025, +169.18% vs Jan 2022); industry folios grew <b>13.26 → 26.12 crore</b> (+96.98%); top-10 AMC AUM rose <b>+103.04%</b> (Rs. 30.90L → Rs. 62.74L cr).",
        "<b>Alpha Exclusion Discipline (D4):</b> OLS regression vs. synthetic PRI-scale <code>NIFTY100</code> (n = 1,149 days) yielded <code>0/40</code> significant regressions (<code>p &lt; 0.05</code>, max <code>R² = 0.002793</code>). Alpha was excluded from the revised scorecard (37.5% 3Y CAGR, 31.25% Sharpe, 18.75% inv. Expense Ratio, 12.5% inv. Max DD). Top revised fund: <b>Mirae Asset Large Cap Regular (86.56)</b>.",
        "<b>Tail Risk &amp; Recommendations (D6):</b> Daily 99% CVaR spans <b>0.06%</b> (Liquid Debt) to <b>4.24%</b> (Small Cap Equity). Peer-grouped recommendations (Conservative, Balanced, Growth-oriented) strictly exclude Alpha and rank within identical <code>(category, plan)</code> groups.",
    ]:
        story.append(Paragraph(f"• {bullet}", st["bullet"]))
    story.append(Spacer(1, 8))
    story.append(_kpi_strip([
        ("TOP-10 AMC AUM (DEC 25)", "Rs. 62.74 L cr", "1,522 schemes (10 AMCs)"),
        ("SIP PEAK (DEC 25)", "Rs. 31,002 cr", "9.35 cr active accounts"),
        ("FOLIOS (DEC 25)", "26.12 cr", "+96.98% vs Jan 2022"),
        ("REVISED #1 SCORE", "86.56 / 100", "Mirae Asset Large Cap"),
    ], st))
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "<b>Primary Limitations:</b> Simulated/anchored capstone NAVs and uncorrelated synthetic PRI-scale benchmarks "
        "prevent real-world alpha/beta claims; investor demographics are synthetic and left-censored at 2024-01; "
        "and native Power BI <code>.pbix</code> remains outstanding on macOS M4 (Streamlit + PDF delivered).",
        st["body"],
    ))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 4: INTRODUCTION
    # =========================================================================
    story.extend(_section_title("02", "Introduction &amp; Business Context", st))
    story.append(Paragraph("2.1 Indian Mutual Fund Industry Context", st["h2"]))
    story.append(Paragraph(
        "India's mutual fund industry has experienced sustained retailisation over the past four years, driven by "
        "Systematic Investment Plans (SIPs), digital KYC onboarding, direct-plan adoption, and broader participation "
        "beyond Top-30 (T30) cities into Beyond Top-30 (B30) markets. Within the capstone documentation, industry-wide "
        "reference figures cite over Rs. 81 lakh crore in total AUM across 1,908 schemes and 26.12 crore investor folios "
        "as of December 2025, with monthly SIP inflows reaching an all-time high of Rs. 31,002 crore. Throughout this "
        "report, figures derived directly from our 10-AMC subset (Rs. 62.74 lakh crore, 1,522 schemes) are strictly "
        "distinguished from those PDF industry-wide reference milestones.",
        st["body"],
    ))
    story.append(Paragraph("2.2 Why Data Analytics Matters in Fintech", st["h2"]))
    story.append(Paragraph(
        "Retail investors and financial advisors routinely struggle with fragmented public disclosures: daily NAVs sit "
        "in AMFI text files or third-party REST APIs, AUM resides in quarterly AMC PDFs, SIP totals appear in monthly "
        "industry notes, and portfolio disclosures vary by AMC format. Unified ETL pipelines, relational warehouses, "
        "and transparent risk-adjusted analytics transform raw disclosures into repeatable, auditable decision support.",
        st["body"],
    ))
    story.append(Paragraph("2.3 Project Objectives &amp; Scope", st["h2"]))
    obj_rows = [
        ["Phase", "Deliverable", "Weight", "Core Objective"],
        ["D1", "ETL Pipeline &amp; API", "15%", "Ingest 10 CSVs, validate AMFI codes, fetch verified live MFAPI NAVs"],
        ["D2", "SQLite Star Schema", "10%", "Clean data, load normalised schema with FKs, verify 10 SQL queries"],
        ["D3", "EDA Notebook", "15%", "10 analytical areas, 17 publication PNGs, validate industry milestones"],
        ["D4", "Performance Analytics", "15%", "Returns, CAGR, Sharpe, Sortino, OLS Alpha/Beta, DD &amp; revised scorecard"],
        ["D5", "Interactive Dashboard", "20%", "4-page + drill-through dashboard, slicers, PNGs &amp; Dashboard.pdf"],
        ["D6", "Advanced Analytics", "10%", "Historical VaR/CVaR, cohort segmentation &amp; rule-based recommender"],
        ["D7", "Final Report &amp; Slides", "15%", "Executive PDF report, 18-slide PPTX &amp; final readiness audit"],
    ]
    story.append(_styled_table(obj_rows, [1.4 * cm, 4.0 * cm, 1.8 * cm, CONTENT_W - 7.2 * cm], st, center_from=2))
    story.append(Paragraph("2.4 Business Questions Addressed", st["h2"]))
    for q in [
        "How do NAVs, returns, volatilities, and maximum drawdowns vary across Equity and Debt schemes (2022–2026)?",
        "Which AMCs drive total AUM scale and growth across periodic snapshots from 2022 to 2025?",
        "How rapidly have monthly SIP inflows, active accounts, SIP AUM, and industry folios expanded?",
        "What demographic, geographic (state / T30 / B30), and transaction-type patterns appear in the 5,000-investor sample?",
        "Which funds lead on risk-adjusted return, cost efficiency, and tail-risk containment inside comparable peer groups?",
        "Do the supplied capstone fund returns exhibit statistically valid sensitivity to the supplied benchmark indices?",
    ]:
        story.append(Paragraph(f"• {q}", st["bullet"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 5: DATA SOURCES & UNDERSTANDING
    # =========================================================================
    story.extend(_section_title("03", "Data Sources &amp; Data Understanding", st))
    story.append(Paragraph(
        "The project ingests <b>10 core capstone CSV datasets</b> (<b>87,533 total rows</b>) plus <b>6 independently "
        "verified live MFAPI NAV CSVs</b> (<b>25,993 raw rows</b>). Original raw files under <code>data/raw/</code> were "
        "never modified or overwritten; all downstream workflows read from <code>data/processed/</code> or read-only "
        "SQLite URI connections (<code>mode=ro</code>).",
        st["body"],
    ))
    ds_rows = [
        ["Dataset", "Rows", "Cols", "Missing", "Dups", "Date Span / Granularity", "Provenance Type"],
        ["01_fund_master.csv", "40", "15", "0", "0", "Launch 1996–2015 / Scheme", "Real names; legacy AMFI codes"],
        ["02_nav_history.csv", "46,000", "3", "0", "0", "2022-01-03..2026-05-29 / Daily", "Anchored / simulated NAVs"],
        ["03_aum_by_fund_house.csv", "90", "5", "0", "0", "9 snapshots (2022–2025) / AMC", "AMFI-referenced periodic"],
        ["04_monthly_sip_inflows.csv", "48", "6", "12*", "0", "2022-01..2025-12 / Monthly", "AMFI Monthly Note macro"],
        ["05_category_inflows.csv", "144", "3", "0", "0", "2024-04..2025-03 / Cat-Month", "FY25 positive-only flows"],
        ["06_industry_folio_count.csv", "21", "6", "0", "0", "2022-01..2025-12 / Milestone", "AMFI milestone snapshots"],
        ["07_scheme_performance.csv", "40", "19", "0", "0", "Static snapshot / Scheme", "Independent capstone run"],
        ["08_investor_transactions.csv", "32,778", "13", "0", "0", "2024-01-01..2025-05-30 / Tx", "Synthetic (5,000 investors)"],
        ["09_portfolio_holdings.csv", "322", "8", "0", "0", "2025-12-31 / 34 Equity funds", "Simulated holdings (to 38.2%)"],
        ["10_benchmark_indices.csv", "8,050", "3", "0", "0", "2022-01-03..2026-05-29 / Daily", "Synthetic PRI-scale (7 indices)"],
        ["live_nav/*.csv (6 files)", "25,993", "6", "0", "0", "2006-04-03..2026-12-24 / Daily", "Live api.mfapi.in (verified)"],
    ]
    story.append(_styled_table(ds_rows, [3.9 * cm, 1.3 * cm, 0.9 * cm, 1.2 * cm, 0.9 * cm, 4.4 * cm, CONTENT_W - 12.6 * cm], st, center_from=1))
    story.append(Paragraph("*Only missing cells in core data: 12 baseline 2022 NULLs in 04_monthly_sip_inflows.csv (yoy_growth_pct).", st["caption"]))
    story.append(Paragraph("Key Schema &amp; Provenance Nuances", st["h2"]))
    for n in [
        "<b>07_scheme_performance.csv vs. 02_nav_history.csv:</b> Raw <code>category</code> in <code>07_scheme_performance.csv</code> stores sub-categories (Large Cap, Liquid, etc.), renamed to <code>sub_category</code> during Day 2 cleaning. Its precomputed <code>return_3yr_pct</code> (12–23%) also diverges from Day 3 CAGRs computed from <code>fact_nav</code> (30–35%), confirming independent simulation runs.",
        "<b>Capstone AMFI Codes vs. Live MFAPI:</b> Capstone tables retain legacy codes (e.g., <code>125497</code>, <code>119551</code>). Day 1 live API verification established the true AMFI codes (<code>119018</code>, <code>103504</code>, <code>108466</code>, <code>106235</code>, <code>112277</code>, <code>114458</code>) via a nullable bridge column <code>dim_fund.live_mfapi_code</code> — raw CSVs remain untouched.",
        "<b>No Live/Capstone Mixing:</b> Live MFAPI NAV histories are stored separately in <code>data/raw/live_nav/</code> and <code>data/processed/clean_live_nav.csv</code> and are never blended into <code>fact_nav</code> or capstone performance ratios.",
    ]:
        story.append(Paragraph(f"• {n}", st["bullet"]))
    story.append(Spacer(1, 8))
    story.append(_img(ROOT / "reports" / "eda_charts" / "17_sector_allocation_donut.png", CONTENT_W * 0.85, 8.2 * cm))
    story.append(Paragraph("Figure 3.1: Equal-weighted sector exposure across 34 Equity schemes in 09_portfolio_holdings.csv (Dec 2025; 6 Debt funds excluded).", st["caption"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 6: ETL & DATA CLEANING (PART 1 — MFAPI VERIFICATION)
    # =========================================================================
    story.extend(_section_title("04", "ETL Pipeline &amp; Data Cleaning", st))
    story.append(Paragraph("4.1 Modular Architecture &amp; Validation Principles", st["h2"]))
    story.append(Paragraph(
        "The ETL layer comprises three reusable Python modules using <code>pathlib</code> relative paths, structured "
        "logging, and strict fail-fast validation: <code>src/data_ingestion.py</code> (discovery, profiling, dynamic "
        "<code>fund_master</code> exploration, AMFI referential integrity), <code>src/live_nav_fetch.py</code> "
        "(reusable <code>mfapi.in</code> REST client with retries, HTTP/timeout/schema/identity checks), and "
        "<code>src/data_cleaning.py</code> (deterministic non-destructive cleaning exporting to <code>data/processed/</code>).",
        st["body"],
    ))
    story.append(Paragraph("4.2 Critical D1 Fix: Live MFAPI Scheme-Code Verification", st["h2"]))
    story.append(Paragraph(
        "Initial API fetches revealed that <b>all 6 codes</b> in the assignment prompt and <code>01_fund_master.csv</code> "
        "did not match the intended schemes/plans on live <code>api.mfapi.in</code> (partly due to AMC renames from "
        "<i>Top 100</i> / <i>Bluechip</i> to <i>Large Cap Fund</i>, plus 5 unrelated codes and 1 Direct/Regular mismatch). "
        "Independent search via <code>https://api.mfapi.in/mf/search</code> and external AMC/Morningstar/Value Research "
        "ISIN checks resolved all 6 schemes. Strict pre-save validation (<code>SchemeValidationError</code>) now rejects "
        "mismatched fund house, plan, option, base scheme alias, or ISIN.",
        st["body"],
    ))
    mf_rows = [["Fund", "Old Code", "Verified Code", "Live MFAPI Scheme Name", "ISIN (Growth)", "Rows", "Anomalies"]]
    for item in mfapi_rep["schemes"]:
        m = item["metadata"]
        mf_rows.append([
            item["expected_label"].split(" (")[0][:20],
            m["original_prompt_code"],
            f"<b>{m['scheme_code']}</b>",
            m["scheme_name"][:38],
            m["isin_growth"],
            f"{m['rows_fetched']:,}",
            str(m["parse_stats"]["non_positive_nav_rows"]),
        ])
    story.append(_styled_table(mf_rows, [2.7 * cm, 1.3 * cm, 1.6 * cm, 5.2 * cm, 2.3 * cm, 1.3 * cm, CONTENT_W - 14.4 * cm], st, center_from=1))
    story.append(Paragraph("Table 4.1: Verified live MFAPI mapping (6/6 VERIFIED; archived originals preserved in data/raw/live_nav_audit_original/).", st["caption"]))
    story.append(Paragraph("4.3 Axis 112277 Zero-NAV Anomaly Handling", st["h2"]))
    story.append(_callout(
        "<b>Quarantined Non-Trading-Day Placeholder:</b> Live Axis Large Cap (<code>112277</code>) returned "
        "<b>1 row with <code>nav = 0.0</code></b> on <b>2013-04-07 (Sunday)</b>, bracketed by <code>11.95</code> on "
        "Friday 2013-04-05 and <code>11.95</code> on Monday 2013-04-08. Raw output in <code>data/raw/live_nav/</code> "
        "was preserved verbatim; Day 2 cleaning quarantined the row into <code>data/processed/rejected_live_nav.csv</code> "
        "(<code>25,993 → 25,992</code> clean rows) without forward-filling across a non-trading Sunday.",
        st,
    ))
    story.append(Paragraph("4.4 Core Cleaning Rules &amp; Database Load Reconciliation", st["h2"]))
    for rule in [
        "<b>NAV History (<code>02_nav_history.csv</code>):</b> ISO dates, sorted <code>(amfi_code, date)</code>, exact dup removal, conflicting-dup quarantine, <code>nav &gt; 0</code> enforcement, explicit business-day calendar expansion with per-scheme forward-fill &amp; <code>is_imputed</code> flag (0 imputed; 40 × 1,150 = 46,000 observed rows).",
        "<b>Transactions (<code>08_investor_transactions.csv</code>):</b> Explicit <code>TRANSACTION_TYPE_MAP</code> (SIP/Lumpsum/Redemption) &amp; <code>KYC_STATUS_MAP</code> (Verified/Pending); unknowns rejected rather than guessed; <code>amount_inr &gt; 0</code>; deterministic surrogate <code>tx_id</code>.",
        "<b>Scheme Performance (<code>07_scheme_performance.csv</code>):</b> Verified <code>expense_ratio_pct</code> units as percentage points (0.55%–1.64%, all inside 0.1%–2.5%); 3×IQR outliers (e.g., Kotak Liquid Sharpe 6.18) flagged non-destructively.",
        "<b>Controlled Loading:</b> <code>src/database_loader.py</code> applies <code>database/schema.sql</code> first, enables <code>PRAGMA foreign_keys = ON</code>, loads dimensions before facts using SQLAlchemy + <code>to_sql(..., if_exists='append')</code> (never <code>replace</code>), and verifies <code>PRAGMA foreign_key_check</code>.",
    ]:
        story.append(Paragraph(f"• {rule}", st["bullet"]))
    rec_rows = [["Table", "Source File", "Source", "Cleaned", "DB Rows", "Rejected", "Status"]]
    for t in recon["tables"]:
        rec_rows.append([t["table_name"], t["source_file"][:26], f"{t['source_rows']:,}", f"{t['cleaned_rows']:,}", f"{t['database_rows']:,}", str(t["rejected_rows"]), "PASS" if t["reconciled"] else "FAIL"])
    story.append(Spacer(1, 5))
    story.append(_styled_table(rec_rows, [3.0 * cm, 4.4 * cm, 1.8 * cm, 1.8 * cm, 1.8 * cm, 1.6 * cm, CONTENT_W - 14.4 * cm], st, center_from=2))
    story.append(Paragraph("Table 4.2: SQLite load reconciliation — 0 foreign-key violations, 7/7 tables reconciled 100%.", st["caption"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 7: DATABASE DESIGN & SQL ANALYSIS
    # =========================================================================
    story.extend(_section_title("05", "Database Design &amp; SQL Analysis", st))
    story.append(Paragraph(
        "<code>database/bluestock_mf.db</code> implements a <b>7-table SQLite star schema</b> enforcing PK, FK, UNIQUE, "
        "NOT NULL, and domain CHECK constraints (<code>nav &gt; 0</code>, <code>amount_inr &gt; 0</code>, "
        "<code>plan IN ('Regular','Direct')</code>, <code>transaction_type IN ('SIP','Lumpsum','Redemption')</code>, "
        "<code>kyc_status IN ('Verified','Pending')</code>). All relationships are strictly 1:M or 1:1 to prevent fan-out duplication.",
        st["body"],
    ))
    sch_rows = [
        ["Table", "Type", "PK", "Foreign Keys", "Explicit Grain", "Rows"],
        ["dim_fund", "Dim", "fund_key", "—", "1 row per scheme (unique amfi_code)", "40"],
        ["dim_date", "Dim", "date_key", "—", "1 row per calendar day (2022–May 2026)", "1,612"],
        ["fact_nav", "Fact", "nav_id", "fund_key, date_key", "1 row per (scheme, date) NAV", "46,000"],
        ["fact_transactions", "Fact", "tx_id", "fund_key, date_key", "1 row per investor transaction", "32,778"],
        ["fact_performance", "Fact", "perf_id", "fund_key (1:1)", "1 row per scheme snapshot (aum_crore)", "40"],
        ["fact_aum", "Fact", "aum_id", "date_key", "1 row per (snapshot date, AMC)", "90"],
        ["fact_sip_industry", "Fact (Aux)", "date_key", "date_key (day 01)", "1 row per calendar month (macro SIP)", "48"],
    ]
    story.append(_styled_table(sch_rows, [2.9 * cm, 1.6 * cm, 1.5 * cm, 2.9 * cm, 5.4 * cm, CONTENT_W - 14.3 * cm], st, center_from=5))
    story.append(Paragraph("Table 5.1: Implemented SQLite star schema (schema.sql; 11 supporting indexes).", st["caption"]))
    story.append(Paragraph("Ten Analytical SQL Queries (`sql/queries.sql`)", st["h2"]))
    q_rows = [["#", "Query Title", "Rows", "Key Verified Result"]]
    q_notes = [
        "Mirae Asset Emerging Bluechip #1 (Rs. 49,046 cr); Kotak Emerging #2 (Rs. 47,469 cr)",
        "46,000 obs across 53 months; cross-scheme raw NAV avg caveat noted",
        "48 months; 12 baseline 2022 NULLs; SQL LAG(12) matches source (max diff 0.0)",
        "12 states; Punjab #1 value (Rs. 31.58 cr), Tamil Nadu #2 (Rs. 31.52 cr)",
        "14 funds &lt; 1% (8 Direct, 6 Regular); lowest Nippon Gilt (0.55%)",
        "9 periodic snapshots (2022-03..2025-12); Rs. 30.18L → Rs. 62.74L cr",
        "SBI Small Cap Regular #1 (23.39% snapshot 3Y return, alpha 1.23)",
        "Nippon, ICICI Pru, SBI lead count (5 each); Nippon leads tracked AUM (Rs. 154,328 cr)",
        "SIP 60.15% count / 6.17% value; Lumpsum 24.70% / 58.49%; Red. 15.15% / 35.34%",
        "Very High avg 3Y 21.69% (std 25%); Moderately High avg Sharpe 0.96",
    ]
    for i, item in enumerate(qres):
        q_rows.append([f"Q{i+1}", item["query"].split(": ", 1)[1][:38], str(item["row_count"]), q_notes[i]])
    story.append(_styled_table(q_rows, [0.9 * cm, 5.2 * cm, 1.1 * cm, CONTENT_W - 7.2 * cm], st, center_from=2))
    story.append(Paragraph("Table 5.2: All 10 SQL queries execute cleanly against database/bluestock_mf.db (tested in test_day2_pipeline.py).", st["caption"]))
    story.append(Spacer(1, 6))
    story.append(_callout(
        "<b>Audit Findings Carried Forward (Day 2 Independent Audit):</b> 0 FAILs, 4 PASS, 4 WARNINGs — "
        "(1) Live MFAPI NAVs are excluded from <code>fact_nav</code>; (2) <code>fact_aum</code> stores raw "
        "<code>fund_house</code> text without a <code>dim_fund_house</code> FK (10/10 match <code>dim_fund</code>); "
        "(3) Q2 raw cross-scheme average NAV mixes scales; (4) Q6 reports 9 periodic snapshots without inventing months.",
        st,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PAGES 8–12: EXPLORATORY DATA ANALYSIS (WITH GENUINE CHARTS!)
    # =========================================================================
    story.extend(_section_title("06", "Exploratory Data Analysis — NAV &amp; AUM Trends", st))
    story.append(Paragraph(
        "Across all 10 required Day 4 EDA sections, <b>17 publication-quality 300-DPI PNG charts</b> and <b>2 interactive "
        "Plotly charts</b> were generated in <code>notebooks/EDA_Analysis.ipynb</code> (26 cells, 0 errors). "
        "To avoid 40 overlapping lines, normalized NAV trends (<code>Base = 100</code> at 2022-01-03) are segmented into "
        "Large Cap Equity (14), Mid/Small/Other Equity (20), and Debt (6).",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "eda_charts" / "01_nav_trends_large_cap.png", CONTENT_W, 7.6 * cm))
    story.append(Paragraph("Figure 6.1: Normalized NAV trajectories for 14 Large Cap Equity schemes (2022–2026 YTD; 2023 &amp; 2024 shaded).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "02_nav_trends_mid_small_other.png", CONTENT_W, 7.6 * cm))
    story.append(Paragraph("Figure 6.2: Normalized NAV trajectories for 20 Mid Cap, Small Cap, Flexi Cap, Value, ELSS &amp; Index schemes.", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "04_annual_scheme_returns_by_year.png", CONTENT_W * 0.9, 6.4 * cm))
    story.append(Paragraph("Figure 6.3: Calendar-year return distribution across 40 funds (median: 2022 14.4%, 2023 14.5%, 2024 7.1%, 2025 15.8%).", st["caption"]))
    story.append(PageBreak())

    # Page 9: Debt NAV + AUM
    story.append(Paragraph("6.2 Debt NAV Stability &amp; Fund-House AUM Growth (2022–2025)", st["h2"]))
    story.append(Paragraph(
        "<b>SBI MF Rs. 12.50 Lakh Crore Claim — VERIFIED:</b> In <code>clean_aum_by_fund_house.csv</code>, SBI Mutual "
        "Fund reports <b>Rs. 12.50 lakh crore</b> (1,250,000 cr) on both <code>2025-03-31</code> and <code>2025-12-31</code>. "
        "Across all 10 tracked AMCs, total AUM rose <b>+103.04%</b> from Sep 2022 (Rs. 30.90L cr) to Dec 2025 (Rs. 62.74L cr), "
        "led in percentage growth by <b>Mirae Asset MF (+168.52%)</b>, Nippon India MF (+151.80%), and ICICI Pru MF (+120.08%).",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "eda_charts" / "03_nav_trends_debt.png", CONTENT_W, 7.0 * cm))
    story.append(Paragraph("Figure 6.4: Normalized NAV trajectories for 6 Debt schemes (full-period median return 30.3% vs Equity 111.1%).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "05_aum_grouped_bar_by_fund_house.png", CONTENT_W, 7.2 * cm))
    story.append(Paragraph("Figure 6.5: Grouped AUM bar chart by fund house using latest snapshot per calendar year (2022–2025).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "06_aum_top_amc_growth_pct.png", CONTENT_W * 0.88, 6.2 * cm))
    story.append(Paragraph("Figure 6.6: Cumulative AMC AUM percentage growth from Sep 2022 to Dec 2025.", st["caption"]))
    story.append(PageBreak())

    # Page 10: SIP, Folios & Category Heatmap
    story.append(Paragraph("6.3 Industry SIP Momentum, Folio Expansion &amp; Category Flows", st["h2"]))
    story.append(Paragraph(
        "<b>SIP Peak Claim — VERIFIED:</b> Monthly SIP inflows reached a unique all-time high of <b>Rs. 31,002 crore</b> "
        "in <code>2025-12</code> (+169.18% vs <code>2022-01</code> Rs. 11,517 cr), alongside <b>9.35 crore</b> active SIP accounts "
        "and <b>Rs. 15.90 lakh crore</b> SIP AUM. <b>Folio Endpoints — VERIFIED:</b> Total folios grew from <b>13.26 cr</b> "
        "(<code>2022-01</code>) to <b>26.12 cr</b> (<code>2025-12</code>, +96.98%), with Equity steady at <b>69.98%</b> share "
        "(minor non-monotonic dip of -0.06 cr in 2022-07 preserved unsmoothed).",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "eda_charts" / "07_monthly_sip_inflows_timeseries.png", CONTENT_W, 6.6 * cm))
    story.append(Paragraph("Figure 6.7: Monthly industry SIP inflows (Jan 2022 – Dec 2025) highlighting verified Rs. 31,002 cr peak.", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "15_industry_folio_growth.png", CONTENT_W, 6.8 * cm))
    story.append(Paragraph("Figure 6.8: Industry folio growth across Equity, Debt, Hybrid, and Others (21 milestone months).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "09_category_inflow_heatmap.png", CONTENT_W, 7.2 * cm))
    story.append(Paragraph("Figure 6.9: FY 2024–25 category net inflow heatmap (sequential YlGnBu scale; all 144 cells positive, Rs. 437–Rs. 41,952 cr).", st["caption"]))
    story.append(PageBreak())

    # Page 11: Demographics & Geography
    story.append(Paragraph("6.4 Investor Demographics &amp; Geographic Segmentation (Synthetic Sample)", st["h2"]))
    story.append(Paragraph(
        "Every <code>investor_id</code> maps uniquely to one <code>age_group</code>, <code>gender</code>, <code>state</code>, "
        "and <code>city_tier</code>. All demographic proportions are deduplicated to <b>n = 5,000 unique investors</b>. "
        "Working-age cohorts (<b>26–45</b>) represent <b>65.4%</b> of investors; Male (66.7%) and T30 (66.7%) dominate. "
        "State SIP totals span a narrow range (Rs. 1.64–Rs. 2.07 cr, CV = 7.12%), confirming synthetic uniform sampling.",
        st["body"],
    ))
    g1 = Table([
        [_img(ROOT / "reports" / "eda_charts" / "10_investor_age_distribution_pie.png", CONTENT_W * 0.48, 6.5 * cm),
         _img(ROOT / "reports" / "eda_charts" / "14_city_tier_distribution_pie.png", CONTENT_W * 0.48, 6.5 * cm)],
        [Paragraph("Figure 6.10: Unique investor age distribution (n=5,000).", st["caption"]),
         Paragraph("Figure 6.11: T30 vs B30 city-tier share (n=5,000).", st["caption"])],
    ], colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5])
    g1.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(g1)
    story.append(_img(ROOT / "reports" / "eda_charts" / "11_sip_amount_boxplot_by_age.png", CONTENT_W * 0.92, 6.3 * cm))
    story.append(Paragraph("Figure 6.12: SIP amount distribution by age group (n = 19,716 SIP transactions; median Rs. 5,139).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "13_sip_amount_by_state_barh.png", CONTENT_W * 0.92, 6.3 * cm))
    story.append(Paragraph("Figure 6.13: Total SIP value by state (Jan 2024 – May 2025; CV = 7.12% confirms synthetic uniformity).", st["caption"]))
    story.append(PageBreak())

    # Page 12: Correlation Matrix & Dual SIP/AUM
    story.append(Paragraph("6.5 Return Correlation Matrix &amp; Active SIP Scaling", st["h2"]))
    story.append(Paragraph(
        "Across 10 representative schemes over <b>1,149 aligned trading days</b>, off-diagonal Pearson correlations range "
        "from <b>-0.0715 to +0.0718</b> (median +0.0018). In real markets, Large Cap Indian equity funds typically show "
        "pairwise correlations above 0.85; near-zero values empirically confirm that capstone daily shocks were generated "
        "independently. Correlation never implies causation.",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "eda_charts" / "16_nav_return_correlation_heatmap.png", CONTENT_W * 0.88, 10.6 * cm))
    story.append(Paragraph("Figure 6.14: Pearson correlation matrix of daily returns across 10 representative schemes (n = 1,149 days).", st["caption"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "08_sip_accounts_and_aum_dual.png", CONTENT_W * 0.92, 6.5 * cm))
    story.append(Paragraph("Figure 6.15: Active SIP accounts (4.91 → 9.35 cr) and SIP AUM (Rs. 4.80L → Rs. 15.90L cr) dual-axis trend.", st["caption"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGES 13–15: PERFORMANCE ANALYTICS & REVISED SCORECARD
    # =========================================================================
    story.extend(_section_title("07", "Mutual Fund Performance Analytics", st))
    story.append(Paragraph(
        "Performance metrics were computed strictly from capstone SQLite <code>fact_nav</code> (40 schemes, 1,149 daily "
        "returns each, 2022-01-03 to 2026-05-29; zero imputed values; live MFAPI excluded). Risk-free rate is "
        "<b>6.5% annual</b> converted via compound daily equivalent <code>(1.065)^(1/252) - 1 = 0.00025003</code>. "
        "Because available history spans ~4.40 years (1,607 days &lt; 1,826 days), <b>5-year CAGR is N/A for all 40 funds</b> "
        "(zero extrapolation).",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "daily_return_distribution.png", CONTENT_W, 6.4 * cm))
    story.append(Paragraph("Figure 7.1: Pooled daily return histogram (45,960 obs; 9 days |r| &gt; 5%) and annualised volatility across 40 schemes.", st["caption"]))
    story.append(Paragraph("7.1 Alpha/Beta OLS Diagnostics &amp; Why Alpha Was Excluded", st["h2"]))
    story.append(_callout(
        "<b>Critical Statistical Finding:</b> OLS regression (<code>scipy.stats.linregress</code>, n = 1,149) of capstone "
        "fund returns against <b>synthetic PRI-scale <code>NIFTY100</code></b> produced Beta in <b>[-0.0670, +0.1035]</b> "
        "(median -0.0001), maximum <b>R² = 0.002793</b>, and <b>0 / 40 significant regressions (p &lt; 0.05)</b>. "
        "Consequently, annualised Alpha merely reflects raw mean return rather than manager skill. All regression outputs "
        "are retained in <code>alpha_beta.csv</code>, while Alpha is <b>excluded from the revised composite scorecard</b>.",
        st,
    ))
    story.append(Spacer(1, 8))
    story.append(_img(ROOT / "reports" / "benchmark_comparison.png", CONTENT_W, 8.2 * cm))
    story.append(Paragraph("Figure 7.2: Normalized 3Y growth (Base = 100) of original top-5 scored funds vs. synthetic PRI-scale NIFTY 50 &amp; NIFTY 100 (TE: 19.0%–23.3%).", st["caption"]))
    story.append(PageBreak())

    # Page 14: Revised Scorecard Table (Top 15 + methodology)
    story.append(Paragraph("7.2 Revised Composite Fund Scorecard (Alpha Excluded)", st["h2"]))
    story.append(Paragraph(
        "Renormalised weights (average-tie percentile ranking; original 30/25/20/15/10 scorecard preserved separately "
        "in <code>fund_scorecard.csv</code> and <code>reports/archive_day3_original/</code>): "
        "<b>37.50%</b> 3Y CAGR + <b>31.25%</b> Sharpe + <b>18.75%</b> Expense Ratio (inverse) + <b>12.50%</b> Max Drawdown (inverse). "
        "All 40/40 schemes are eligible; <code>cagr_5yr</code> remains N/A.",
        st["body"],
    ))
    sc_rows = [["Rev. #", "Orig. #", "Code", "Scheme Name", "Plan", "3Y CAGR", "Sharpe", "Exp. %", "Max DD", "Rev. Score"]]
    for _, r in sc_rev.head(15).iterrows():
        sc_rows.append([
            int(r["revised_score_rank"]), int(r["score_rank"]), r["amfi_code"], r["scheme_name"][:34], r["plan"],
            f"{r['cagr_3yr']*100:.2f}%", f"{r['sharpe_ratio']:.2f}", f"{r['expense_ratio_pct']:.2f}%",
            f"{r['max_drawdown']*100:.2f}%", f"<b>{r['revised_composite_score']:.2f}</b>",
        ])
    story.append(_styled_table(sc_rows, [1.0 * cm, 1.0 * cm, 1.3 * cm, 5.2 * cm, 1.2 * cm, 1.6 * cm, 1.3 * cm, 1.3 * cm, 1.5 * cm, CONTENT_W - 15.4 * cm], st, center_from=4))
    story.append(Paragraph("Table 7.1: Top 15 schemes on the revised Day 3 scorecard (fund_scorecard_revised.csv; synthetic capstone data).", st["caption"]))
    story.append(Paragraph("7.3 Ranking Shifts: Original vs. Revised Scorecard", st["h2"]))
    story.append(Paragraph(
        "Removing statistically insignificant Alpha shifted ranks for <b>26 / 40 schemes</b> (max <code>|score_delta| = 8.16</code> pts):",
        st["body"],
    ))
    mov_rows = [["Direction", "Code", "Scheme Name", "Orig → Rev", "Score Δ", "Old Alpha Pct", "Driver"]]
    for d_lbl, code in [
        ("Riser", "120507"), ("Riser", "119552"), ("Riser", "120504"),
        ("Faller", "119598"), ("Faller", "149324"), ("Faller", "120505"),
    ]:
        row = comp[comp["amfi_code"] == code].iloc[0]
        drv = "Removed low-Alpha drag; low fee/DD" if d_lbl == "Riser" else "Removed noisy high-Alpha bonus"
        mov_rows.append([
            d_lbl, code, row["scheme_name"][:32], f"#{int(row['original_rank'])} → #{int(row['revised_rank'])}",
            f"{row['score_delta']:+.2f}", f"{row['pct_alpha']:.1f}", drv,
        ])
    story.append(_styled_table(mov_rows, [1.7 * cm, 1.3 * cm, 4.7 * cm, 1.8 * cm, 1.4 * cm, 1.8 * cm, CONTENT_W - 12.7 * cm], st, center_from=3))
    story.append(Paragraph("Table 7.2: Largest rank movements after excluding Alpha (reports/scorecard_comparison.csv).", st["caption"]))
    story.append(Paragraph("7.4 Worst Drawdowns &amp; Recovery Status", st["h2"]))
    dd_rows = [["Code", "Scheme Name", "Max DD", "Peak Date", "Trough Date", "Recovery Date", "Status"]]
    for _, r in dd.head(6).iterrows():
        dd_rows.append([
            r["amfi_code"], r["scheme_name"][:34], f"{r['max_drawdown']*100:.2f}%",
            r["peak_date"], r["trough_date"], str(r["recovery_date"]) if pd.notna(r["recovery_date"]) else "—", r["recovery_status"],
        ])
    story.append(_styled_table(dd_rows, [1.3 * cm, 5.2 * cm, 1.6 * cm, 2.0 * cm, 2.0 * cm, 2.1 * cm, CONTENT_W - 14.2 * cm], st, center_from=2))
    story.append(Paragraph("Table 7.3: Worst 6 drawdowns (36 recovered, 4 not recovered across 40 schemes as of 2026-05-29).", st["caption"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGES 15–16: INTERACTIVE DASHBOARD (D5)
    # =========================================================================
    story.extend(_section_title("08", "Interactive Four-Page Dashboard (D5)", st))
    story.append(Paragraph(
        "Because <b>Power BI Desktop (<code>.pbix</code>) is Windows-only</b> and unavailable on MacBook Air M4, "
        "<b>no fake <code>.pbix</code> was fabricated</b>. Instead, a production-grade interactive <b>Streamlit + Plotly</b> "
        "dashboard (<code>dashboard/app.py</code>) was built with <b>10 working slicers</b>, interactive hover tooltips, "
        "cross-filtering, and a dedicated <b>NAV Detail drill-through</b> page — backed by a shared read-only loader "
        "(<code>dashboard/data_loader.py</code>) and exported to <code>reports/Dashboard.pdf</code>.",
        st["body"],
    ))
    story.append(_img(ROOT / "reports" / "dashboard_page_1_industry_overview.png", CONTENT_W, 8.8 * cm))
    story.append(Paragraph("Figure 8.1: Dashboard Page 1 — Industry Overview (slicers: Years, Fund House; Top-10 AMC totals distinguished from PDF full-industry prose).", st["caption"]))
    story.append(_img(ROOT / "reports" / "dashboard_page_2_fund_performance.png", CONTENT_W, 8.8 * cm))
    story.append(Paragraph("Figure 8.2: Dashboard Page 2 — Fund Performance (revised scorecard, risk-return bubble scatter, synthetic PRI-scale benchmark &amp; drill-through).", st["caption"]))
    story.append(PageBreak())

    story.append(Paragraph("8.2 Investor Analytics &amp; SIP / Market Trends Pages", st["h2"]))
    story.append(_img(ROOT / "reports" / "dashboard_page_3_investor_analytics.png", CONTENT_W, 8.8 * cm))
    story.append(Paragraph("Figure 8.3: Dashboard Page 3 — Investor Analytics (slicers: State, Age Group, City Tier; unique-investor deduplication enforced).", st["caption"]))
    story.append(_img(ROOT / "reports" / "dashboard_page_4_sip_market_trends.png", CONTENT_W, 8.8 * cm))
    story.append(Paragraph("Figure 8.4: Dashboard Page 4 — SIP &amp; Market Trends (slicers: Years, FY25 Categories; dual-axis SIP vs synthetic PRI-scale NIFTY 50; no causation implied).", st["caption"]))
    story.append(_callout(
        "<b>Platform Disclosure (D5 Status: PARTIAL / WARNING):</b> Native Power BI <code>dashboard/bluestock_mf_dashboard.pbix</code> "
        "remains <b>outstanding</b> for Windows Power BI Desktop assembly using the complete star-schema specification "
        "in <code>docs/dashboard_data_model.md</code>. Do not represent the Streamlit app as a native Power BI deliverable.",
        st,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PAGES 17–19: ADVANCED ANALYTICS (D6)
    # =========================================================================
    story.extend(_section_title("09", "Advanced Analytics (D6)", st))
    story.append(Paragraph("9.1 Historical Simulation VaR &amp; CVaR (95% &amp; 99%)", st["h2"]))
    story.append(Paragraph(
        "Computed independently per scheme on <b>1,149 observed daily returns</b> (min threshold 250; 40/40 eligible; "
        "live MFAPI excluded) using linear quantile convention (<code>np.quantile(r, 1 - conf, method='linear')</code>) "
        "and expressed as <b>positive loss percentages</b>. Tail ordering invariants (<code>CVaR99 ≥ VaR99 ≥ VaR95</code>, "
        "<code>CVaR95 ≥ VaR95</code>) pass 100% in unit tests.",
        st["body"],
    ))
    vc_rows = [["Code", "Scheme Name", "Sub-Category", "VaR 95%", "CVaR 95%", "VaR 99%", "CVaR 99%", "Ann. Vol"]]
    for _, r in pd.concat([vc.head(4), vc.sort_values("cvar_99_pct").head(3)]).iterrows():
        vc_rows.append([
            r["amfi_code"], r["scheme_name"][:32], r["sub_category"],
            f"{r['var_95_pct']:.2f}%", f"{r['cvar_95_pct']:.2f}%", f"{r['var_99_pct']:.2f}%",
            f"{r['cvar_99_pct']:.2f}%", f"{r['ann_volatility_pct']:.2f}%",
        ])
    story.append(_styled_table(vc_rows, [1.3 * cm, 4.9 * cm, 2.2 * cm, 1.5 * cm, 1.6 * cm, 1.5 * cm, 1.6 * cm, CONTENT_W - 14.6 * cm], st, center_from=3))
    story.append(Paragraph("Table 9.1: Highest tail-risk Small Cap funds vs. lowest tail-risk Liquid Debt funds (data/processed/var_cvar_results.csv).", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "var_cvar_comparison_top15.png", CONTENT_W, 8.6 * cm))
    story.append(Paragraph("Figure 9.1: Daily historical VaR &amp; CVaR comparison (95% and 99%) for the 15 highest-tail-risk schemes.", st["caption"]))
    story.append(PageBreak())

    # Page 18: Cohort Analysis
    story.append(Paragraph("9.2 Investor Cohort &amp; Cross-Sectional Segmentation", st["h2"]))
    story.append(Paragraph(
        "<b>Left-Censoring Limitation:</b> Source transactions (<code>2024-01-01</code> to <code>2025-05-30</code>) contain "
        "no true <code>acquisition_date</code>. Therefore, cross-sectional segmentation by age group, city tier, state, "
        "and gender is primary, and <code>first_observed_month</code> is explicitly flagged as left-censored "
        "(<b>1,577 / 5,000 investors</b> appear in 2024-01). <b>KYC Warning:</b> Transaction-level KYC verified share is "
        "<b>92.0%</b>, while investor-level <code>max(is_kyc_verified)</code> reads <b>98.8%–99.8%</b> because synthetic "
        "rows independently toggle KYC status within the same <code>investor_id</code>.",
        st["body"],
    ))
    c_age = coh[coh["segment_type"].isin(["age_group", "city_tier"])]
    c_rows = [["Type", "Segment", "Investors", "Tx/Inv", "SIP Part. %", "Avg SIP", "Med. SIP", "KYC Inv %"]]
    for _, r in c_age.iterrows():
        c_rows.append([
            r["segment_type"], r["segment_value"], f"{int(r['unique_investors']):,}", f"{r['tx_per_investor']:.2f}",
            f"{r['sip_participation_pct']:.1f}%", f"Rs. {r['avg_sip_amount_inr']:,.0f}", f"Rs. {r['median_sip_amount_inr']:,.0f}", f"{r['kyc_verified_investor_pct']:.1f}%",
        ])
    story.append(_styled_table(c_rows, [1.8 * cm, 1.5 * cm, 1.6 * cm, 1.3 * cm, 1.8 * cm, 2.0 * cm, 2.0 * cm, CONTENT_W - 12.0 * cm], st, center_from=2))
    story.append(Paragraph("Table 9.2: Investor-level &amp; transaction-level cohort metrics (data/processed/investor_cohort_summary.csv).", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "cohort_age_tier_summary.png", CONTENT_W, 6.8 * cm))
    story.append(Paragraph("Figure 9.2: SIP participation rate by age group and SIP ticket size by city tier (synthetic 5,000-investor sample).", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "cohort_monthly_activity.png", CONTENT_W, 6.5 * cm))
    story.append(Paragraph("Figure 9.3: Monthly active unique investors and transaction mix (Jan 2024 – May 2025).", st["caption"]))
    story.append(PageBreak())

    # Page 19: Recommendation Engine
    story.append(Paragraph("9.3 Rule-Based Mutual Fund Recommendation Engine", st["h2"]))
    story.append(Paragraph(
        "Transparent, educational scoring model built on <code>fund_scorecard_revised.csv</code> (<b>Alpha strictly excluded</b>) "
        "plus historical VaR/CVaR (<code>var_cvar_results.csv</code>). Schemes are normalized via average-tie percentile rank "
        "strictly inside identical <b><code>(category, plan)</code> peer groups</b> (<code>Equity | Regular</code>: 26, "
        "<code>Equity | Direct</code>: 8, <code>Debt | Regular</code>: 6; 0 <code>Debt | Direct</code> funds in source).",
        st["body"],
    ))
    w_rows = [
        ["Metric", "Direction", "Conservative", "Balanced", "Growth-oriented"],
        ["3-Year CAGR", "Higher better", "10%", "25%", "35%"],
        ["Sharpe Ratio", "Higher better", "15%", "25%", "25%"],
        ["Annualised Volatility", "Lower better", "20%", "10%", "8%"],
        ["Max Drawdown |mag|", "Lower better", "15%", "10%", "10%"],
        ["Daily VaR 95%", "Lower better", "10%", "5%", "4%"],
        ["Daily CVaR 95%", "Lower better", "15%", "10%", "8%"],
        ["Expense Ratio %", "Lower better", "15%", "15%", "10%"],
        ["Total Weight", "—", "100%", "100%", "100%"],
    ]
    story.append(_styled_table(w_rows, [4.2 * cm, 2.8 * cm, 2.6 * cm, 2.6 * cm, CONTENT_W - 12.2 * cm], st, center_from=2))
    story.append(Paragraph("Table 9.3: Recommendation profile weights (sum = 100%; Alpha excluded from every profile).", st["caption"]))
    story.append(Spacer(1, 6))
    rec_top = recs[recs["profile_rank"] == 1].sort_values(["profile", "peer_group"])
    rt_rows = [["Profile", "Peer Group", "Code", "#1 Scheme Name", "Score", "Explanation Excerpt"]]
    for _, r in rec_top.iterrows():
        rt_rows.append([
            r["profile"], r["peer_group"], r["amfi_code"], r["scheme_name"][:32],
            f"<b>{r['composite_score']:.2f}</b>", r["explanation"].split("Alpha")[0][:62],
        ])
    story.append(_styled_table(rt_rows, [2.2 * cm, 2.5 * cm, 1.3 * cm, 4.3 * cm, 1.3 * cm, CONTENT_W - 11.6 * cm], st, center_from=4))
    story.append(Paragraph("Table 9.4: #1 ranked scheme per profile &amp; peer group (data/processed/fund_recommendations.csv; 120 rows total).", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "risk_return_cvar_scatter.png", CONTENT_W * 0.9, 7.6 * cm))
    story.append(Paragraph("Figure 9.4: 3-year CAGR vs. historical CVaR 95% (size = annualised volatility) across all 40 schemes.", st["caption"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 20: KEY BUSINESS INSIGHTS
    # =========================================================================
    story.extend(_section_title("10", "Key Business Insights Across D1–D6", st))
    insights = [
        ("1. Structural Retailisation (Industry Macro)", "Monthly SIP inflows surged +169.18% (Rs. 11,517 cr → Rs. 31,002 cr), active SIP accounts jumped +90.43% (4.91 → 9.35 cr), and total folios rose +96.98% (13.26 → 26.12 cr), anchored by a steady ~70% Equity folio share."),
        ("2. Broad-Based AMC Expansion", "Top-10 AMC AUM more than doubled (+103.04%, Rs. 30.90L → Rs. 62.74L cr) between Sep 2022 and Dec 2025. SBI MF leads scale (Rs. 12.50L cr), while Mirae Asset MF (+168.52%) and Nippon India MF (+151.80%) led growth."),
        ("3. Direct Plans Reward Cost-Conscious Investors", "When noisy Alpha is removed, ICICI Pru Bluechip Direct (0.80% expense ratio) jumped 3 places (#5 → #2) on the revised scorecard, and SBI Bluechip Direct (0.66%) ranked #1 for Conservative Equity | Direct investors."),
        ("4. Tail Risk Scales Sharply by Category", "Small Cap funds carry ~70× higher daily 99% CVaR (3.98%–4.24%) than Liquid Debt funds (0.06%), underscoring why risk-profile-aligned peer grouping is essential before comparing returns."),
        ("5. Recurring SIP vs. Lumpsum Capital Dynamics", "In the 5,000-investor transaction sample, SIP accounts for 60.15% of transactions yet only 6.17% of rupee volume (avg Rs. 11,018), whereas Lumpsum drives 58.49% of value (avg Rs. 254,456)."),
        ("6. Data Provenance Prevents Misleading Conclusions", "Independent audits prevented three major analytical errors: (a) 6 wrong legacy MFAPI codes, (b) trusting statistically insignificant Alpha (max R² = 0.0028), and (c) conflating 10-AMC AUM (Rs. 62.74L cr) with full-industry AUM (Rs. 81L cr)."),
    ]
    for title, desc in insights:
        story.append(Paragraph(f"<b>{title}</b>", st["h2"]))
        story.append(Paragraph(desc, st["body"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 21: LIMITATIONS & RISK DISCLOSURES
    # =========================================================================
    story.extend(_section_title("11", "Limitations &amp; Risk Disclosures", st))
    lim_rows = [
        ["Category", "Specific Limitation", "Impact &amp; Mitigation"],
        ["Synthetic NAV Data", "02_nav_history.csv uses anchored/simulated daily shocks.", "Do not treat computed CAGRs/Sharpe as live track records; live MFAPI kept separate."],
        ["Synthetic Benchmarks", "NIFTY50/NIFTY100 are unlabelled PRI-scale synthetic series (not official NSE TRI).", "0/40 regressions significant (max R² = 0.0028); Alpha excluded from revised score &amp; recommender."],
        ["No 5-Year CAGR", "History spans ~4.40 yrs (1,607 days &lt; 1,826 days).", "Recorded honestly as N/A for all 40 funds (zero extrapolation)."],
        ["Irregular AUM Dates", "03_aum_by_fund_house.csv contains 9 periodic snapshots, not 48 months.", "Reported verbatim without interpolating missing months."],
        ["Left-Censored Cohorts", "No true acquisition_date; 1,577/5,000 investors appear in Jan 2024.", "Framed as cross-sectional segmentation + observed window proxy."],
        ["Synthetic KYC &amp; Geography", "KYC toggles per tx (92% tx vs 99% inv); state SIP CV = 7.12%.", "Reported both granularities; warned against real demographic inference."],
        ["Holdings Concentration", "Single-stock weight reaches 38.18% (vs SEBI 10% norm).", "Labelled educational simulated snapshot (34 Equity funds only)."],
        ["Historical VaR Tail", "Only ~12 daily observations drive 99% CVaR (1,149 days).", "Flagged sampling noise; recommend parametric/stress tests in production."],
        ["Recommender Scope", "No Debt | Direct schemes; rule-based, no tax/goal inputs.", "Explicitly educational; not personalised investment advice."],
        ["Native Power BI PBIX", "macOS M4 cannot run Power BI Desktop.", "Interactive Streamlit + PDF delivered; .pbix remains outstanding on Windows."],
    ]
    story.append(_styled_table(lim_rows, [3.1 * cm, 6.2 * cm, CONTENT_W - 9.3 * cm], st, center_from=99))
    story.append(Spacer(1, 12))
    story.append(_callout(
        "<b>Regulatory &amp; Financial Disclaimer:</b> Mutual fund investments are subject to market risks. "
        "This capstone project is prepared solely for educational demonstration during the Bluestock Fintech "
        "Data Analyst Internship and does <b>not</b> constitute investment, tax, or financial advice.",
        st,
    ))
    story.append(PageBreak())

    # =========================================================================
    # PAGE 22: CONCLUSION & FUTURE SCOPE
    # =========================================================================
    story.extend(_section_title("12", "Conclusion &amp; Future Scope", st))
    story.append(Paragraph("12.1 What Was Achieved", st["h2"]))
    story.append(Paragraph(
        "This capstone delivered a complete, rigorously audited, end-to-end Mutual Fund Analytics Platform spanning "
        "<b>data ingestion, live REST API validation, deterministic cleaning, SQLite star-schema warehousing, SQL analytics, "
        "exploratory data analysis, risk-adjusted performance measurement, interactive dashboarding, tail-risk VaR/CVaR "
        "modelling, investor segmentation, and peer-grouped fund recommendations</b> — backed by <b>37 automated unit "
        "and integration tests (100% passing)</b>.",
        st["body"],
    ))
    story.append(Paragraph("12.2 Skills Demonstrated", st["h2"]))
    for s in [
        "<b>Data Engineering:</b> Defensive REST API integration, retry/schema/ISIN validation, idempotent SQLite loading, foreign-key enforcement, SHA-256 audit archiving.",
        "<b>SQL &amp; Data Modelling:</b> Star-schema grain design, window functions (<code>LAG</code>), multi-table reconciliation, non-duplicative aggregation.",
        "<b>Quantitative Analytics:</b> Daily returns, compound Rf conversion, Sharpe, Sortino, OLS regression diagnostics, max drawdown/recovery, historical VaR/CVaR.",
        "<b>BI &amp; Storytelling:</b> 17 high-DPI EDA charts, interactive Plotly/Streamlit 4-page (+ drill-through) dashboard, executive PDF &amp; slide deck.",
        "<b>Analytical Integrity:</b> Catching legacy API mismatches, excluding statistically insignificant Alpha, documenting left-censoring and platform limits transparently.",
    ]:
        story.append(Paragraph(f"• {s}", st["bullet"]))
    story.append(Paragraph("12.3 Recommended Future Enhancements", st["h2"]))
    for f in [
        "Build the native Windows Power BI <code>dashboard/bluestock_mf_dashboard.pbix</code> from <code>docs/dashboard_data_model.md</code>.",
        "Replace synthetic capstone NAVs and benchmarks with official NSE Indices TRI exports and complete AMFI NAVAll histories.",
        "Add true CRM/RTA <code>account_opened_date</code> fields to enable genuine retention cohort triangles.",
        "Extend recommendation engine with tax-adjusted post-exit-load returns, <code>Debt | Direct</code> schemes, and goal-based horizon rules.",
        "Optional bonus extensions (deferred): weekday automated MFAPI ETL (B1), Monte Carlo 5Y projections (B3), Markowitz Frontier on live data (B4).",
    ]:
        story.append(Paragraph(f"• {f}", st["bullet"]))
    story.append(PageBreak())

    # =========================================================================
    # PAGES 23–25: APPENDIX (FOLDER TREE, FORMULAS, TESTS, REFERENCES)
    # =========================================================================
    story.extend(_section_title("13", "Appendix — Architecture, Formulas &amp; Testing", st))
    story.append(Paragraph("13.1 Repository Structure", st["h2"]))
    tree = (
        "bluestock-data-analytics/\n"
        "├── data/raw/                      # 10 original CSVs + live_nav/ (6 verified) + audit archive\n"
        "├── data/processed/                # 10 cleaned CSVs + var_cvar, cohorts, recommendations\n"
        "├── database/                      # schema.sql + bluestock_mf.db (7 tables, 0 FK violations)\n"
        "├── sql/queries.sql                # 10 verified analytical SQL queries\n"
        "├── src/                           # ingestion, live_nav_fetch, cleaning, loader, analytics, eda, risk, cohort, rec\n"
        "├── dashboard/                     # app.py (Streamlit), data_loader.py, export_static_pages.py\n"
        "├── notebooks/                     # 01_day1, Performance_Analytics, EDA_Analysis, 05_, 06_, 07_\n"
        "├── tests/                         # 37 automated unit &amp; integration tests (100% passing)\n"
        "├── docs/                          # data_dictionary.md, dashboard_data_model.md\n"
        "└── reports/                       # Final_Report.pdf, Presentation.pptx, Dashboard.pdf, PNGs, audits"
    )
    story.append(Paragraph(tree.replace("\n", "<br/>").replace(" ", "&nbsp;"), st["mono"]))
    story.append(Paragraph("13.2 Key Mathematical Formulas", st["h2"]))
    form_rows = [
        ["Metric", "Formula / Convention"],
        ["Daily Simple Return", "r_t = (NAV_t / NAV_{t-1}) - 1   (observed rows only; nav &gt; 0, is_imputed = 0)"],
        ["CAGR", "(NAV_end / NAV_start) ^ (365.25 / elapsed_days) - 1   (N/A if insufficient history)"],
        ["Daily Risk-Free Rate", "rf_daily = (1 + 0.065) ^ (1 / 252) - 1  ≈  0.00025003"],
        ["Sharpe Ratio", "mean(r_t - rf_daily) / std(r_t, ddof=1) × sqrt(252)"],
        ["Sortino Ratio", "mean(r_t - rf_daily) / sqrt(mean(r_neg^2)) × sqrt(252)"],
        ["OLS Alpha / Beta", "linregress(r_benchmark, r_fund); Beta = slope; Ann. Alpha = intercept × 252"],
        ["Max Drawdown", "min(NAV_t / cummax(NAV_t) - 1)"],
        ["Tracking Error", "std(r_fund - r_benchmark, ddof=1) × sqrt(252)"],
        ["Historical VaR / CVaR", "q = quantile(r, 1 - conf, 'linear'); VaR = -q×100; CVaR = -mean(r[r≤q])×100"],
        ["Revised Scorecard", "37.5% CAGR_3Y + 31.25% Sharpe + 18.75% inv(ER) + 12.5% inv(|MaxDD|)"],
    ]
    story.append(_styled_table(form_rows, [4.2 * cm, CONTENT_W - 4.2 * cm], st, center_from=99))
    story.append(Paragraph("13.3 Automated Test Suite Summary (37 / 37 Passed in 0.245s)", st["h2"]))
    t_rows = [
        ["Test File", "Tests", "Coverage"],
        ["tests/test_live_nav_fetch.py", "11", "6 valid mappings, identity/AMC/plan/option/ISIN rejection, HTTP/timeout/schema, no-save-on-fail"],
        ["tests/test_day2_pipeline.py", "8", "ISO dates, Axis 2013-04-07 zero exclusion, dups, tx/KYC enums, ER check, DB recon, FK check, 10 SQL"],
        ["tests/test_day3_analytics.py", "11", "Returns, CAGR, Rf, Sharpe, Sortino, OLS, DD, TE, original &amp; revised weights/ties/Alpha independence"],
        ["tests/test_day6_advanced_analytics.py", "7", "VaR/CVaR tail ordering, NaN safety, 5k/32.7k cohort reconciliation, recommender weights &amp; peer groups"],
    ]
    story.append(_styled_table(t_rows, [5.6 * cm, 1.3 * cm, CONTENT_W - 6.9 * cm], st, center_from=1))
    story.append(PageBreak())

    # Page 24: Technology Stack & Full Dataset Notes
    story.append(Paragraph("13.4 Technology Stack &amp; Versions", st["h2"]))
    stk_rows = [
        ["Layer", "Tools / Libraries"],
        ["Language", "Python 3.13.7 (system) &amp; Anaconda Python 3.13"],
        ["Data Processing", "pandas (2.3.3 / 3.0.1), numpy (2.3.x)"],
        ["Database / ORM", "SQLite 3.51.0, SQLAlchemy 2.0.43"],
        ["Statistics &amp; Risk", "scipy (1.16.3 / 1.17.1) — linregress, empirical quantiles"],
        ["Visualisation", "matplotlib (3.10.x), seaborn 0.13.2, plotly 6.3.0"],
        ["Dashboard", "Streamlit 1.51.0 (interactive fallback; native Power BI .pbix outstanding)"],
        ["Reporting", "ReportLab (Final_Report.pdf), python-pptx (Presentation.pptx), Pillow 12.0.0 (Dashboard.pdf)"],
        ["Notebooks &amp; Testing", "Jupyter / nbconvert 7.16.6, Python unittest"],
        ["Version Control", "Git (local commits only; unpushed pending final review)"],
    ]
    story.append(_styled_table(stk_rows, [4.2 * cm, CONTENT_W - 4.2 * cm], st, center_from=99))
    story.append(Paragraph("13.5 Complete Visual Asset Gallery — Supplementary Charts", st["h2"]))
    story.append(_img(ROOT / "reports" / "eda_charts" / "12_investor_gender_distribution.png", CONTENT_W * 0.46, 5.4 * cm))
    story.append(Paragraph("Figure A.1: Gender distribution across 5,000 unique synthetic investors (Male 66.7%, Female 33.3%).", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "var_cvar_by_subcategory.png", CONTENT_W * 0.92, 6.4 * cm))
    story.append(Paragraph("Figure A.2: Average historical VaR 95% and CVaR 95% by fund sub-category.", st["caption"]))
    story.append(_img(ROOT / "reports" / "advanced_analytics" / "cohort_state_kyc_overview.png", CONTENT_W * 0.92, 6.4 * cm))
    story.append(Paragraph("Figure A.3: State-level transaction value and investor KYC % (synthetic 5,000-investor sample).", st["caption"]))
    story.append(PageBreak())

    # Page 25: References & Source Attribution
    story.append(Paragraph("13.6 Complete 40-Scheme Revised Scorecard Reference", st["h2"]))
    full_rows = [["#", "Code", "Scheme Name", "Cat.", "Plan", "3Y CAGR", "Sharpe", "VaR95", "Rev. Score"]]
    vc_map = vc.set_index("amfi_code")["var_95_pct"].to_dict()
    for _, r in sc_rev.iterrows():
        full_rows.append([
            int(r["revised_score_rank"]), r["amfi_code"], r["scheme_name"][:34], r["category"][:2], r["plan"][:3],
            f"{r['cagr_3yr']*100:.1f}%", f"{r['sharpe_ratio']:.2f}", f"{vc_map.get(r['amfi_code'], float('nan')):.2f}%",
            f"{r['revised_composite_score']:.2f}",
        ])
    story.append(_styled_table(full_rows, [0.8 * cm, 1.3 * cm, 6.1 * cm, 1.0 * cm, 1.1 * cm, 1.7 * cm, 1.4 * cm, 1.4 * cm, CONTENT_W - 14.8 * cm], st, center_from=3))
    story.append(Paragraph("Table A.1: Complete 40-scheme revised scorecard + daily VaR 95% reference (synthetic capstone data).", st["caption"]))
    story.append(PageBreak())

    # Page 26: References & Attribution
    story.append(Paragraph("13.7 References &amp; Source Attribution", st["h2"]))
    refs = [
        "AMFI India — Public Mutual Fund Industry Data, NAVs, Monthly SIP Notes &amp; Quarterly AUM: https://www.amfiindia.com",
        "MFAPI.in — Public JSON REST API for Indian Mutual Fund Historical NAVs: https://api.mfapi.in/mf/{scheme_code} &amp; /mf/search",
        "NSE India / Nifty Indices — Official Benchmark &amp; Total Return Index Methodology: https://www.niftyindices.com",
        "BSE India — Historical Index Data Reference: https://www.bseindia.com",
        "External Scheme Verification Sources (see reports/mfapi_search_evidence.json): hdfcfund.com (119018 / INF179K01YV8), sbimf.com (103504 / INF200K01180), icicipruamc.com (108466 / INF109K01BL4), mfnav.in / valueresearchonline.com (106235 / INF204K01562), morningstar.in / dezerv.in (112277 / INF846K01164), kotakmf.com / advisorkhoj.com (114458 / INF174K01153).",
        "Bluestock Fintech Capstone Project Specification — 10 provided educational CSV datasets (87,533 core rows).",
        "Project Audit Trail: reports/mfapi_scheme_correction_report.md, reports/day2_independent_audit.md, reports/day3_performance_analytics_report.md, reports/day4_independent_audit.md, reports/dashboard_implementation_report.md, reports/day6_completion_report.md.",
    ]
    for ref in refs:
        story.append(Paragraph(f"• {ref}", st["bullet"]))
    story.append(Spacer(1, 14))
    story.append(_callout(
        "<b>End of Report — Bluestock Fintech Data Analyst Capstone</b><br/>"
        "Prepared by Paarth Rana • 31 December 2026 • All metrics reproduced directly from verified repository outputs.",
        st,
    ))

    # Build PDF with cover + content templates
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=1.55 * cm,
        bottomMargin=1.5 * cm,
        title="Bluestock Fintech Mutual Fund Analytics Capstone — Final Report",
        author="Paarth Rana",
    )
    cover_frame = Frame(MARGIN, MARGIN, CONTENT_W, PAGE_H - 2 * MARGIN, id="cover")
    content_frame = Frame(MARGIN, 1.45 * cm, CONTENT_W, PAGE_H - 2.9 * cm, id="content")
    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[cover_frame], onPage=_cover_bg),
        PageTemplate(id="Content", frames=[content_frame], onPage=_content_hf),
    ])
    doc.build(story)
    LOGGER.info("Built %s (%d bytes)", out_path, out_path.stat().st_size)
    return out_path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    p = build_final_report()
    print("OK:", p, f"({p.stat().st_size:,} bytes)")
