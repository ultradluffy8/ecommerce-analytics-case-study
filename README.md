# E-Commerce Product & Retention Analysis

Analysis of funnel drop-off, cohort retention, repeat buyer concentration, and late-delivery churn across two years of transactional and session data (Jan 2024 - Dec 2025, 120k sessions, ~22.2k orders).

I used a local SQLite database (`scripts/create_db.py`) modeled on standard e-commerce schemas (users, sessions, orders) so anyone can clone the repo and reproduce the exact SQL outputs, hypothesis tests, and charts without external warehouse credentials.

## Summary of Findings

![Funnel Conversion by Device](figures/funnel_device.png)

Mobile accounts for 65.3% of all sessions (78,316 of 120,000) and converts from product view to cart at roughly the same rate as desktop (22.58% vs 22.29%). The drop happens right at checkout: only 40.82% of mobile carts reach checkout compared to 57.50% on desktop (16.68 pp gap, z = 20.57, p < 0.001). Closing half of that cart-to-checkout gap adds roughly 285 orders/year (~$24k/yr at the current $84.47 AOV).

Across acquisition channels, Email has the highest session conversion rate at 7.32%, while Organic Search converts noticeably better than Paid Social (5.21% vs 3.31%, z = 12.78, p < 0.001).

![Cohort Retention Heatmap](figures/cohort_heatmap.png)

Monthly repeat retention across the 2024 cohorts averages 12.98% in Month 1, 10.26% in Month 2, 8.24% in Month 3, and settles around 4.35% by Month 6. Looking at revenue concentration (`sql/rfm.sql`), repeat buyers represent 26.2% of all delivered-order customers but generate 54.0% of net revenue ($1.66M total across 19,669 clean delivered orders). Champions alone (3+ recent orders) make up 8.5% of buyers and 24.8% of revenue ($382 avg LTV), while another 10.9% are lapsed multi-order buyers (`At-Risk Repeat Buyers`, $242 avg LTV).

![RFM Customer vs Revenue Share](figures/rfm_revenue.png)

Fulfillment speed also shows a clear link to retention (`sql/delivery_repeat.sql`). Using a 90-day lookahead window via `LEAD()` and filtering out orders after 2025-10-02 to avoid right-censoring, on-time deliveries lead to a repeat order within 90 days 35.52% of the time (95% CI: 34.71%-36.34%), compared to 19.69% (95% CI: 18.30%-21.09%) when an order arrives past its promised date (z = 17.00, p < 0.001). Cutting late deliveries in half recovers an estimated ~141 repeat orders/year (~$11.9k/yr).

![90-Day Repeat Rate by Delivery Status](figures/delivery_repeat.png)

## Data Checks & Notes

Running the audit queries (`sql/audit_*.sql`) turned up a few edge cases that are filtered out of downstream KPIs:
- 6.69% of orders (1,488) were cancelled and 4.58% (1,018) were returned. Revenue, cohort, and RFM tables only count `Delivered` orders.
- 24 orders had `shipped_date < order_date`, 25 had `delivered_date < shipped_date`, and 22 had `net_amount <= 0`. These are excluded from all metrics.
- 27.97% of sessions have a null `user_id` (guest traffic), so funnel queries aggregate strictly at the `session_id` level without joining to `users`.
- Cohort analysis is restricted to 2024 cohorts so every row has a full 12-month observation window.
- RFM segmentation uses `NTILE(4)` for recency, but fixed order-count cutoffs (1, 2, 3+) for frequency so ties among one-time buyers don't get split arbitrarily across quartiles.

## What I'd Prioritize Next

1. Audit the mobile cart-to-checkout flow (guest checkout, express payment options, form validation errors) - highest immediate revenue upside (~$24k/yr at 50% gap closure).
2. Add carrier transit buffers and proactive delay notifications/credits for orders trending past SLA (~$11.9k/yr in recovered 90-day repeat orders).
3. Run a targeted email win-back flow for the 1,389 `At-Risk Repeat Buyers` before spending more on Paid Social acquisition.

## Repo Layout

```text
.
├── scripts/create_db.py        # builds local SQLite db (data/store.db)
├── sql/                        # standalone SQL queries (audit, funnel, cohorts, rfm, delivery)
├── src/analyze.py              # runs SQL files, z-tests, and regenerates charts
├── notebooks/analysis.ipynb    # interactive walkthrough with outputs
└── figures/                    # saved PNG charts
```

## Running Locally

```bash
python -m venv venv
source venv/Scripts/activate   # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

python scripts/create_db.py
python src/analyze.py
```
