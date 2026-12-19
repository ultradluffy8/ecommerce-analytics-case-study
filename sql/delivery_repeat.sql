WITH ordered_deliveries AS (
    SELECT
        order_id,
        user_id,
        order_date,
        net_amount,
        CASE WHEN delivered_date > promised_delivery_date THEN 'Late' ELSE 'On-Time' END AS delivery_status,
        LEAD(order_date) OVER (PARTITION BY user_id ORDER BY order_date, order_id) AS next_order_date
    FROM orders
    WHERE status = 'Delivered'
      AND net_amount > 0
      AND shipped_date >= order_date
      AND delivered_date >= shipped_date
)
SELECT
    delivery_status,
    COUNT(*) AS eligible_orders,
    SUM(
        CASE
            WHEN next_order_date IS NOT NULL
             AND (JULIANDAY(next_order_date) - JULIANDAY(order_date)) <= 90
            THEN 1 ELSE 0
        END
    ) AS repeat_within_90d,
    ROUND(
        SUM(
            CASE
                WHEN next_order_date IS NOT NULL
                 AND (JULIANDAY(next_order_date) - JULIANDAY(order_date)) <= 90
                THEN 1 ELSE 0
            END
        ) * 100.0 / COUNT(*),
        2
    ) AS repeat_rate_90d_pct,
    ROUND(AVG(net_amount), 2) AS avg_order_value
FROM ordered_deliveries
WHERE order_date <= '2025-10-02'
GROUP BY delivery_status
ORDER BY delivery_status DESC;
