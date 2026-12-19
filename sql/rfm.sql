WITH clean_orders AS (
    SELECT user_id, order_id, order_date, net_amount
    FROM orders
    WHERE status = 'Delivered'
      AND net_amount > 0
      AND shipped_date >= order_date
      AND delivered_date >= shipped_date
),
user_rfm AS (
    SELECT
        user_id,
        CAST(JULIANDAY('2025-12-31') - JULIANDAY(MAX(order_date)) AS INT) AS recency_days,
        COUNT(DISTINCT order_id) AS frequency,
        ROUND(SUM(net_amount), 2) AS monetary
    FROM clean_orders
    GROUP BY user_id
),
scored AS (
    SELECT
        *,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score
    FROM user_rfm
)
SELECT
    CASE
        WHEN frequency >= 3 AND r_score >= 3 THEN 'Champions (3+ orders)'
        WHEN frequency >= 2 AND r_score >= 3 THEN 'Repeat Regulars (2 orders)'
        WHEN frequency >= 2 AND r_score <= 2 THEN 'At-Risk Repeat Buyers'
        WHEN frequency = 1 AND r_score >= 3 THEN 'Recent One-Time Buyers'
        ELSE 'Lapsed One-Time Buyers'
    END AS segment,
    COUNT(user_id) AS customers,
    ROUND(AVG(frequency), 2) AS avg_orders,
    ROUND(AVG(monetary), 2) AS avg_ltv,
    ROUND(SUM(monetary), 2) AS total_revenue,
    ROUND(SUM(monetary) * 100.0 / SUM(SUM(monetary)) OVER (), 2) AS revenue_share_pct
FROM scored
GROUP BY segment
ORDER BY total_revenue DESC;
