# MFAPI Scheme-Code Correction & Verification Report

**Project:** Bluestock Fintech — Mutual Fund Analytics Platform (Day 1)  
**Generated (UTC):** 2026-12-31T05:38:54Z  
**Status:** **6 / 6 schemes independently verified, fetched, and strictly validated**  
**Git Status:** No commits or pushes performed. Original 10 CSV datasets and archived audit artifacts preserved untouched.

---

## 1. Original Mapping Problems

During initial Day 1 live API ingestion against `https://api.mfapi.in/mf/{scheme_code}`, **all 6 scheme codes listed in the assignment prompt and `01_fund_master.csv` failed to match their intended funds/plans** on the live MFAPI database:

| Requested Fund (`01_fund_master.csv` plan/option) | Original Code | Actual Live MFAPI `scheme_name` Returned | Problem |
| --- | --- | --- | --- |
| HDFC Top 100 Direct (`Direct / Growth`) | `125497` | `SBI SMALL CAP FUND - Direct Plan - Growth` | Completely wrong AMC & scheme |
| SBI Bluechip (`Regular / Growth`) | `119551` | `Aditya Birla Sun Life Banking & PSU Debt Fund - Direct Plan - IDCW-Re-investment` | Wrong AMC, category, plan & option |
| ICICI Bluechip (`Regular / Growth`) | `120503` | `Axis ELSS- Tax Saver Fund - Direct Plan - Growth Option` | Wrong AMC, category & plan |
| Nippon Large Cap (`Regular / Growth`) | `118632` | `Nippon India Large Cap Fund - Direct Plan - Growth Option` | Right fund, **wrong plan** (`Direct` vs `Regular` in `01_fund_master.csv`) |
| Axis Bluechip (`Regular / Growth`) | `119092` | `HDFC Money Market Fund - Direct Plan - Growth Option` | Wrong AMC, category & plan |
| Kotak Bluechip (`Regular / Growth`) | `120841` | `Quant Mid Cap Fund - Direct Plan - Growth Option` | Wrong AMC, category & plan |

Additionally, several AMCs renamed their legacy *Top 100* / *Bluechip* schemes to *Large Cap Fund* under SEBI/AMC naming updates, which is why searching only legacy names returned 0 results on MFAPI for HDFC, SBI, Axis, and Kotak.

All original mismatched CSV outputs and initial reports remain preserved for audit in:
- `data/raw/live_nav_audit_original/` (6 CSV files, SHA-256 verified before cleaning working directory)
- `reports/archive_day1_initial/` (`live_nav_fetch_report.json`, `data_quality_summary.csv`, `data_quality_summary.json`, `mfapi_search_evidence.json`)

---

## 2. Final Corrected Mapping

| Fund | Expected (`01_fund_master.csv`) | Old Code | Verified Code | Actual Live MFAPI `scheme_name` | Fund House | Plan / Option | ISIN (Growth) | Verification Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HDFC Top 100 Direct | HDFC Top 100 Fund - Direct Plan - Growth | `125497` | **`119018`** | HDFC Large Cap Fund - Direct Plan - Growth Option | HDFC Mutual Fund | Direct / Growth | `INF179K01YV8` | **VERIFIED** |
| SBI Bluechip | SBI Bluechip Fund - Regular Plan - Growth | `119551` | **`103504`** | SBI Large Cap Fund - Regular Plan - Growth | SBI Mutual Fund | Regular / Growth | `INF200K01180` | **VERIFIED** |
| ICICI Bluechip | ICICI Pru Bluechip Fund - Regular - Growth | `120503` | **`108466`** | ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Regular Plan - Growth | ICICI Prudential Mutual Fund | Regular / Growth | `INF109K01BL4` | **VERIFIED** |
| Nippon Large Cap | Nippon India Large Cap Fund - Regular - Growth | `118632` | **`106235`** | Nippon India Large Cap Fund - Regular Plan - Growth Option | Nippon India Mutual Fund | Regular / Growth | `INF204K01562` | **VERIFIED** |
| Axis Bluechip | Axis Bluechip Fund - Regular - Growth | `119092` | **`112277`** | Axis Large Cap Fund - Regular Plan - Growth Option | Axis Mutual Fund | Regular / Growth | `INF846K01164` | **VERIFIED** |
| Kotak Bluechip | Kotak Bluechip Fund - Regular - Growth | `120841` | **`114458`** | Kotak Large Cap Fund - Regular Plan - Growth | Kotak Mahindra Mutual Fund | Regular / Growth | `INF174K01153` | **VERIFIED** |

