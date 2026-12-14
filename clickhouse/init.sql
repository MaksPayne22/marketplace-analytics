CREATE DATABASE IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS analytics.events
(
    event_id           UUID,
    event_name         LowCardinality(String),   -- всего 5 уникальных значений -> сильно сжимает
    timestamp          DateTime,
    event_date         Date DEFAULT toDate(timestamp),  -- день для фильтрации и ORDER BY
    user_id            Nullable(String),         -- пусто у анонимов
    anonymous_id       String,
    session_id         String,
    device_type        LowCardinality(String),
    platform           LowCardinality(String),
    search_query       String,
    results_count      Nullable(UInt32),
    category_id        LowCardinality(Nullable(String)),
    filters_used       String,
    product_id         String,
    source             LowCardinality(Nullable(String)),
    registration_method LowCardinality(Nullable(String)),
    price              Nullable(UInt32)
)
ENGINE = MergeTree
ORDER BY (event_date, event_name, anonymous_id);