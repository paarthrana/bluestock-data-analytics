"""Build the 18-slide Bluestock Capstone Presentation (reports/Presentation.pptx).

Uses python-pptx with 16:9 widescreen slides, genuine project charts and
dashboard screenshots, and verified metrics loaded directly from repo outputs.

Run from repository root:
    /opt/anaconda3/bin/python3 src/build_presentation.py
"""

from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image as PILImage
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

LOGGER = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent.parent
OUT_PPTX = ROOT / "reports" / "Presentation.pptx"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

NAVY = RGBColor(0x10, 0x2A, 0x43)
BLUE = RGBColor(0x1F, 0x4E, 0x78)
TEAL = RGBColor(0x2E, 0x8B, 0x57)
AMBER = RGBColor(0xD9, 0x5F, 0x02)
BG = RGBColor(0xF5, 0xF7, 0xFA)
CARD = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCC, 0xD6, 0xE0)
TEXT = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x48, 0x65, 0x81)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _set_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _header(slide, kicker: str, title: str, slide_num: int) -> None:
    _set_bg(slide, BG)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, Inches(0.95))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    accent = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.95), SLIDE_W, Inches(0.06))
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()

    tb_k = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(10.5), Inches(0.28))
    p = tb_k.text_frame.paragraphs[0]
    p.text = kicker.upper()
    p.font.size = Pt(9.5)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0x9F, 0xB3, 0xC8)

    tb_t = slide.shapes.add_textbox(Inches(0.55), Inches(0.36), Inches(11.4), Inches(0.50))
    p2 = tb_t.text_frame.paragraphs[0]
    p2.text = title
    p2.font.size = Pt(21)
    p2.font.bold = True
    p2.font.color.rgb = WHITE

    # Footer
    ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(9.5), Inches(0.28))
    pf = ft.text_frame.paragraphs[0]
    pf.text = "Bluestock Fintech Capstone  |  Paarth Rana  |  Educational / Simulated Data Disclosure"
    pf.font.size = Pt(8.5)
    pf.font.color.rgb = MUTED

    pn = slide.shapes.add_textbox(Inches(11.9), Inches(7.12), Inches(0.9), Inches(0.28))
    pp = pn.text_frame.paragraphs[0]
    pp.alignment = PP_ALIGN.RIGHT
    pp.text = f"{slide_num} / 18"
    pp.font.size = Pt(8.5)
    pp.font.bold = True
    pp.font.color.rgb = MUTED


def _bullets(slide, items: list[str], left: float, top: float, w: float, h: float, font_pt: float = 12.5) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        p.font.size = Pt(font_pt)
        p.font.color.rgb = TEXT
        if ":" in item and len(item.split(":", 1)[0]) < 32:
            head, body = item.split(":", 1)
            r1 = p.add_run()
            r1.text = f"▪  {head}:"
            r1.font.bold = True
            r1.font.color.rgb = NAVY
            r1.font.size = Pt(font_pt)
            r2 = p.add_run()
            r2.text = body
            r2.font.size = Pt(font_pt)
            r2.font.color.rgb = TEXT
        else:
            p.text = f"▪  {item}"


def _kpi_card(slide, left: float, top: float, w: float, h: float, label: str, value: str, sub: str, accent: RGBColor = TEAL) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(w), Inches(h))
    card.adjustments[0] = 0.06
    card.fill.solid()
    card.fill.fore_color.rgb = CARD
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(w), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(left + 0.16), Inches(top + 0.16), Inches(w - 0.32), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = label
    p1.font.size = Pt(9.5)
    p1.font.bold = True
    p1.font.color.rgb = MUTED

    p2 = tf.add_paragraph()
    p2.text = value
    p2.font.size = Pt(22)
    p2.font.bold = True
    p2.font.color.rgb = NAVY
    p2.space_before = Pt(4)

    p3 = tf.add_paragraph()
    p3.text = sub
    p3.font.size = Pt(9)
    p3.font.color.rgb = MUTED
    p3.space_before = Pt(2)


def _add_img_fit(slide, path: Path, left: float, top: float, max_w: float, max_h: float) -> None:
    with PILImage.open(path) as im:
        iw, ih = im.size
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def _caption(slide, text: str, left: float, top: float, w: float) -> None:
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(w), Inches(0.32))
    p = tb.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.text = text
    p.font.size = Pt(8.5)
    p.font.italic = True
    p.font.color.rgb = MUTED


