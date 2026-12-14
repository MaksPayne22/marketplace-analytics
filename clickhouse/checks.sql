-- С помощью kimi навайбкодил эти запросы + 1 доп

-- 1. Некорректные временные метки:
-- Ожидаем: 0 строк.
SELECT count() AS bad_timestamps
FROM analytics.events
WHERE timestamp < '2026-10-01 00:00:00'
   OR timestamp > now();

-- 2. Обязательные поля заполнены.
SELECT
    countIf(event_name = '')        AS empty_event_name,
    countIf(isNull(timestamp))      AS null_timestamp,
    countIf(anonymous_id = '')      AS empty_anonymous_id,
    countIf(session_id = '')        AS empty_session_id,
    countIf(device_type = '')       AS empty_device_type,
    countIf(platform = '')          AS empty_platform
FROM analytics.events;

-- 3. Дубликаты: одно и то же event_id встречается дважды.
-- Ожидаем: ~405 дубликатов (4% — мы их добавили с ИИ при параметре скриптаа).
SELECT
    total_rows,
    uniq_rows,
    total_rows - uniq_rows AS duplicate_rows,
    round((total_rows - uniq_rows) / total_rows * 100, 1) AS dup_pct
FROM
(
    SELECT count() AS total_rows, uniqExact(event_id) AS uniq_rows
    FROM analytics.events
);

-- 4. Согласованность метрики с сырыми логами:
--    пересчитываем конверсию одним запросом по сырым данным
--    и сравниваем с запросом из metrics.sql на одном дне.
-- Ожидаем: обе цифры совпадают.
SELECT
    '2026-10-05' AS day,
    countIf(has_view) AS searches_with_view,
    count() AS searches,
    round(countIf(has_view) / count() * 100, 1) AS conversion_pct
FROM
(
    SELECT
        s.event_id,
        NOT empty(v.session_id) AS has_view
    FROM
    (
        SELECT event_id, session_id
        FROM analytics.events
        WHERE event_name = 'search_performed' AND event_date = '2026-10-05'
    ) AS s
    LEFT JOIN
    (
        SELECT DISTINCT session_id
        FROM analytics.events
        WHERE event_name = 'product_viewed' AND source = 'search'
    ) AS v ON s.session_id = v.session_id
);

-- 5. Связность: у каждого product_viewed с source='search'
--    есть поиск в той же сессии (иначе атрибуция бессмысленна).
-- Ожидаем: 0 "осиротевших" просмотров.
SELECT count() AS orphan_views
FROM
(
    SELECT v.session_id
    FROM
    (
        SELECT DISTINCT session_id
        FROM analytics.events
        WHERE event_name = 'product_viewed' AND source = 'search'
    ) AS v
    LEFT JOIN
    (
        SELECT DISTINCT session_id
        FROM analytics.events
        WHERE event_name = 'search_performed'
    ) AS s ON v.session_id = s.session_id
    WHERE s.session_id = ''
);

-- 6. Пропущенные опциональные поля — их НЕ должно быть ноль,
--    мы закладывали ~5% (это нормальное состояние, а не ошибка).
SELECT
    countIf(event_name = 'search_performed' AND isNull(category_id)) AS searches_without_category,
    countIf(event_name = 'product_created' AND isNull(price))          AS listings_without_price
FROM analytics.events;

