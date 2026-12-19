WITH clean_orders AS (
    SELECT
        user_id,
        SUBSTR(order_date, 1, 7) AS order_month,
        CAST(SUBSTR(order_date, 1, 4) AS INT) * 12 + CAST(SUBSTR(order_date, 6, 2) AS INT) AS ym_num
    FROM orders
    WHERE status = 'Delivered'
      AND net_amount > 0
      AND shipped_date >= order_date
      AND delivered_date >= shipped_date
),
first_purchase AS (
    SELECT
        user_id,
        MIN(order_month) AS cohort_month,
        MIN(ym_num) AS cohort_ym
    FROM clean_orders
    GROUP BY user_id
),
cohort_activity AS (
    SELECT
        f.cohort_month,
        (c.ym_num - f.cohort_ym) AS month_idx,
        COUNT(DISTINCT c.user_id) AS active_users
    FROM first_purchase f
    JOIN clean_orders c ON f.user_id = c.user_id
    WHERE f.cohort_month BETWEEN '2024-01' AND '2024-12'
      AND (c.ym_num - f.cohort_ym) BETWEEN 0 AND 12
    GROUP BY f.cohort_month, (c.ym_num - f.cohort_ym)
),
cohort_sizes AS (
    SELECT cohort_month, active_users AS cohort_size
    FROM cohort_activity
    WHERE month_idx = 0
)
SELECT
    a.cohort_month,
    s.cohort_size,
    a.month_idx,
    a.active_users,
    ROUND(a.active_users * 100.0 / s.cohort_size, 2) AS retention_pct
FROM cohort_activity a
JOIN cohort_sizes s ON a.cohort_month = s.cohort_month
ORDER BY a.cohort_month, a.month_idx;
