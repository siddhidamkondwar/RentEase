import os
import logging
from pyspark.sql import SparkSession
from pyspark.sql.functions import from_json, col, to_timestamp, when, current_timestamp
from pyspark.sql.types import StructType, StructField, StringType

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_DIR = r"C:\rentease-ai\big_data\hdfs"
RAW_DIR = os.path.join(BASE_DIR, "raw")
PROCESSED_DIR = os.path.join(BASE_DIR, "processed")
CHECKPOINT_DIR = os.path.join(BASE_DIR, "checkpoints")
KAFKA_BOOTSTRAP = "localhost:9092"
KAFKA_TOPICS = "user.activity,rental.events,payment.events,wishlist.events"

event_schema = StructType([
    StructField("event_type", StringType(), True),
    StructField("timestamp", StringType(), True),
    StructField("payload", StringType(), True),
])

def create_spark_session():
    return (
        SparkSession.builder
        .appName("RentEaseAI-StreamProcessor")
        .master("local[2]")
        .config("spark.jars.packages", "org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.1")
        .config("spark.driver.memory", "1g")
        .config("spark.executor.memory", "1g")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )

def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    os.makedirs(CHECKPOINT_DIR, exist_ok=True)

    spark = create_spark_session()
    spark.sparkContext.setLogLevel("WARN")
    logger.info("Spark session created. Reading from Kafka...")

    raw_df = (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP)
        .option("subscribe", KAFKA_TOPICS)
        .option("startingOffsets", "latest")
        .option("failOnDataLoss", "false")
        .load()
    )

    parsed_df = (
        raw_df.select(
            col("topic"),
            col("partition"),
            col("offset"),
            col("timestamp").alias("kafka_timestamp"),
            from_json(col("value").cast("string"), event_schema).alias("data")
        ).select(
            col("topic"),
            col("partition"),
            col("offset"),
            col("kafka_timestamp"),
            col("data.event_type"),
            to_timestamp(col("data.timestamp")).alias("event_timestamp"),
            col("data.payload").alias("payload_raw"),
        )
    )

    enriched_df = (
        parsed_df
        .withColumn("is_valid",
            when(col("event_type").isNull(), False)
            .when(col("event_timestamp").isNull(), False)
            .otherwise(True)
        )
        .withColumn("processed_at", current_timestamp())
    )

    console_query = (
        enriched_df.writeStream
        .format("console")
        .option("truncate", False)
        .outputMode("append")
        .trigger(processingTime="10 seconds")
        .start()
    )

    raw_query = (
        parsed_df.writeStream
        .format("json")
        .option("path", RAW_DIR)
        .option("checkpointLocation", os.path.join(CHECKPOINT_DIR, "raw"))
        .partitionBy("topic")
        .outputMode("append")
        .trigger(processingTime="30 seconds")
        .start()
    )

    processed_query = (
        enriched_df.filter(col("is_valid") == True).writeStream
        .format("json")
        .option("path", PROCESSED_DIR)
        .option("checkpointLocation", os.path.join(CHECKPOINT_DIR, "processed"))
        .partitionBy("topic", "event_type")
        .outputMode("append")
        .trigger(processingTime="30 seconds")
        .start()
    )

    logger.info("All streaming queries started. Waiting for events...")
    logger.info("Press Ctrl+C to stop.")
    spark.streams.awaitAnyTermination()

if __name__ == "__main__":
    main()