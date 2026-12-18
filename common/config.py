"""Central configuration (override with environment variables)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
SYMBOLS = ["AAPL", "MSFT", "JPM", "XOM", "TSLA"]

RAW_TOPIC = "raw-ticks"
PROCESSED_TOPIC = "processed-ticks"
SUMMARY_TOPIC = "summary-ticks"
DRIFT_TOPIC = "drift-events"

RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "out"

# Summarisation settings
WINDOW_SECONDS = int(os.getenv("WINDOW_SECONDS", 3600))     # observation window
BUDGET_PER_SYMBOL = int(os.getenv("BUDGET_PER_SYMBOL", 12))  # retained events / symbol / window
BAR_SECONDS = int(os.getenv("BAR_SECONDS", 60))              # raw bar interval (1m data)
