-- Runs automatically ONCE, when the PostgreSQL data volume is first created
-- (see the sql/init mount in docker-compose.yml).

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS features;
CREATE SCHEMA IF NOT EXISTS results;

COMMENT ON SCHEMA raw      IS 'Kaggle source tables loaded as-is from Parquet; never modified after loading.';
COMMENT ON SCHEMA features IS 'Model features, one row per case_id, built by the SQL in sql/features/.';
COMMENT ON SCHEMA results  IS 'Splits, predictions, metrics and API logs; the source for Power BI.';