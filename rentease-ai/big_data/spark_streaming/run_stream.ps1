# RentEase AI - Run Spark Streaming Job
# Run this from: C:\rentease-ai\big_data\spark_streaming\
# Make sure venv is activated and Kafka is running first

Write-Host "Starting RentEase AI Spark Streaming..." -ForegroundColor Green
Write-Host "Make sure Kafka is running (docker ps) before starting" -ForegroundColor Yellow

$env:PYSPARK_PYTHON = "python"
$env:PYSPARK_DRIVER_PYTHON = "python"

python stream_processor.py
