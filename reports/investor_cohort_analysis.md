# Investor Cohort & Segmentation Analysis Report (D6 — Component 2)

- **Data Source:** `database/bluestock_mf.db` (`fact_transactions` + `dim_date`, read-only).
- **Scope:** `5,000` unique investors, `32,778` transactions (`2024-01-01` to `2025-05-30`).
- **Data Quality:** `0` missing cells, `0` duplicate business rows; every `investor_id` maps uniquely to `1` age group, gender, state, and city tier.
- **Acquisition-Date Limitation:** No true `acquisition_date` exists in the source schema. Therefore, cross-sectional segmentation (`age_group`, `city_tier`, `state`, `gender`) is primary, and `first_observed_month` is reported strictly as a **left-censored observed window proxy** (`1,577 / 5,000` appear in `2024-01`).
- **Synthetic Data Label:** Investor demographics and transactions are synthetically generated for educational capstone modeling.

## Age-Group Summary
| segment_value   |   unique_investors |   investor_share_pct |   tx_per_investor |   sip_participation_pct |   median_sip_amount_inr |   kyc_verified_investor_pct |
|:----------------|-------------------:|---------------------:|------------------:|------------------------:|------------------------:|----------------------------:|
| 18-25           |                753 |                15.06 |              6.53 |                   93.76 |                  5020   |                       98.8  |
| 26-35           |               2033 |                40.66 |              6.62 |                   95.28 |                  5070   |                       99.26 |
| 36-45           |               1237 |                24.74 |              6.59 |                   95.8  |                  5250   |                       99.19 |
| 46-55           |                589 |                11.78 |              6.42 |                   95.76 |                  5136   |                       99.83 |
| 56+             |                388 |                 7.76 |              6.38 |                   95.36 |                  5420.5 |                       98.97 |

## City-Tier Summary (T30 vs B30)
| segment_value   |   unique_investors |   investor_share_pct |   tx_per_investor |   sip_participation_pct |   avg_sip_amount_inr |   kyc_verified_investor_pct |
|:----------------|-------------------:|---------------------:|------------------:|------------------------:|---------------------:|----------------------------:|
| B30             |               1665 |                 33.3 |              6.64 |                   95.5  |              10966.9 |                       99.58 |
| T30             |               3335 |                 66.7 |              6.51 |                   95.11 |              11043.9 |                       99.04 |

## Visualisations
- `reports/advanced_analytics/cohort_age_tier_summary.png`
- `reports/advanced_analytics/cohort_monthly_activity.png`
- `reports/advanced_analytics/cohort_state_kyc_overview.png`
