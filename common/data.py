"""Yahoo Finance download, preprocessing, storage and conversion to events (Phase 2)."""
import time
import logging
from datetime import timezone
import numpy as np
import pandas as pd
from common.config import RAW_DIR, SYMBOLS

log = logging.getLogger("data")
COLS = ["Open", "High", "Low", "Close", "Volume"]


def fetch(symbol, period="5d", interval="1m", retries=3):
    """Fetch OHLCV from Yahoo Finance. Returns DataFrame or None (empty/failed).
    NOTE: Yahoo only serves 1m data for the last ~7-8 days."""
    import yfinance as yf
    for attempt in range(1, retries + 1):
        try:
            df = yf.Ticker(symbol).history(period=period, interval=interval, auto_adjust=False)
            if df is None or df.empty:
                log.warning("%s: empty response (attempt %d)", symbol, attempt)
            else:
                return df
        except Exception as exc:  # network / API errors
            log.warning("%s: API error %s (attempt %d)", symbol, exc, attempt)
        time.sleep(2 * attempt)
    return None


def preprocess(df):
    """Clean a raw Yahoo DataFrame: UTC index, dedupe, sort, fill/validate, typed columns."""
    df = df[COLS].copy()
    idx = pd.to_datetime(df.index)
    df.index = idx.tz_localize("UTC") if idx.tz is None else idx.tz_convert("UTC")
    df.index.name = "timestamp"
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df = df.apply(pd.to_numeric, errors="coerce")
    df[["Open", "High", "Low", "Close"]] = df[["Open", "High", "Low", "Close"]].ffill(limit=3)
    df["Volume"] = df["Volume"].fillna(0)
    df = df.dropna()
    bad = (df[["Open", "High", "Low", "Close"]] <= 0).any(axis=1) | (df["High"] < df["Low"])
    if bad.any():
        log.warning("dropping %d invalid rows", int(bad.sum()))
    df = df[~bad]
    df.columns = [c.lower() for c in df.columns]
    return df.astype({"open": "float64", "high": "float64", "low": "float64",
                      "close": "float64", "volume": "int64"})


def download_all(symbols=SYMBOLS, period="5d", interval="1m", raw_dir=RAW_DIR):
    """Download, keep the ORIGINAL data, then store the cleaned data per symbol."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    ok = {}
    for s in symbols:
        df = fetch(s, period, interval)
        if df is None:
            continue
        df.to_csv(raw_dir / f"{s}_original.csv")
        clean = preprocess(df)
        clean.to_csv(raw_dir / f"{s}.csv")
        ok[s] = len(clean)
        log.info("%s: %d rows saved", s, len(clean))
    return ok


def load_clean(symbol, raw_dir=RAW_DIR):
    df = pd.read_csv(raw_dir / f"{symbol}.csv", index_col=0, parse_dates=True)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    return df


def df_to_events(df, symbol):
    """DataFrame -> list of standard event dicts (JSON-serialisable)."""
    evs = []
    for ts, r in zip(df.index, df.itertuples(index=False)):
        evs.append({"symbol": symbol, "ts": ts.astimezone(timezone.utc).isoformat(),
                    "epoch": int(ts.timestamp()), "open": float(r.open), "high": float(r.high),
                    "low": float(r.low), "close": float(r.close), "volume": int(r.volume)})
    return evs


def load_events(symbols=SYMBOLS, raw_dir=RAW_DIR):
    return {s: df_to_events(load_clean(s, raw_dir), s) for s in symbols if (raw_dir / f"{s}.csv").exists()}
