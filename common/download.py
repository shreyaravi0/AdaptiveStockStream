"""CLI: download + preprocess Yahoo Finance data.   python -m common.download --period 5d --interval 1m"""
import argparse, logging
from common.config import SYMBOLS
from common.data import download_all

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbols", nargs="+", default=SYMBOLS)
    ap.add_argument("--period", default="5d")        # 1m data: max ~7-8 days. Use 5m/15m/1h for longer history
    ap.add_argument("--interval", default="1m")
    a = ap.parse_args()
    print(download_all(a.symbols, a.period, a.interval))
