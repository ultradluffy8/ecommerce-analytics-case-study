SELECT
    COUNT(*) AS total_sessions,
    SUM(CASE WHEN user_id IS NULL THEN 1 ELSE 0 END) AS guest_sessions,
    ROUND(SUM(CASE WHEN user_id IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS guest_pct
FROM sessions;
