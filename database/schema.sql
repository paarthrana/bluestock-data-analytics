-- Bluestock Fintech Mutual Fund Analytics Platform
-- Day 2 SQLite Star Schema (schema.sql)
-- Enforce foreign keys on every SQLite connection: PRAGMA foreign_keys = ON;

-- =============================================================================
-- DIMENSION TABLES
-- =============================================================================

-- Grain: 1 row per mutual fund scheme (source: 01_fund_master.csv)
CREATE TABLE dim_fund (
    fund_key            INTEGER PRIMARY KEY AUTOINCREMENT,
    amfi_code           TEXT    NOT NULL UNIQUE,
    live_mfapi_code     TEXT,                           -- Nullable bridge to verified live MFAPI code (6 schemes)
    fund_house          TEXT    NOT NULL,
    scheme_name         TEXT    NOT NULL,
    category            TEXT    NOT NULL,               -- Broad asset class: Equity / Debt
    sub_category        TEXT    NOT NULL,               -- SEBI subcategory: Large Cap, Small Cap, Liquid, etc.
    plan                TEXT    NOT NULL CHECK (plan IN ('Regular', 'Direct')),
    launch_date         TEXT    NOT NULL,               -- ISO YYYY-MM-DD
    benchmark           TEXT    NOT NULL,
    expense_ratio_pct   REAL    NOT NULL CHECK (expense_ratio_pct >= 0),
    exit_load_pct       REAL    NOT NULL CHECK (exit_load_pct >= 0),
    min_sip_amount      REAL    NOT NULL CHECK (min_sip_amount > 0),
    min_lumpsum_amount  REAL    NOT NULL CHECK (min_lumpsum_amount > 0),
    fund_manager        TEXT    NOT NULL,
    risk_category       TEXT    NOT NULL,
    sebi_category_code  TEXT    NOT NULL
);

-- Grain: 1 row per calendar date (union range covering all core datasets: 2022-01-01 to 2026-05-31)
CREATE TABLE dim_date (
    date_key            INTEGER PRIMARY KEY,            -- Surrogate key YYYYMMDD
    date                TEXT    NOT NULL UNIQUE,        -- ISO YYYY-MM-DD
    year                INTEGER NOT NULL,
    quarter             INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month               INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    year_month          TEXT    NOT NULL,               -- YYYY-MM
    month_name          TEXT    NOT NULL,
    day                 INTEGER NOT NULL CHECK (day BETWEEN 1 AND 31),
    day_of_week         INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6), -- 0=Mon..6=Sun
    day_name            TEXT    NOT NULL,
    is_weekend          INTEGER NOT NULL CHECK (is_weekend IN (0, 1)),
    is_weekday          INTEGER NOT NULL CHECK (is_weekday IN (0, 1)),
    fiscal_year         TEXT    NOT NULL                -- Indian FY (Apr-Mar), e.g., FY2024-25
);

-- =============================================================================
-- FACT TABLES
-- =============================================================================

