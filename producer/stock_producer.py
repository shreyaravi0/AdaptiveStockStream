"""Kafka producer for raw stock ticks (Phase 1 step 4, Phase 2 steps 10 and 14).

  python -m producer.stock_producer --mode sample                 # one hard-coded AAPL event
  python -m producer.stock_producer --mode replay --speed 600     # replay downloaded history
  python -m producer.stock_producer --mode live --interval 60     # periodically fetch from Yahoo Finance
"""
import json, time, logging, argparse, signal
from confluent_kafka import Producer
from common.config import BOOTSTRAP, RAW_TOPIC, SYMBOLS, OUT_DIR
from producer.historical_replay import replay

log = logging.getLogger("producer")
stats = {"sent": 0, "delivered": 0, "failed": 0, "per_symbol": {}}


def on_delivery(err, msg):
    if err is not None:
        stats["failed"] += 1; log.error("delivery failed: %s", err)
    else:
        stats["delivered"] += 1


def make_producer():
    return Producer({"bootstrap.servers": BOOTSTRAP, "acks": "all", "enable.idempotence": True,
                     "linger.ms": 20, "batch.num.messages": 1000, "compression.type": "lz4"})


def publish(p, ev):
    ev = dict(ev, produced_at=time.time())                              # for end-to-end latency
    while True:
        try:
            p.produce(RAW_TOPIC, key=ev["symbol"], value=json.dumps(ev), on_delivery=on_delivery)
            break
        except BufferError:                                             # local queue full -> back-pressure
            p.poll(0.5)
    stats["sent"] += 1
    stats["per_symbol"][ev["symbol"]] = stats["per_symbol"].get(ev["symbol"], 0) + 1
    p.poll(0)


def sample_event():
    return {"symbol": "AAPL", "ts": "2025-01-06T14:30:00+00:00", "epoch": 1736173800,
            "open": 189.5, "high": 190.1, "low": 189.3, "close": 189.9, "volume": 120345}


def live_loop(p, symbols, interval, run):
    """Periodic fetching mode: publish only bars newer than those already sent."""
    from common.data import fetch, preprocess, df_to_events
    last = {}
    while run[0]:
        for s in symbols:
            df = fetch(s, period="1d", interval="1m", retries=2)
            if df is None:
                continue
            for ev in df_to_events(preprocess(df), s):
                if ev["epoch"] > last.get(s, 0):
                    publish(p, ev); last[s] = ev["epoch"]
        p.flush(5)
        for _ in range(int(interval)):
            if not run[0]:
                break
            time.sleep(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["sample", "replay", "live"], default="sample")
    ap.add_argument("--symbols", nargs="+", default=SYMBOLS)
    ap.add_argument("--speed", type=float, default=60.0, help="replay speed multiplier (0 = max)")
    ap.add_argument("--fixed-interval", type=float, default=None)
    ap.add_argument("--interval", type=float, default=60, help="live fetch period (s)")
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    p, run = make_producer(), [True]
    signal.signal(signal.SIGINT, lambda *_: run.__setitem__(0, False))
    try:
        if a.mode == "sample":
            publish(p, sample_event())
        elif a.mode == "replay":
            for ev in replay(a.symbols, a.speed, a.fixed_interval, a.limit):
                if not run[0]:
                    break
                publish(p, ev)
        else:
            live_loop(p, a.symbols, a.interval, run)
    finally:
        p.flush(30)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        json.dump(stats, open(OUT_DIR / "producer_stats.json", "w"))     # used by ingestion_check
        log.info("producer stats: %s", stats)


if __name__ == "__main__":
    main()
