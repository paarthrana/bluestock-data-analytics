-- =============================================================================
-- Bluestock Fintech Mutual Fund Analytics Platform
-- Day 2 Analytical SQL Queries (sql/queries.sql)
-- Target database: database/bluestock_mf.db (SQLite 3.x)
--
-- Note: Each query is separated by a semicolon and tagged "-- Q{n}: <Title>"
-- so tests/scripts can parse, execute, and verify all 10 queries reliably.
-- =============================================================================

-- Q1: Top 5 Funds by AUM
-- Business interpretation: Identifies the largest schemes by Assets Under
-- Management (in Rs. crore) from fact_performance to highlight flagship funds
-- driving retail and institutional capital concentration.
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    f.plan,
    p.aum_crore,
    p.expense_ratio_pct,
    p.return_3yr_pct
FROM fact_performance AS p
INNER JOIN dim_fund AS f
    ON p.fund_key = f.fund_key
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2: Average NAV per Month
-- Business interpretation: Tracks the monthly average NAV across all 40 active
-- schemes (Jan 2022 - May 2026) alongside observation counts and min/max NAV
-- bounds. Because schemes trade on different price scales (e.g., Liquid vs
-- Equity), also review scheme-level trends before comparing absolute NAV levels.
SELECT
    d.year_month,
    COUNT(*) AS nav_observations,
    COUNT(DISTINCT n.fund_key) AS scheme_count,
    ROUND(AVG(n.nav), 2) AS avg_nav_across_schemes,
    ROUND(MIN(n.nav), 2) AS min_nav,
    ROUND(MAX(n.nav), 2) AS max_nav,
    SUM(n.is_imputed) AS imputed_rows
FROM fact_nav AS n
INNER JOIN dim_date AS d
    ON n.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month ASC;

-- Q3: SIP Year-over-Year Growth
-- Business interpretation: Measures structural retail SIP adoption growth by
-- comparing each month's total industry SIP inflow (Rs. crore) against the
-- same month 12 months earlier. Baseline 2022-01..2022-12 values are NULL
-- because prior-year 2021 observations are outside the source dataset.
SELECT
    s.month,
    s.sip_inflow_crore,
    LAG(s.sip_inflow_crore, 12) OVER (ORDER BY s.month) AS prev_year_sip_inflow_crore,
    s.yoy_growth_pct AS source_yoy_growth_pct,
    ROUND(
        (s.sip_inflow_crore - LAG(s.sip_inflow_crore, 12) OVER (ORDER BY s.month)) * 100.0
        / LAG(s.sip_inflow_crore, 12) OVER (ORDER BY s.month),
        2
    ) AS sql_computed_yoy_growth_pct,
    s.active_sip_accounts_crore,
    s.sip_aum_lakh_crore
FROM fact_sip_industry AS s
ORDER BY s.month ASC;

