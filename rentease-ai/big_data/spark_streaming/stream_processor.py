"""
RentEase AI - Spark Streaming Processor
Module 6: Kafka → PySpark Structured Streaming → Local HDFS Zones

Architecture:
  Kafka Topics → Spark Structured Streaming → Raw Zone → Processed Zone

HDFS Zones (simulated locally):
  data/raw/        → raw events as-is from Kafka (append only)
  data/processed/  → cleaned, validated, enriched events
  data/curated/    → aggregated data marts (built by ETL in Module 8)
"""

import os
import json
import logging
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    from_json, col, to_timestamp, lit,
    when, current_timestamp
)
from pyspark.sql.types import (
    StructType, StructField, StringType,
    DoubleType, TimestampType
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── Paths (simulated HDFS zones) ─────────────────────────────────────
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hdfs")
RAW_DIR = os.path.join(BASE_DIR, "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "processed")
CHECKPOINT_DIR = os.path.join(BASE_DIR, "checkpoints")

# ── Kafka config ─────────────────────────────────────────────────────
KAFKA_BOOTSTRAP = "localhost:9092"
KAFKA_TOPICS = "user.activity,rental.events,payment.events,wishlist.events"


def create_spark_session():
    return (
        SparkSession.builder
        .appName("RentEaseAI-StreamProcessor")
        .master("local[2]")          # use 2 CPU cores locally
        .config("spark.jars.packages",
                "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1")
        .config("spark.sql.streaming.checkpointLocation", CHECKPOINT_DIR)
        .config("spark.driver.memory", "1g")
        .config("spark.executor.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")  # keep low for laptop
        .getOrCreate()
    )


# ── Event schema (matches what producer.py publishes) ─────────────────
event_schema = StructType([
    StructField("event_type", StringType(), True),
    StructField("timestamp",  StringType(), True),
    StructField("payload",    StringType(), True),   # nested JSON as string
])


def read_kafka_stream(spark):
    return (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", KAFKA_TOPICS)
        .option("startingOffsets", "latest")
        .option("failOnDataLoss", "false")
        .load()
    )


def parse_events(raw_df):
    """
    Parse raw Kafka bytes into structured columns.
    Kafka gives us: key, value (bytes), topic, partition, offset, timestamp
    We decode value as JSON using our event_schema.
    """
    return (
        raw_df
        .select(
            col("topic"),
            col("partition"),
            col("offset"),
            col("timestamp").alias("kafka_timestamp"),
            from_json(col("value").cast("string"), event_schema).alias("data")
        )
        .select(
            col("topic"),
            col("partition"),
            col("offset"),
            col("kafka_timestamp"),
            col("data.event_type"),
            to_timestamp(col("data.timestamp")).alias("event_timestamp"),
            col("data.payload").alias("payload_raw"),
        )
    )


def add_quality_flags(parsed_df):
    """
    Data quality layer — flags bad records instead of dropping them.
    Interview point: we never throw away raw data; we flag and quarantine.
    """
    return parsed_df.withColumn(
        "is_valid",
        when(col("event_type").isNull(), False)
        .when(col("event_timestamp").isNull(), False)
        .otherwise(True)
    ).withColumn(
        "processed_at", current_timestamp()
    )


def write_raw_zone(parsed_df):
    """
    Raw zone: every event stored as-is, partitioned by topic.
    Append-only — never overwrite raw data.
    """
    return (
        parsed_df.writeStream
        .format("json")
        .option("path", os.path.join(RAW_DIR))
        .option("checkpointLocation", os.path.join(CHECKPOINT_DIR, "raw"))
        .partitionBy("topic")
        .outputMode("append")
        .trigger(processingTime="30 seconds")
        .start()
    )


def write_processed_zone(enriched_df):
    """
    Processed zone: only valid events, cleaned and enriched.
    This is what ML models and Hive tables read from.
    """
    valid_df = enriched_df.filter(col("is_valid") == True)
    return (
        valid_df.writeStream
        .format("json")
        .option("path", os.path.join(PROCESSED_DIR))
        .option("checkpointLocation", os.path.join(CHECKPOINT_DIR, "processed"))
        .partitionBy("topic", "event_type")
        .outputMode("append")
        .trigger(processingTime="30 seconds")
        .start()
    )


def write_console(enriched_df):
    """Console sink — for development/debugging only."""
    return (
        enriched_df.writeStream
        .format("console")
        .option("truncate", False)
        .outputMode("append")
        .trigger(processingTime="10 seconds")
        .start()
    )


def main():
    logger.info("Starting RentEase AI Spark Streaming Processor...")
    logger.info(f"Raw zone:       {RAW_DIR}")
    logger.info(f"Processed zone: {PROCESSED_DIR}")

    # Create output directories
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(CHECKPOINT_DIR, exist_ok=True)

    spark = create_spark_session()
    spark.sparkContext.setLogLevel("WARN")

    logger.info("Spark session created. Reading from Kafka...")

    raw_df = read_kafka_stream(spark)
    parsed_df = parse_events(raw_df)
    enriched_df = add_quality_flags(parsed_df)

    # Start all 3 sinks
    console_query   = write_console(enriched_df)
    raw_query       = write_raw_zone(parsed_df)
    processed_query = write_processed_zone(enriched_df)

    logger.info("All streaming queries started. Waiting for events...")
    logger.info("Press Ctrl+C to stop.")

    # Keep running until interrupted
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    main()
