-- 버킷 이름을 본인 환경에 맞게 변경하세요.
CREATE EXTERNAL TABLE IF NOT EXISTS weather (
  city STRING,
  temp_max DOUBLE,
  temp_min DOUBLE,
  precipitation DOUBLE
)
PARTITIONED BY (date STRING)
STORED AS PARQUET
LOCATION 's3://dongmin-weather-pipeline-2026/processed/weather/';

MSCK REPAIR TABLE weather;