-- Q4: Transactions Grouped by State
-- Business interpretation: Ranks Indian states by total investor transaction
-- volume and rupee value (2024-01-01 to 2025-05-30) to support regional
-- distribution targeting and T30 vs B30 penetration strategies.
SELECT
    t.state,
    COUNT(*) AS total_transactions,
    COUNT(DISTINCT t.investor_id) AS unique_investors,
    ROUND(SUM(t.amount_inr), 2) AS total_amount_inr,
    ROUND(AVG(t.amount_inr), 2) AS avg_ticket_inr,
    ROUND(SUM(CASE WHEN t.city_tier = 'T30' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS t30_tx_pct,
    ROUND(SUM(CASE WHEN t.kyc_status = 'Verified' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS kyc_verified_pct
FROM fact_transactions AS t
GROUP BY t.state
ORDER BY total_amount_inr DESC;

-- Q5: Funds with Expense Ratio Below 1%
-- Business interpretation: Highlights cost-efficient schemes (expense ratio <
-- 1.00% p.a.), typically Direct plans, Debt/Liquid funds, and Index products,
-- enabling fee-conscious fund screening.
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    f.plan,
    f.expense_ratio_pct,
    p.aum_crore,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM dim_fund AS f
INNER JOIN fact_performance AS p
    ON f.fund_key = p.fund_key
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC, p.aum_crore DESC;

-- Q6: Monthly AUM Trends (Periodic Fund-House Snapshots + Industry Caveat)
-- Business interpretation: Aggregates total AUM across the 10 tracked AMCs by
-- reporting month. IMPORTANT DATA LIMITATION: 03_aum_by_fund_house.csv contains
-- 9 periodic snapshots (semi-annual in 2022-2023 plus select quarters in
-- 2024-2025), NOT all 48 consecutive months. Do not interpolate missing months.
SELECT
    d.year_month,
    d.date AS snapshot_date,
    COUNT(DISTINCT a.fund_house) AS amc_count,
    ROUND(SUM(a.aum_lakh_crore), 2) AS total_aum_lakh_crore,
    ROUND(SUM(a.aum_crore), 2) AS total_aum_crore,
    SUM(a.num_schemes) AS total_schemes_reported
FROM fact_aum AS a
INNER JOIN dim_date AS d
    ON a.date_key = d.date_key
GROUP BY d.year_month, d.date
ORDER BY d.date ASC;

-- Q7: Top 10 Funds by 3-Year Return (with Alpha & Risk-Adjusted Metrics)
-- Business interpretation: Identifies the strongest 3-year performers alongside
-- benchmark-relative Alpha and Sharpe ratio to distinguish skill-driven
-- outperformance from high-volatility bets.
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    p.return_3yr_pct,
    p.benchmark_3yr_pct,
    p.alpha,
    p.sharpe_ratio,
    p.max_drawdown_pct
FROM fact_performance AS p
INNER JOIN dim_fund AS f
    ON p.fund_key = f.fund_key
ORDER BY p.return_3yr_pct DESC
LIMIT 10;

-- Q8: Fund-House-Wise Scheme Distribution & Average Expense Ratio
-- Business interpretation: Summarizes AMC breadth inside the 40-scheme platform
-- universe (Equity vs Debt count, Regular vs Direct count, average fee, and
-- total tracked scheme AUM).
SELECT
    f.fund_house,
    COUNT(*) AS scheme_count,
    SUM(CASE WHEN f.category = 'Equity' THEN 1 ELSE 0 END) AS equity_schemes,
    SUM(CASE WHEN f.category = 'Debt' THEN 1 ELSE 0 END) AS debt_schemes,
    SUM(CASE WHEN f.plan = 'Direct' THEN 1 ELSE 0 END) AS direct_plans,
    SUM(CASE WHEN f.plan = 'Regular' THEN 1 ELSE 0 END) AS regular_plans,
    ROUND(AVG(f.expense_ratio_pct), 2) AS avg_expense_ratio_pct,
    ROUND(SUM(p.aum_crore), 2) AS total_tracked_aum_crore
FROM dim_fund AS f
INNER JOIN fact_performance AS p
    ON f.fund_key = p.fund_key
GROUP BY f.fund_house
ORDER BY scheme_count DESC, total_tracked_aum_crore DESC;

-- Q9: Transaction-Type Distribution & Value Share
-- Business interpretation: Compares SIP, Lumpsum, and Redemption activity by
-- count, rupee volume, average ticket size, and share of total transactions to
-- understand investor cash-flow behavior and stickiness.
SELECT
    t.transaction_type,
    COUNT(*) AS tx_count,
    ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM fact_transactions), 2) AS tx_count_share_pct,
    ROUND(SUM(t.amount_inr), 2) AS total_amount_inr,
    ROUND(SUM(t.amount_inr) * 100.0 / (SELECT SUM(amount_inr) FROM fact_transactions), 2) AS amount_share_pct,
    ROUND(AVG(t.amount_inr), 2) AS avg_ticket_inr,
    ROUND(SUM(CASE WHEN t.kyc_status = 'Verified' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS kyc_verified_pct
FROM fact_transactions AS t
GROUP BY t.transaction_type
ORDER BY tx_count DESC;

-- Q10: Risk-Grade-Wise Fund Performance Summary
-- Business interpretation: Evaluates whether higher-risk tiers deliver
-- commensurate returns, Sharpe/Sortino efficiency, and manageable drawdowns
-- across the 40-scheme portfolio.
SELECT
    p.risk_grade,
    COUNT(*) AS scheme_count,
    ROUND(AVG(p.return_1yr_pct), 2) AS avg_return_1yr_pct,
    ROUND(AVG(p.return_3yr_pct), 2) AS avg_return_3yr_pct,
    ROUND(AVG(p.return_5yr_pct), 2) AS avg_return_5yr_pct,
    ROUND(AVG(p.sharpe_ratio), 2) AS avg_sharpe_ratio,
    ROUND(AVG(p.sortino_ratio), 2) AS avg_sortino_ratio,
    ROUND(AVG(p.std_dev_ann_pct), 2) AS avg_std_dev_ann_pct,
    ROUND(AVG(p.max_drawdown_pct), 2) AS avg_max_drawdown_pct,
    ROUND(AVG(p.expense_ratio_pct), 2) AS avg_expense_ratio_pct
FROM fact_performance AS p
GROUP BY p.risk_grade
ORDER BY avg_return_3yr_pct DESC;