---

## 3. External Verification Evidence and URLs

Full raw search responses from `https://api.mfapi.in/mf/search?q=...` (11 queries) and structured external citations are stored in [mfapi_search_evidence.json](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/mfapi_search_evidence.json).

> Note: External search URLs below are the exact citation redirect URLs returned during web verification; publisher domains are shown alongside each link.

- **HDFC (`119018` / `INF179K01YV8`)** — Confirmed HDFC Large Cap Fund (formerly HDFC Top 100 Fund / HDFC Top 200 Fund), Direct Plan - Growth:
  - `hdfcfund.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFnZuP0adDAwa_YDw-bd4axER3OQ14n1S9NyVFny2h4YmBXurHjA4jfD2U8VV-Ap_6JjngkoMv_gLKVL0qgCbuOQPDgtij_zhsjYV7E9HjVmaHSPisluo08Jz7dI08iqDLapqd5tSaJk0RAlk3yw81G7rn_yR9fmm5l1p9GcnA=
  - `morningstar.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHRgQOeljtLdF8pijLY5qc0Tx8SPoH6m5SMMDlxVbanhhblMp8JPC-If-1MBPAi4NdQ2MBr0cDEUvsPWQIwdonz5LplASpaxW5z8v69QIn1dAeq-__hOSX8kLj9Dz3K-ctuMjIQmKMLMAHUYrZddMzxUkXlpb26SisIGKqORCVeOlqtIG7g2Rr6YtMdgrQKpwCFne4SVXVJVDIZS-NA_yPbVPGbYzw=
  - `valueresearchonline.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF3M1acuLNS80vJr9orUKwZmLwDNCZtfz68k-U5ckcJEDGWs5TiF4mGKDOiFaRVcnzdHLnsd7zdXwDP6dR5w279qgUhRDGlG1y0M0cpQWo4qS6l3LoYX7VmBbCl3rdwwQFNoGZDjLx955NL1OszdnjCtCZl28jTW_qvF9nZkjdmj0Wlgwyzg==
  - `advisorkhoj.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQF9L8Zmz9gz8UQyaeMuTc0nfiOKTyLI8mJL_d0TxvFwym9SK15im8Y6zK06fpuRQ6rrqS6XdJV_EnpLZqvhE8Y4xxORTkd7YZk4i2KL2JWDBTXmz-oLjs8o99igdcf4Fe2Y59XG2IyHf7_4KYWEoDYGRm_r1-puy6kH5yh5uyluhKt5boVbXzCsEA6zFBEYHvwputCuKQ==
