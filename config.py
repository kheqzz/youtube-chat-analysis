"""
Configuration settings for YouTube Live Chat Replay Scraper.
"""

import os
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).parent

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
METADATA_DIR = DATA_DIR / "metadata"

# Ensure directories exist
for directory in [RAW_DIR, PROCESSED_DIR, METADATA_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

# File paths
RAW_DATA_FILE = RAW_DIR / "chat.jsonl"
ALL_EVENTS_CSV = PROCESSED_DIR / "chat_all.csv"
ALL_EVENTS_PARQUET = PROCESSED_DIR / "chat_all.parquet"
TEXT_EVENTS_CSV = PROCESSED_DIR / "chat_text.csv"
TEXT_EVENTS_PARQUET = PROCESSED_DIR / "chat_text.parquet"
METADATA_FILE = METADATA_DIR / "video_metadata.json"
VALIDATION_REPORT_FILE = METADATA_DIR / "validation_report.json"
EXTRACTION_LOG_FILE = METADATA_DIR / "extraction_log.json"

# Extraction settings
MAX_MESSAGES = None  # None for all messages, set to integer for testing
RETRY_TIMEOUT = 30  # Seconds between retries
MAX_ATTEMPTS = 15  # Maximum retry attempts
INACTIVITY_TIMEOUT = 30  # Seconds of inactivity before timeout
BUFFER_SIZE = 4096  # Buffer size for streaming

# Normalization schema
NORMALIZED_SCHEMA = {
    "message_id": str,
    "message": str,
    "message_type": str,
    "timestamp": int,  # Unix timestamp in milliseconds
    "time_in_seconds": float,
    "author_id": str,
    "author_name": str,
    "author_badges": str,  # JSON string
    "amount": float,
    "currency": str,
    "raw": str,  # Original JSON payload
}

# Required fields for validation
REQUIRED_FIELDS = ["message_id", "message_type", "timestamp"]

# Event types to include in text-only dataset
TEXT_EVENT_TYPES = [
    "text_message",
    "super_chat",
    "super_sticker",
    "membership_milestone",
    "paid_message",
]

# Validation thresholds
MAX_TIMESTAMP_DIFF = 3600 * 24 * 30  # 30 days in seconds
MIN_TIMESTAMP = 946684800000  # 2000-01-01 in milliseconds

# Export settings
CSV_ENCODING = "utf-8"
PARQUET_COMPRESSION = "snappy"
CHUNK_SIZE = 10000  # Number of rows per processing chunk

# Logging
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"