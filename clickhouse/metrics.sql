-- Конверсия "поиск -> просмотр товара" по дням
-- Числитель: поиски, после которых в той же сессии открыли товар из поиска
-- Знаменатель: все поиски

WITH searches AS (
    SELECT
        event_date,
        session_id,
        event_id
    FROM analytics.events
    WHERE event_name = 'search_performed'
),
views AS (
    SELECT DISTINCT session_id
    FROM analytics.events
    WHERE event_name = 'product_viewed' AND source = 'search'
)
SELECT
    s.event_date                              AS date,
    count()                                   AS searches,
    countIf(v.session_id != '')               AS searches_with_view,
    round(countIf(v.session_id != '') / count() * 100, 1) AS search_to_view_conversion_pct
FROM searches AS s
LEFT JOIN views AS v ON s.session_id = v.session_id
GROUP BY s.event_date
ORDER BY s.event_date;