- **SBI (`103504` / `INF200K01180`)** — Confirmed SBI Large Cap Fund (formerly SBI Bluechip Fund), Regular Plan - Growth:
  - `sbimf.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFlbNKC66FEey3Kwqpw0GJWCKDFXmuGeee4_dvPcrGVJTFdwUXzbJUUQix-4apEhaGg9dJxZe0i_Vi0kN949ES1HdlifyJlGcwq67a9mwEqTVu69A_V1dIOLEiyAmNcyAwj0gDDUHxOdw8OCmP7BZWotKaY7Z6CMNmREeRFyexBBjN7crFpZq53y6jXRF5bg3aPx7EC8-028x5xRLE=
  - `integrato.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHKZJJ934ULIKzmee8LXUV7wxRw-uux2Ljvv9Anl72z4BInPOATsNDTtuxhM9_m9IgL8Ka8zGb0VkcKQYuodrk06V8a-0rIGQjHbbnqAktfNT7eGDyaiKFrPsK-Q8W5qzh41eV9lA==
  - `mutualfundskaro.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEItgZ3ns3Pj3ZDEgUHmQ4Ux1WLfD-pBdPN0shq3GUDtwgiR4NtzalQt-FfOKJMB6rafgMag7AZKREL5kND10dczI5SnDVPAi8dhzh1EZhiccdJQeRh2Ci6lhnuzm3MjJxKPW5oUJwz7JteGax4h63cG4N4XcNJde9b2QyPY2pGa8lE4FlJHMQk_dAkGB--AjUr5E9tMs5FwA==
- **ICICI Prudential (`108466` / `INF109K01BL4`)** — Confirmed ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund), Regular Plan - Growth (also stated verbatim in MFAPI `scheme_name`):
  - `icicipruamc.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQG1Mwzm_2f2gg3FXu0bgvjbGrHlRGRlp4o-8QftayV3LtSBhDo0sp7-wo_VITr5jl_H9V-46Mk6im5OuHTQd4k9OzTWYnB8qTOwW7RaCbmM2P5h7KatbzytizH4vObOQB-OYGilHsmOrzjEZRyDW5zLV_-x7pWwQqm6e7M_zy9-U9Rrenx4tRcmz9QeG1E=
  - `morningstar.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH669LUUavdGW1XWp-0RQiaFlKWfUV_DWqerHxoBnaQb9Ip7A2wae5UxvMjYfhX39JEKOEejdWOxGTLLCF_qJUlk3m_D6D8y3yhIViRLPTJBAPnkdsS7aPX6w2fuc1lEt0FoKaB0ttcV-yP1t_JkN5lAAvCxXqJWBgX0PlOH1IirtM7-KV-mVG5iH0PHq98OrUBbW8_bu8-uEinMVriuTb-frH0Hxs=
  - `adiint.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFw5MC1cOJvPvJqHy25ut0y3_GQim37oe1bkz0oqHa9HCT4RuScsjUwJF_78CoQWeV7jS0gHh9PvjuKt_gmr-4Xj5X7pW_HzrqFysQrgxZ-wxjIoALALJxL5qJb7d2g8YD_lq1tOC40gA==
- **Nippon India (`106235` / `INF204K01562`)** — Confirmed Nippon India Large Cap Fund - Regular Plan - Growth Option:
  - `mfnav.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGrrtok6JRpxDAci5uVlTHXWqc3VX6vARNjdBmPKTdEJTK_Pu6oWkOY3HMwwtf_pbJF6sJoluBTl3O0V5dPnH5Qdh71QpOeiAg9aMazgUeVDz0HYHJZ5c0=
  - `valueresearchonline.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHjtSConxBe8aFLfFmpzfdUaIwk635BHZPbwgUjV0iW0jKGrJ9NkVrpQsU3zbuoFwqdAAHOy7F2TxfTkvenstPiK33KpZVrjNMU9lm_S_BkasvbnP9GxZpz6IrGyUBe1HuEQcmBqzetgVbGJV8BQti9zzW_7c9A9b4eMnR3NqUBIFw=
- **Axis (`112277` / `INF846K01164`)** — Confirmed Axis Large Cap Fund (erstwhile Axis Bluechip Fund), Regular Plan - Growth:
  - `morningstar.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGk8TW4bHMJ9y8m9018AYRwcHE8bBWY-23lOcgjEKjmV1L8HlrjL5oaEy8jg7KipEZ-Oah04CJYaHNofnOacgjYngkIb-rgmIlNIHwnloadpK9Q7zTk6mwpScKqTtDiChpPC9C1eK1oivtfLa8XBuAJKQtjMawnWFeF2Syhy2OO1zIF4VOj03W4IA5vGcw-SU8KwSe6QM_Bg==
  - `dezerv.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEUwb48A8ooLx4kW1CSMaQL2WVOI9CxddjmdBAu3DTbvcW_n_rmoDdkYmKQTYSORdsXNChRrnkCluea9GSfZ9J_SuYWKptN5EnerxwnlcK4HrQlrzCjYQT7RX_GnIfuZcRY4Q0IIg6scIvyrJ9oLet-wa21uYSObjcNdEh--70fVXSAmEoQshY=
  - `mutualfundskaro.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGlPfgBEMNJFQRvqPKaRB2gu4KU9CevL3XXQSL3dEYNs18Pc4pMTx0mNh4Gg5U7KYWZu9jbghZvGQqEwIcg31G3_8BR75k_dBtmllQG-9Dp57dfHrYX25CskREb6h9fF5XBcqJy3nzRGKXIMLVuXFXdmOSMFV4ReduZ7cd4TmyqjSma9rKOPhy5AXqSgnvVUB_pjXKg1ryY5N2_2aXafSmbJzM=
- **Kotak (`114458` / `INF174K01153`)** — Confirmed Kotak Large Cap Fund (formerly Kotak Bluechip Fund), Regular Plan - Growth:
  - `kotakmf.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHb82_ipob_5NP3LVHAJt5Gc8gMeVKYp-WfylWdmVSc-kI3-lSmN4ZKYWvjE3xPjPRgyK5lJvmR4rPpx4UKXz6L04wXRjE20lZUKD_lUUpBPkdVOI8KjNGStcHHbGWgPleMlWH00rn9ZWwXHSfGZ_tbwjjD8ZSp7W6O_aygoRUSi7JwL
  - `advisorkhoj.com`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEAL7S3Cnd72TsAv6bUo4plufAIrAUB9HkN6tf39HeMH5P4FjZWIqvQNi2QFKtapJ-ujb_VUoLlnyAK43t_SMYAmOQ6AwMbsltp7-uinYTjvdAsh86P3gvD2e-sYWQN_GiW_yUmrjYFJguW4fYUGP2QnUr4S6q0PKdkqqAgDFxvAF_O3Q==
  - `morningstar.in`: https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQGw2Q9ziG1eKm0V13GSGyaIwpsPMtBqlCb6SK3hN1JFY30Qv2u3QHV7Pe9YOtdFlVCJCSdi_Cos1sAisA_o9lA_eJvS9y29nzO-z1ipE00hO69Tn6YOf8rRdVBBtJg1n2kfz_y39QwrNWOy3Zi3OtVF23xrJRwxhWl_tKGTuB1KsdZOcEtVatKD6tcL-aCRd46Z3knp

