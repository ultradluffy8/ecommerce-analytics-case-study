SELECT
    traffic_source,
    COUNT(*) AS total_sessions,
    SUM(viewed_product) AS product_views,
    SUM(added_to_cart) AS cart_adds,
    SUM(started_checkout) AS checkouts,
    SUM(purchased) AS purchases,
    ROUND(SUM(added_to_cart) * 100.0 / NULLIF(SUM(viewed_product), 0), 2) AS view_to_cart_pct,
    ROUND(SUM(started_checkout) * 100.0 / NULLIF(SUM(added_to_cart), 0), 2) AS cart_to_checkout_pct,
    ROUND(SUM(purchased) * 100.0 / NULLIF(SUM(started_checkout), 0), 2) AS checkout_to_purchase_pct,
    ROUND(SUM(purchased) * 100.0 / COUNT(*), 2) AS overall_cvr_pct
FROM sessions
GROUP BY traffic_source
ORDER BY total_sessions DESC;