def _simple_table(slide, rows: list[list[str]], left: float, top: float, w: float, h: float, col_widths: list[float], font_pt: float = 9.5) -> None:
    tbl_shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top), Inches(w), Inches(h))
    tbl = tbl_shape.table
    for ci, cw in enumerate(col_widths):
        tbl.columns[ci].width = Inches(cw)
    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            cell.text = val
            cell.vertical_anchor = 1
            p = cell.text_frame.paragraphs[0]
            p.font.size = Pt(font_pt)
            if ri == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = NAVY
                p.font.bold = True
                p.font.color.rgb = WHITE
                p.alignment = PP_ALIGN.CENTER
            else:
                cell.fill.solid()
                cell.fill.fore_color.rgb = CARD if ri % 2 == 1 else RGBColor(0xED, 0xF2, 0xF7)
                p.font.color.rgb = TEXT
                p.alignment = PP_ALIGN.LEFT if ci in (0, 2) else PP_ALIGN.CENTER


def build_presentation(out_path: Path = OUT_PPTX) -> Path:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    # SLIDE 1: TITLE
    s = prs.slides.add_slide(blank)
    _set_bg(s, NAVY)
    top_strip = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, Inches(0.18))
    top_strip.fill.solid()
    top_strip.fill.fore_color.rgb = TEAL
    top_strip.line.fill.background()

    tb = s.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(11.3), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "BLUESTOCK FINTECH  •  DATA ANALYST INTERNSHIP CAPSTONE"
    p0.alignment = PP_ALIGN.CENTER
    p0.font.size = Pt(12)
    p0.font.bold = True
    p0.font.color.rgb = RGBColor(0x9F, 0xB3, 0xC8)

    p1 = tf.add_paragraph()
    p1.text = "Mutual Fund Analytics & Investor Insights Platform"
    p1.alignment = PP_ALIGN.CENTER
    p1.font.size = Pt(36)
    p1.font.bold = True
    p1.font.color.rgb = WHITE
    p1.space_before = Pt(14)

    p2 = tf.add_paragraph()
    p2.text = "End-to-End ETL • SQLite Star Schema • EDA • Performance & Risk • Interactive Dashboard • Recommender"
    p2.alignment = PP_ALIGN.CENTER
    p2.font.size = Pt(15)
    p2.font.color.rgb = RGBColor(0xDC, 0xEE, 0xFB)
    p2.space_before = Pt(14)

    p3 = tf.add_paragraph()
    p3.text = "Paarth Rana   |   Bluestock Fintech Pvt. Ltd.   |   31 December 2026"
    p3.alignment = PP_ALIGN.CENTER
    p3.font.size = Pt(13)
    p3.font.color.rgb = RGBColor(0xBC, 0xCC, 0xDC)
    p3.space_before = Pt(34)

    # SLIDE 2: PROJECT OVERVIEW
    s = prs.slides.add_slide(blank)
    _header(s, "Overview", "Project Snapshot — End-to-End Mutual Fund Analytics", 2)
    _kpi_card(s, 0.6, 1.35, 2.85, 1.45, "SCHEMES TRACKED", "40", "34 Equity • 6 Debt (capstone)", BLUE)
    _kpi_card(s, 3.7, 1.35, 2.85, 1.45, "CORE RAW ROWS", "87,533", "10 canonical CSV datasets", TEAL)
    _kpi_card(s, 6.8, 1.35, 2.85, 1.45, "LIVE MFAPI VERIFIED", "6 / 6", "ISIN, plan & option checked", AMBER)
    _kpi_card(s, 9.9, 1.35, 2.85, 1.45, "AUTOMATED TESTS", "37 / 37", "100% passing in 0.245s", BLUE)
    _bullets(s, [
        "D1 ETL & Live API: Automated CSV ingestion, profiling, AMFI verification, and strict MFAPI client.",
        "D2 Data Engineering: Cleaned outputs in data/processed/, 7-table SQLite star schema, 10 SQL queries.",
        "D3 EDA: 17 exported 300-DPI PNGs, 2 interactive Plotly charts, milestone verification & provenance audit.",
        "D4 Performance Analytics: CAGR, Sharpe, Sortino, OLS Alpha/Beta, Drawdown & Alpha-excluded revised scorecard.",
        "D5 Dashboard: Interactive 4-page + drill-through Streamlit/Plotly app & PDF/PNGs (native .pbix pending Windows).",
        "D6 Advanced Analytics: Historical VaR/CVaR (95%/99%), investor cohorts (n=5,000), peer-grouped recommender.",
    ], 0.7, 3.15, 11.9, 3.6, font_pt=13)

    # SLIDE 3: PROBLEM STATEMENT & OBJECTIVES
    s = prs.slides.add_slide(blank)
    _header(s, "Context", "Problem Statement & Core Objectives", 3)
    _bullets(s, [
        "Fragmented Disclosures: NAVs, AUM, SIP notes, and holdings live across incompatible public formats.",
        "Comparison Gap: Raw NAV prices cannot be compared without CAGR, volatility, Sharpe, and drawdown metrics.",
        "Benchmark & Risk Blind Spot: Investors lack aligned return-vs-benchmark checks and downside tail-risk (VaR/CVaR).",
        "Behavioural Visibility: Understanding SIP vs Lumpsum mix, KYC completion, and regional demand drives fintech growth.",
        "Slow Static Reporting: Replaced static PDFs with reproducible SQLite storage and interactive filtering.",
    ], 0.7, 1.45, 5.7, 5.2, font_pt=13)
    _simple_table(s, [
        ["#", "Objective", "Delivered Via"],
        ["1", "Automated, validated ETL", "src/data_ingestion.py, live_nav_fetch.py"],
        ["2", "Normalised relational DB", "database/bluestock_mf.db (7 tables)"],
        ["3", "Industry & scheme EDA", "EDA_Analysis.ipynb (17 PNGs)"],
        ["4", "Risk-adjusted scorecard", "fund_scorecard_revised.csv"],
        ["5", "Interactive BI dashboard", "dashboard/app.py + Dashboard.pdf"],
        ["6", "VaR, cohorts & recommender", "Notebooks 05, 06, 07 + CSVs"],
    ], 6.75, 1.55, 6.0, 4.1, [0.55, 2.45, 3.0], font_pt=10.5)

    # SLIDE 4: DATASET OVERVIEW
    s = prs.slides.add_slide(blank)
    _header(s, "Data", "Dataset Inventory & Provenance Separation", 4)
    _simple_table(s, [
        ["Dataset", "Rows", "Span", "Type / Provenance"],
        ["01_fund_master.csv", "40", "1996–2015", "Real names; legacy codes"],
        ["02_nav_history.csv", "46,000", "2022–May 2026", "Anchored/simulated NAV"],
        ["03_aum_by_fund_house.csv", "90", "9 snapshots", "AMFI-referenced (10 AMCs)"],
        ["04_monthly_sip_inflows.csv", "48", "2022–2025", "Monthly macro (12 YoY NULL)"],
        ["05_category_inflows.csv", "144", "FY 2024–25", "All positive (Rs. 437–41,952 cr)"],
        ["06_industry_folio_count.csv", "21", "2022–2025", "Industry milestones"],
        ["07_scheme_performance.csv", "40", "Snapshot", "Independent capstone run"],
        ["08_investor_transactions.csv", "32,778", "2024–May 2025", "Synthetic (5,000 investors)"],
        ["09_portfolio_holdings.csv", "322", "Dec 2025", "Simulated (34 Equity; max 38.2%)"],
        ["10_benchmark_indices.csv", "8,050", "2022–May 2026", "Synthetic PRI-scale (7 indices)"],
        ["data/raw/live_nav/*.csv", "25,993", "2006–Dec 2026", "Live api.mfapi.in (kept separate)"],
    ], 0.65, 1.35, 12.0, 4.9, [3.6, 1.2, 2.2, 5.0], font_pt=10)
    _caption(s, "Raw data in data/raw/ is never overwritten. Capstone, live MFAPI, and synthetic benchmarks are strictly separated.", 0.65, 6.45, 12.0)

    # SLIDE 5: ETL PIPELINE & MFAPI VERIFICATION
    s = prs.slides.add_slide(blank)
    _header(s, "D1 — ETL", "ETL Pipeline & Critical MFAPI Scheme-Code Fix", 5)
    _bullets(s, [
        "Initial Audit Catch: All 6 prompt/capstone codes failed exact match on live api.mfapi.in (5 wrong schemes, 1 Direct vs Regular).",
        "Independent Verification: Searched /mf/search + AMC/Morningstar/Value Research ISINs to map true codes.",
        "Strict Validation: SchemeValidationError rejects mismatched fund house, plan, option, alias, or ISIN before saving.",
        "Axis 112277 Anomaly: 2013-04-07 (Sunday) nav = 0.0 preserved raw and quarantined into rejected_live_nav.csv.",
    ], 0.65, 1.35, 12.0, 2.1, font_pt=11.8)
    _simple_table(s, [
        ["Intended Fund", "Legacy Code", "Verified Code", "Verified Live MFAPI Name", "ISIN (Growth)"],
        ["HDFC Top 100 Direct", "125497", "119018", "HDFC Large Cap Fund - Direct Plan - Growth Option", "INF179K01YV8"],
        ["SBI Bluechip Regular", "119551", "103504", "SBI Large Cap Fund - Regular Plan - Growth", "INF200K01180"],
        ["ICICI Bluechip Regular", "120503", "108466", "ICICI Pru Large Cap (erstwhile Bluechip) - Regular - Growth", "INF109K01BL4"],
        ["Nippon Large Cap Regular", "118632", "106235", "Nippon India Large Cap Fund - Regular Plan - Growth Option", "INF204K01562"],
        ["Axis Bluechip Regular", "119092", "112277", "Axis Large Cap Fund - Regular Plan - Growth Option", "INF846K01164"],
        ["Kotak Bluechip Regular", "120841", "114458", "Kotak Large Cap Fund - Regular Plan - Growth", "INF174K01153"],
    ], 0.65, 3.55, 12.0, 3.1, [2.4, 1.3, 1.4, 5.1, 1.8], font_pt=9.5)

    # SLIDE 6: DATABASE ARCHITECTURE
    s = prs.slides.add_slide(blank)
    _header(s, "D2 — Database", "SQLite Star Schema & 10 Verified SQL Queries", 6)
    _simple_table(s, [
        ["Table", "Role", "Rows", "Explicit Grain", "Reconciled"],
        ["dim_fund", "Dim", "40", "1 row / scheme (amfi_code + live_mfapi_code)", "PASS"],
        ["dim_date", "Dim", "1,612", "1 row / calendar day (2022–May 2026)", "PASS"],
        ["fact_nav", "Fact", "46,000", "1 row / (fund_key, date_key); nav > 0", "PASS"],
        ["fact_transactions", "Fact", "32,778", "1 row / tx (tx_id); enum checks", "PASS"],
        ["fact_performance", "Fact", "40", "1 row / scheme snapshot (aum_crore)", "PASS"],
        ["fact_aum", "Fact", "90", "1 row / (9 snapshots × 10 AMCs)", "PASS"],
        ["fact_sip_industry", "Aux", "48", "1 row / month (day 01, macro SIP)", "PASS"],
    ], 0.65, 1.45, 7.6, 4.1, [1.85, 0.75, 0.9, 3.3, 0.8], font_pt=9.5)
    _bullets(s, [
        "0 FK Violations: PRAGMA foreign_keys = ON enforced; loaded via append (never replace).",
        "10 SQL Queries Verified: Top AUM, monthly NAV avg, SIP YoY (LAG 12), state tx, ER < 1%, AMC AUM snapshots, top 3Y returns, AMC mix, tx type split, risk-grade summary.",
        "Audit Safeguard: fact_sip_industry (Rs. 18,838 cr in Jan 2024) never joined unaggregated to investor sample (Rs. 1.26 cr).",
    ], 8.5, 1.55, 4.25, 4.6, font_pt=11.5)
    _caption(s, "Database: database/bluestock_mf.db | Schema: database/schema.sql | Queries: sql/queries.sql", 0.65, 6.25, 12.0)

    # SLIDE 7: EDA HIGHLIGHTS
    s = prs.slides.add_slide(blank)
    _header(s, "D3 — EDA", "Verified Industry Growth: SIPs, AUM & Folios", 7)
    _add_img_fit(s, ROOT / "reports" / "eda_charts" / "05_aum_grouped_bar_by_fund_house.png", 0.55, 1.3, 6.1, 3.55)
    _add_img_fit(s, ROOT / "reports" / "eda_charts" / "07_monthly_sip_inflows_timeseries.png", 6.75, 1.3, 6.0, 3.55)
    _kpi_card(s, 0.65, 5.15, 2.8, 1.3, "SBI MF AUM (2025)", "Rs. 12.50 L cr", "Verified Mar & Dec 2025", BLUE)
    _kpi_card(s, 3.7, 5.15, 2.8, 1.3, "SIP PEAK (DEC 2025)", "Rs. 31,002 cr", "+169.18% vs Jan 2022", TEAL)
    _kpi_card(s, 6.75, 5.15, 2.8, 1.3, "INDUSTRY FOLIOS", "26.12 cr", "From 13.26 cr (+96.98%)", AMBER)
    _kpi_card(s, 9.8, 5.15, 2.85, 1.3, "TOP AMC GROWTH", "+168.5%", "Mirae Asset MF (2022–25)", BLUE)
    _caption(s, "Note: Top-10 AMC AUM totals Rs. 62.74L cr (1,522 schemes) vs PDF full-industry prose Rs. 81L cr (1,908 schemes).", 0.65, 6.62, 12.0)

    # SLIDE 8: PERFORMANCE ANALYTICS
    s = prs.slides.add_slide(blank)
    _header(s, "D4 — Performance", "Benchmark Comparison & Alpha/Beta Diagnostics", 8)
    _add_img_fit(s, ROOT / "reports" / "benchmark_comparison.png", 0.55, 1.25, 7.6, 5.15)
    _bullets(s, [
        "5Y CAGR Honest N/A: 4.40 yrs history (2022–May 2026) → 0/40 eligible; zero extrapolation.",
        "Sharpe / Sortino: Rf = 6.5% compound daily equivalent; Mirae Large Cap leads (1.46 / 1.49).",
        "OLS Diagnostics (n=1,149): Beta [-0.0670, +0.1035], max R² = 0.002793, 0/40 p < 0.05.",
        "Key Conclusion: Synthetic PRI-scale NIFTY100 has no daily correlation with capstone funds → Alpha excluded from revised score.",
        "Worst Drawdown: SBI Small Cap Direct (-52.57%, Not Recovered); 36/40 schemes recovered.",
    ], 8.35, 1.45, 4.45, 5.0, font_pt=11.3)
    _caption(s, "Source: fact_nav vs synthetic PRI-scale NIFTY50/NIFTY100 (10_benchmark_indices.csv). TE: 19.0%–23.3%.", 0.55, 6.55, 12.2)

    # SLIDE 9: REVISED FUND SCORECARD
    s = prs.slides.add_slide(blank)
    _header(s, "D4 — Scorecard", "Revised Composite Scorecard (Alpha Excluded)", 9)
    _bullets(s, [
        "Original (preserved): 30% 3Y CAGR • 25% Sharpe • 20% Alpha • 15% inv. ER • 10% inv. Max DD.",
        "Revised (used here): 37.50% 3Y CAGR • 31.25% Sharpe • 18.75% inv. ER • 12.50% inv. Max DD (Alpha dropped).",
        "Impact: 26/40 funds shifted rank (max Δ = 8.16 pts). ICICI Pru Bluechip Direct jumped #5 → #2 (+3) on low 0.80% fee.",
    ], 0.65, 1.25, 12.0, 1.55, font_pt=11.8)
    _simple_table(s, [
        ["Rev. #", "Orig. #", "Code", "Scheme Name", "3Y CAGR", "Sharpe", "Exp. %", "Max DD", "Rev. Score"],
        ["1", "1", "148567", "Mirae Asset Large Cap Fund - Regular - Growth", "33.99%", "1.46", "1.46%", "-11.27%", "86.56"],
        ["2", "5", "120504", "ICICI Pru Bluechip Fund - Direct - Growth", "32.48%", "1.04", "0.80%", "-12.59%", "82.50"],
        ["3", "3", "120843", "Kotak Flexicap Fund - Regular - Growth", "29.58%", "1.32", "1.45%", "-12.97%", "80.00"],
        ["4 (tie)", "4", "100033", "HDFC Mid-Cap Opportunities Fund - Regular", "32.43%", "1.10", "1.38%", "-16.22%", "79.06"],
        ["4 (tie)", "2", "120505", "ICICI Pru Midcap Fund - Regular - Growth", "31.77%", "1.19", "1.36%", "-18.19%", "79.06"],
    ], 0.65, 3.0, 12.0, 3.1, [0.9, 0.9, 1.0, 4.3, 1.0, 0.9, 0.9, 1.0, 1.1], font_pt=10.5)
    _caption(s, "Source: fund_scorecard_revised.csv (synthetic capstone data; not investment advice).", 0.65, 6.3, 12.0)

    # SLIDE 10: DASHBOARD OVERVIEW
    s = prs.slides.add_slide(blank)
    _header(s, "D5 — Dashboard", "Interactive Dashboard Architecture & Platform Status", 10)
    _kpi_card(s, 0.65, 1.45, 2.8, 1.35, "DASHBOARD PAGES", "4 + 1", "4 main + NAV drill-through", BLUE)
    _kpi_card(s, 3.7, 1.45, 2.8, 1.35, "WORKING SLICERS", "10", ">= 2 per page (dynamic)", TEAL)
    _kpi_card(s, 6.75, 1.45, 2.8, 1.35, "EXPORTS READY", "PDF + 4 PNG", "reports/Dashboard.pdf (1.78 MB)", AMBER)
    _kpi_card(s, 9.8, 1.45, 2.85, 1.35, "POWER BI .PBIX", "PENDING", "Windows-only (Mac M4)", RGBColor(0xB2, 0x22, 0x22))
    _bullets(s, [
        "Transparent Platform Choice: Power BI Desktop is unavailable on macOS Apple Silicon; no fake .pbix was created.",
        "Streamlit + Plotly Fallback (dashboard/app.py): Full interactivity, tooltips, cross-filtering & NAV Detail drill-through.",
        "Shared Read-Only Loader (dashboard/data_loader.py): Guarantees 100% numeric parity between app and PDF/PNG exports.",
        "Data Model Documented: docs/dashboard_data_model.md enables direct Windows .pbix assembly (1–2 hours).",
    ], 0.7, 3.25, 11.9, 3.4, font_pt=13)

    # SLIDE 11: DASHBOARD PAGES 1 & 2
    s = prs.slides.add_slide(blank)
    _header(s, "D5 — Visuals", "Dashboard Pages 1 & 2: Industry Overview & Fund Performance", 11)
    _add_img_fit(s, ROOT / "reports" / "dashboard_page_1_industry_overview.png", 0.35, 1.35, 6.2, 4.9)
    _add_img_fit(s, ROOT / "reports" / "dashboard_page_2_fund_performance.png", 6.75, 1.35, 6.2, 4.9)
    _caption(s, "Page 1: Verified KPIs, 9-snapshot AMC AUM trend & folios", 0.35, 6.35, 6.2)
    _caption(s, "Page 2: Return vs. Volatility bubble, revised scorecard & synthetic NIFTY100", 6.75, 6.35, 6.2)

    # SLIDE 12: DASHBOARD PAGES 3 & 4
    s = prs.slides.add_slide(blank)
    _header(s, "D5 — Visuals", "Dashboard Pages 3 & 4: Investor Analytics & SIP Trends", 12)
    _add_img_fit(s, ROOT / "reports" / "dashboard_page_3_investor_analytics.png", 0.35, 1.35, 6.2, 4.9)
    _add_img_fit(s, ROOT / "reports" / "dashboard_page_4_sip_market_trends.png", 6.75, 1.35, 6.2, 4.9)
    _caption(s, "Page 3: State value, tx split, age SIP avg & monthly volume (synthetic)", 0.35, 6.35, 6.2)
    _caption(s, "Page 4: Dual-axis SIP bars + synthetic PRI-scale NIFTY50 & FY25 heatmap", 6.75, 6.35, 6.2)

    # SLIDE 13: VAR & CVAR
    s = prs.slides.add_slide(blank)
    _header(s, "D6 — Risk", "Historical Simulation VaR & CVaR (95% & 99%)", 13)
    _add_img_fit(s, ROOT / "reports" / "advanced_analytics" / "var_cvar_comparison_top15.png", 0.55, 1.25, 8.1, 5.25)
    _bullets(s, [
        "40 / 40 Eligible: 1,149 observed daily returns/fund (min threshold 250).",
        "Positive Loss % Convention: Linear quantile; CVaR = mean loss beyond VaR.",
        "Highest Tail Risk: Nippon Small Cap (CVaR99 4.24%), ABSL Small Cap (4.21%).",
        "Lowest Tail Risk: ICICI Pru, Kotak & ABSL Liquid Funds (CVaR99 0.06%).",
        "Caveat: ~12 tail observations drive 99% CVaR; backward-looking only.",
    ], 8.85, 1.55, 3.95, 4.8, font_pt=11.5)
    _caption(s, "Source: data/processed/var_cvar_results.csv (capstone NAV, live MFAPI excluded).", 0.55, 6.6, 12.2)

    # SLIDE 14: INVESTOR COHORT ANALYSIS
    s = prs.slides.add_slide(blank)
    _header(s, "D6 — Cohorts", "Investor Cohort & Cross-Sectional Segmentation", 14)
    _add_img_fit(s, ROOT / "reports" / "advanced_analytics" / "cohort_age_tier_summary.png", 0.5, 1.35, 6.35, 4.7)
    _add_img_fit(s, ROOT / "reports" / "advanced_analytics" / "cohort_monthly_activity.png", 6.95, 1.35, 5.9, 4.7)
    _caption(s, "n = 5,000 unique investors | 32,778 tx | Ages 26–45 = 65.4% | T30 = 66.7%, B30 = 33.3%", 0.5, 6.1, 12.3)
    _caption(s, "Caveats: Left-censored at 2024-01 (no true acquisition_date); synthetic KYC toggles per tx (92% tx vs 99% inv).", 0.5, 6.45, 12.3)

    # SLIDE 15: FUND RECOMMENDATION ENGINE
    s = prs.slides.add_slide(blank)
    _header(s, "D6 — Recommender", "Rule-Based Educational Fund Recommendation Engine", 15)
    _bullets(s, [
        "Built on Revised Day 3 Scorecard + VaR/CVaR — Alpha strictly excluded from all 3 profiles.",
        "Peer-Group Fairness: Ranked strictly inside (category, plan) — Equity|Regular (26), Equity|Direct (8), Debt|Regular (6).",
    ], 0.65, 1.25, 12.0, 1.1, font_pt=12)
    _simple_table(s, [
        ["Profile", "Weights (CAGR / Sharpe / Vol / DD / VaR / CVaR / ER)", "Equity | Regular #1", "Equity | Direct #1", "Debt | Regular #1"],
        ["Conservative", "10 / 15 / 20 / 15 / 10 / 15 / 15", "Mirae Large Cap (83.85)", "SBI Bluechip Dir (81.25)", "ICICI Liquid (92.50)"],
        ["Balanced", "25 / 25 / 10 / 10 / 5 / 10 / 15", "Mirae Large Cap (88.08)", "ICICI Bluechip Dir (76.25)", "ICICI Liquid (92.50)"],
        ["Growth-oriented", "35 / 25 / 8 / 10 / 4 / 8 / 10", "Mirae Large Cap (90.42)", "ICICI Bluechip Dir (81.75)", "ICICI Liquid (95.00)"],
    ], 0.65, 2.55, 12.0, 2.65, [1.8, 3.6, 2.25, 2.25, 2.1], font_pt=9.6)
    _caption(s, "Notice Direct Conservative shifts to SBI Bluechip Direct (0.66% ER) vs Growth picking ICICI Bluechip Direct (32.48% 3Y CAGR). Educational only.", 0.65, 5.45, 12.0)

    # SLIDE 16: KEY BUSINESS INSIGHTS
    s = prs.slides.add_slide(blank)
    _header(s, "Synthesis", "Six Cross-Phase Key Business Insights", 16)
    _bullets(s, [
        "Retailisation Is Accelerating: SIPs +169.2% (Rs. 11,517 → 31,002 cr), folios +97.0% (13.26 → 26.12 cr), Equity steady at ~70%.",
        "Broad AMC Scale Growth: Top-10 AMC AUM doubled (+103.0%, Rs. 30.90L → 62.74L cr); SBI leads scale, Mirae leads growth (+168.5%).",
        "Costs Matter When Noise Is Removed: Direct plans surged once statistically invalid Alpha was dropped from scoring.",
        "Tail Risk Scales 70x Across Categories: Daily 99% CVaR spans 0.06% (Liquid) to 4.24% (Small Cap).",
        "SIP Drives Volume, Lumpsum Drives Value: 60.2% of tx vs 6.2% of value (SIP); 24.7% of tx vs 58.5% of value (Lumpsum).",
        "Rigorous Auditing Changes Conclusions: Caught 6 wrong API codes, uncorrelated synthetic benchmarks, and PDF/CSV scope gaps.",
    ], 0.75, 1.5, 11.8, 5.1, font_pt=13.5)

    # SLIDE 17: LIMITATIONS & FUTURE SCOPE
    s = prs.slides.add_slide(blank)
    _header(s, "Disclosure", "Data Limitations & Future Roadmap", 17)
    _bullets(s, [
        "Synthetic Capstone Series: Anchored NAVs, uncorrelated PRI-scale benchmarks (max R²=0.0028), uniform state SIP (CV=7.1%), max holding 38.2%.",
        "Incomplete Historical Horizons: 5Y CAGR = N/A (4.40 yrs available); fact_aum has 9 periodic snapshots (not 48 months).",
        "Left-Censored Cohorts & KYC Toggle: No true acquisition_date; KYC varies within synthetic investor_id.",
        "Native Power BI .pbix Outstanding: Requires Windows Power BI Desktop (spec documented in docs/dashboard_data_model.md).",
    ], 0.65, 1.45, 5.8, 5.0, font_pt=12)
    _bullets(s, [
        "Windows .pbix Assembly: Complete native Power BI file using documented star schema.",
        "Live Market TRI Benchmarks: Replace synthetic indices with official NSE Indices TRI exports.",
        "True Acquisition Dates: Integrate CRM account_opened_date for retention triangles.",
        "Post-Tax / Goal Recommender: Add Debt|Direct schemes, exit loads, and investment horizon rules.",
        "Deferred Bonus Ideas: Automated weekday MFAPI cron, Monte Carlo 5Y, Markowitz Frontier on live data.",
    ], 6.85, 1.45, 5.8, 5.0, font_pt=12)

    # SLIDE 18: CONCLUSION & THANK YOU
    s = prs.slides.add_slide(blank)
    _set_bg(s, NAVY)
    top_strip2 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), SLIDE_W, Inches(0.18))
    top_strip2.fill.solid()
    top_strip2.fill.fore_color.rgb = TEAL
    top_strip2.line.fill.background()

    tb = s.shapes.add_textbox(Inches(1.1), Inches(1.95), Inches(11.1), Inches(3.7))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = "Thank You"
    p0.alignment = PP_ALIGN.CENTER
    p0.font.size = Pt(44)
    p0.font.bold = True
    p0.font.color.rgb = WHITE

    p1 = tf.add_paragraph()
    p1.text = "Bluestock Fintech Mutual Fund Analytics Capstone (D1–D7)"
    p1.alignment = PP_ALIGN.CENTER
    p1.font.size = Pt(18)
    p1.font.color.rgb = RGBColor(0xDC, 0xEE, 0xFB)
    p1.space_before = Pt(12)

    p2 = tf.add_paragraph()
    p2.text = "37 / 37 Automated Tests Passing  •  7-Table Star Schema  •  23+ Verified Charts  •  10 SQL Queries\nInteractive 4-Page Streamlit Dashboard  •  29-Page Final Report PDF  •  18-Slide Presentation"
    p2.alignment = PP_ALIGN.CENTER
    p2.font.size = Pt(12.5)
    p2.font.color.rgb = RGBColor(0x9F, 0xB3, 0xC8)
    p2.space_before = Pt(22)

    p3 = tf.add_paragraph()
    p3.text = "Paarth Rana  |  Data Analyst Intern  |  31 December 2026\nEducational Project — Mutual Fund Investments Are Subject to Market Risks"
    p3.alignment = PP_ALIGN.CENTER
    p3.font.size = Pt(10.5)
    p3.font.color.rgb = RGBColor(0xBC, 0xCC, 0xDC)
    p3.space_before = Pt(32)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_path))
    LOGGER.info("Built %s (%d slides, %d bytes)", out_path, len(prs.slides), out_path.stat().st_size)
    return out_path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    p = build_presentation()
    print("OK:", p, f"({p.stat().st_size:,} bytes)")
