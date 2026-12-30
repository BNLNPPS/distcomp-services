-- Index on the request time of BigMon's request log, doma_pandabigmon.all_requests_daily.
--
-- BigMon counts a sender's requests of the last hour before it serves a page
-- (core/middleware.py, TrafficControlMiddleware). Without this index each count
-- reads the whole table. Upstream's Oracle schema partitions the table by day
-- on qtime; its Postgres schema has an index on id only.
--
-- Run against panda_db as the table's owner, outside a transaction:
--   psql -v ON_ERROR_STOP=1 -f all_requests_daily_qtime_idx.sql
-- CONCURRENTLY leaves the table open to BigMon's writes. If the build fails it
-- leaves an invalid index of this name, to be dropped before another run.
-- Rollback: DROP INDEX CONCURRENTLY doma_pandabigmon.all_requests_daily_qtime_idx;

CREATE INDEX CONCURRENTLY all_requests_daily_qtime_idx
    ON doma_pandabigmon.all_requests_daily (qtime);

ANALYZE doma_pandabigmon.all_requests_daily;

SELECT i.indexrelid::regclass AS index, i.indisvalid AS valid,
       pg_size_pretty(pg_relation_size(i.indexrelid)) AS size
  FROM pg_index i
 WHERE i.indrelid = 'doma_pandabigmon.all_requests_daily'::regclass;