-- Grain: 1 row per (scheme, calendar date) NAV observation (source: 02_nav_history.csv)
CREATE TABLE fact_nav (
    nav_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_key            INTEGER NOT NULL,
    date_key            INTEGER NOT NULL,
    amfi_code           TEXT    NOT NULL,
    nav                 REAL    NOT NULL CHECK (nav > 0),
    daily_return_pct    REAL,                           -- NULL on first observation per scheme
    is_imputed          INTEGER NOT NULL DEFAULT 0 CHECK (is_imputed IN (0, 1)),
    UNIQUE (fund_key, date_key),
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

-- Grain: 1 row per investor transaction (source: 08_investor_transactions.csv)
CREATE TABLE fact_transactions (
    tx_id               TEXT    PRIMARY KEY,            -- Deterministic surrogate ID (TXN000001...)
    fund_key            INTEGER NOT NULL,
    date_key            INTEGER NOT NULL,
    investor_id         TEXT    NOT NULL,
    amfi_code           TEXT    NOT NULL,
    transaction_type    TEXT    NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr          REAL    NOT NULL CHECK (amount_inr > 0),
    state               TEXT    NOT NULL,
    city                TEXT    NOT NULL,
    city_tier           TEXT    NOT NULL CHECK (city_tier IN ('T30', 'B30')),
    age_group           TEXT    NOT NULL,
    gender              TEXT    NOT NULL,
    annual_income_lakh  REAL,
    payment_mode        TEXT    NOT NULL,
    kyc_status          TEXT    NOT NULL CHECK (kyc_status IN ('Verified', 'Pending')),
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

-- Grain: 1 row per scheme performance snapshot (source: 07_scheme_performance.csv)
CREATE TABLE fact_performance (
    perf_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_key                INTEGER NOT NULL UNIQUE,
    amfi_code               TEXT    NOT NULL UNIQUE,
    return_1yr_pct          REAL,
    return_3yr_pct          REAL,
    return_5yr_pct          REAL,
    benchmark_3yr_pct       REAL,
    alpha                   REAL,
    beta                    REAL,
    sharpe_ratio            REAL,
    sortino_ratio           REAL,
    std_dev_ann_pct         REAL,
    max_drawdown_pct        REAL,
    aum_crore               REAL    NOT NULL CHECK (aum_crore > 0),
    expense_ratio_pct       REAL    NOT NULL CHECK (expense_ratio_pct >= 0),
    morningstar_rating      INTEGER CHECK (morningstar_rating BETWEEN 1 AND 5),
    risk_grade              TEXT    NOT NULL,
    expense_ratio_status    TEXT    NOT NULL CHECK (expense_ratio_status IN ('ok', 'out_of_range')),
    sharpe_status           TEXT    NOT NULL CHECK (sharpe_status IN ('ok', 'negative')),
    is_statistical_outlier  INTEGER NOT NULL DEFAULT 0 CHECK (is_statistical_outlier IN (0, 1)),
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key)
);

-- Grain: 1 row per (reporting date, fund house) periodic AUM snapshot (source: 03_aum_by_fund_house.csv)
-- Note: Source covers 9 periodic snapshots from 2022-03-31 to 2025-12-31 (not every calendar month).
CREATE TABLE fact_aum (
    aum_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key            INTEGER NOT NULL,
    fund_house          TEXT    NOT NULL,
    aum_lakh_crore      REAL    NOT NULL CHECK (aum_lakh_crore > 0),
    aum_crore           REAL    NOT NULL CHECK (aum_crore > 0),
    num_schemes         INTEGER NOT NULL CHECK (num_schemes > 0),
    UNIQUE (date_key, fund_house),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

-- Auxiliary industry table supporting SIP YoY growth & continuous monthly SIP AUM queries
-- Grain: 1 row per calendar month (date_key references first day of month YYYY-MM-01; source: 04_monthly_sip_inflows.csv)
CREATE TABLE fact_sip_industry (
    date_key                    INTEGER PRIMARY KEY,
    month                       TEXT    NOT NULL UNIQUE,    -- YYYY-MM
    sip_inflow_crore            REAL    NOT NULL CHECK (sip_inflow_crore > 0),
    active_sip_accounts_crore   REAL    NOT NULL CHECK (active_sip_accounts_crore > 0),
    new_sip_accounts_lakh       REAL    NOT NULL CHECK (new_sip_accounts_lakh > 0),
    sip_aum_lakh_crore          REAL    NOT NULL CHECK (sip_aum_lakh_crore > 0),
    yoy_growth_pct              REAL,                       -- NULL for baseline 2022-01..2022-12
    yoy_growth_pct_computed     REAL,
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

-- =============================================================================
-- INDEXES
-- =============================================================================
CREATE INDEX idx_dim_fund_house ON dim_fund(fund_house);
CREATE INDEX idx_dim_fund_category ON dim_fund(category, sub_category);
CREATE INDEX idx_dim_date_year_month ON dim_date(year_month);
CREATE INDEX idx_fact_nav_fund_date ON fact_nav(fund_key, date_key);
CREATE INDEX idx_fact_nav_date ON fact_nav(date_key);
CREATE INDEX idx_fact_tx_fund ON fact_transactions(fund_key);
CREATE INDEX idx_fact_tx_date ON fact_transactions(date_key);
CREATE INDEX idx_fact_tx_state ON fact_transactions(state);
CREATE INDEX idx_fact_tx_type ON fact_transactions(transaction_type);
CREATE INDEX idx_fact_aum_date ON fact_aum(date_key);
CREATE INDEX idx_fact_aum_house ON fact_aum(fund_house);
