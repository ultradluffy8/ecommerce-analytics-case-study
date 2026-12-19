SELECT
    COUNT(*) AS total_orders,
    SUM(CASE WHEN shipped_date < order_date THEN 1 ELSE 0 END) AS shipped_before_order,
    SUM(CASE WHEN delivered_date < shipped_date THEN 1 ELSE 0 END) AS delivered_before_shipped,
    SUM(CASE WHEN net_amount <= 0 THEN 1 ELSE 0 END) AS zero_or_negative_orders
FROM orders;
