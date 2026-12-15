"""S3 원본 JSON을 도시/날짜 단위 Parquet으로 정제한다."""

import sys

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql.functions import arrays_zip, col, explode

args = getResolvedOptions(sys.argv, ["JOB_NAME", "RAW_PATH", "PROCESSED_PATH"])

sc = SparkContext()
glue_context = GlueContext(sc)
spark = glue_context.spark_session
job = Job(glue_context)
job.init(args["JOB_NAME"], args)

raw = spark.read.json(args["RAW_PATH"])

daily = raw.select(
    "city",
    "payload.daily.time",
    "payload.daily.temperature_2m_max",
    "payload.daily.temperature_2m_min",
    "payload.daily.precipitation_sum",
)

zipped = daily.select(
    "city",
    explode(
        arrays_zip(
            "time",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_sum",
        )
    ).alias("day"),
)

flat = zipped.select(
    "city",
    col("day.time").alias("date"),
    col("day.temperature_2m_max").cast("double").alias("temp_max"),
    col("day.temperature_2m_min").cast("double").alias("temp_min"),
    col("day.precipitation_sum").cast("double").alias("precipitation"),
).filter(col("date").isNotNull())

flat.write.mode("overwrite").partitionBy("date").parquet(args["PROCESSED_PATH"])

job.commit()