---

## 4. Fetch Results for All Six Schemes

Source: [live_nav_fetch_report.json](file:///Users/paarthrana/Desktop/bluestock-data-analytics/reports/live_nav_fetch_report.json) (`strict_validation: true`, `6 / 6 succeeded`, `0 failed`).

| Code | Output File | Rows | Date Range | Latest NAV | Invalid Dates/NAVs | Dup Dates | Non-Positive NAV |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| `119018` | `data/raw/live_nav/nav_119018_hdfc_large_cap_direct_growth.csv` | 3,441 | 2013-01-01 to 2026-12-24 | 1272.4180 | 0 / 0 | 0 | 0 |
| `103504` | `data/raw/live_nav/nav_103504_sbi_large_cap_regular_growth.csv` | 5,094 | 2006-04-03 to 2026-12-24 | 96.6187 | 0 / 0 | 0 | 0 |
| `108466` | `data/raw/live_nav/nav_108466_icici_large_cap_regular_growth.csv` | 4,572 | 2008-05-26 to 2026-12-24 | 111.9100 | 0 / 0 | 0 | 0 |
| `106235` | `data/raw/live_nav/nav_106235_nippon_large_cap_regular_growth.csv` | 4,767 | 2007-08-09 to 2026-12-24 | 93.8923 | 0 / 0 | 0 | 0 |
| `112277` | `data/raw/live_nav/nav_112277_axis_large_cap_regular_growth.csv` | 4,189 | 2010-01-07 to 2026-12-24 | 64.0600 | 0 / 0 | 0 | **1** (`2013-04-07`) |
| `114458` | `data/raw/live_nav/nav_114458_kotak_large_cap_regular_growth.csv` | 3,930 | 2011-01-03 to 2026-12-24 | 585.0480 | 0 / 0 | 0 | 0 |

---

## 5. Validation and Test Results

Implemented strict pre-save validation in [src/live_nav_fetch.py](file:///Users/paarthrana/Desktop/bluestock-data-analytics/src/live_nav_fetch.py) (`SchemeSpec`, `SchemeValidationError`, `validate_scheme_identity()`), rejecting mismatches across scheme code, fund house, base scheme identity (with alias support for documented renames while rejecting `Large & Mid Cap`, `Focused Large-Cap`, `US Bluechip`, etc.), plan (`Direct` vs `Regular`), option (`Growth` vs `IDCW`/`Dividend`/`Bonus`), and `isin_growth`.

- Syntax check (`py_compile`): **Passed** across `src/__init__.py`, `src/data_ingestion.py`, `src/live_nav_fetch.py`, and `tests/test_live_nav_fetch.py`.
- Unit test suite (`python3 -m unittest discover -s tests -v`): **11 / 11 passed in 0.005s**:
  1. `test_all_six_valid_scheme_mappings_pass` — ok
  2. `test_wrong_scheme_identity_rejected` — ok
  3. `test_wrong_fund_house_rejected` — ok
  4. `test_direct_vs_regular_mismatch_rejected` — ok
  5. `test_growth_vs_idcw_mismatch_rejected` — ok
  6. `test_wrong_isin_rejected` — ok
  7. `test_invalid_api_response_rejected` — ok
  8. `test_missing_nav_fields_rejected` — ok
  9. `test_non_positive_nav_detected_and_raw_preserved` — ok
  10. `test_network_timeout_and_http_errors` — ok
  11. `test_failed_validation_does_not_save_csv` — ok
- `src/data_ingestion.py --quiet`: **Passed** (`10` core CSVs, `6` live NAV CSVs detected, `40/40` AMFI match on `02_nav_history.csv`, `07_scheme_performance.csv`, `08_investor_transactions.csv`; `34/40` on `09_portfolio_holdings.csv` with the 6 Debt funds excluded).
- Checksum integrity check: **Passed** — all 10 root CSVs match `data/raw/*.csv` byte-for-byte via SHA-256.

---

## 6. NAV Anomaly Findings

- **Axis Large Cap (`112277`):** Contains **1 non-positive NAV row** on **`2013-04-07` (Sunday)** with `nav = 0.0`. Surrounding trading days are `2013-04-05 (Fri): 11.95` and `2013-04-08 (Mon): 11.95`.
- Note: The same Sunday zero entry (`2013-04-07`, `nav = 0.0`) also appeared in the archived Axis ELSS scheme (`120503`), indicating an upstream Axis/AMFI feed artifact for that Sunday rather than an actual market valuation.
- **Raw Data Policy:** The row is **preserved verbatim** in `data/raw/live_nav/nav_112277_axis_large_cap_regular_growth.csv` and explicitly flagged in `reports/live_nav_fetch_report.json` (`classification: "non_trading_day_placeholder"`).
- **Recommended Day 2 Cleaning Rule:** Filter out weekend rows where `nav <= 0` when writing `data/processed/` (do **not** forward-fill across a non-trading Sunday), and enforce a `nav > 0` quality assertion after cleaning.

---

## 7. Files Created or Modified

- **Created:**
  - `reports/mfapi_search_evidence.json`
  - `reports/mfapi_scheme_correction_report.md`
  - `tests/test_live_nav_fetch.py`
  - `data/raw/live_nav_audit_original/*.csv` (6 archived original fetches)
  - `reports/archive_day1_initial/*` (4 archived Day 1 initial reports & raw search evidence)
  - 6 corrected CSVs under `data/raw/live_nav/` (`119018`, `103504`, `108466`, `106235`, `112277`, `114458`)
- **Modified / Regenerated:**
  - `src/live_nav_fetch.py`
  - `reports/live_nav_fetch_report.json`
  - `reports/data_quality_summary.csv`, `reports/data_quality_summary.json`
  - `reports/fund_master_summary.json`, `reports/fund_master_summary.txt`
  - `reports/amfi_validation_report.csv`, `reports/amfi_validation_report.json`
  - `README.md`
- **Untouched:** All 10 original root CSVs, `data/raw/01_fund_master.csv`–`10_benchmark_indices.csv`, and the capstone PDF.

---

## 8. Unresolved Issues / Follow-Ups

- **No unresolved scheme mappings** — all 6 target schemes are verified (`VERIFIED`).
- **Remaining Day 2 reconciliation item:** The original internship CSV `01_fund_master.csv` (and `02_nav_history.csv`, `07_scheme_performance.csv`, `08_investor_transactions.csv`, `09_portfolio_holdings.csv`) still uses the **legacy/synthetic capstone AMFI codes** (`125497`, `119551`, `120503`, `118632`, `119092`, `120841`). Per instructions, those raw CSVs were **not** modified. In Day 2 ETL, maintain a mapping bridge table (e.g., `capstone_amfi_code` ↔ `live_mfapi_code`) if joining live MFAPI histories with the provided capstone tables.
- **No Git commit or push performed**, pending your explicit review and authorization.
