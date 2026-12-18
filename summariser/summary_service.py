"""Summarisation engine + Kafka service: processed-ticks -> summary-ticks / drift-events (Phases 4-6)."""
import json, math, os, time, signal, logging, argparse
from collections import deque
from common.config import (BOOTSTRAP, PROCESSED_TOPIC, SUMMARY_TOPIC, DRIFT_TOPIC, OUT_DIR, SYMBOLS,
                           WINDOW_SECONDS, BUDGET_PER_SYMBOL, BAR_SECONDS)
from summariser.baselines import UniformSampler, ReservoirSampler, OHLCAggregator
from summariser.adaptive import AdaptiveManager
from summariser.drift import DriftBank

log = logging.getLogger("summariser")
ALL_METHODS = ("uniform", "reservoir", "ohlc", "adaptive")


class SummaryEngine:
    """Runs the chosen summarisers (equal retention budgets) plus drift detection on processed events."""
    def __init__(self, symbols=SYMBOLS, window_seconds=WINDOW_SECONDS, budget=BUDGET_PER_SYMBOL,
                 bar_seconds=BAR_SECONDS, methods=ALL_METHODS, drift=True, seed=0, **adaptive_kw):
        self.methods, self.ws, self.budget = tuple(methods), window_seconds, budget
        self.every_n = max(1, math.ceil(window_seconds / bar_seconds / budget))      # uniform: ~budget / window
        self.bar_sec = max(bar_seconds, window_seconds // budget)                   # ohlc: ~budget bars / window
        self.seed = seed
        self.base = {m: {} for m in methods if m != "adaptive"}
        self.adaptive = AdaptiveManager(symbols, window_seconds, budget, **adaptive_kw) if "adaptive" in methods else None
        self.drift = {} if drift else None

    def _baseline(self, m, sym):
        d = self.base[m]
        if sym not in d:
            d[sym] = (UniformSampler(self.every_n) if m == "uniform" else
                      ReservoirSampler(self.ws, self.budget, seed=hash((self.seed, sym)) & 0xFFFF) if m == "reservoir"
                      else OHLCAggregator(self.bar_sec))
        return d[sym]

    def handle(self, p):
        """Returns (summary_records, drift_events) emitted by this event."""
        recs, sym = [], p["symbol"]
        for m in self.base:
            recs += self._baseline(m, sym).process(p)
        drifts = []
        if self.drift is not None:
            if sym not in self.drift:
                self.drift[sym] = DriftBank(sym)

            drifts = self.drift[sym].update(p)
        if self.adaptive:
            recs += self.adaptive.process(p)
            if drifts:
                self.adaptive.on_drift(p)
        return recs, drifts

    def flush(self):
        recs = []
        for m, d in self.base.items():
            for s in d.values():
                recs += s.flush_partial() if m == "ohlc" else s.flush()
        if self.adaptive:
            recs += self.adaptive.flush()
        return recs


def _p(vals, q):
    v = sorted(vals)
    return v[min(int(len(v) * q), len(v) - 1)] if v else 0.0


def main():
    import psutil
    from confluent_kafka import Consumer, Producer, KafkaError
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="summariser")
    ap.add_argument("--window", type=int, default=WINDOW_SECONDS)
    ap.add_argument("--budget", type=int, default=BUDGET_PER_SYMBOL)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fproc, fsum, fdr, fwin = (open(OUT_DIR / n, "a") for n in
                              ("processed.jsonl", "summary.jsonl", "drift.jsonl", "windows.jsonl"))
    cons = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": a.group, "auto.offset.reset": "earliest"})
    prod = Producer({"bootstrap.servers": BOOTSTRAP, "linger.ms": 20})
    cons.subscribe([PROCESSED_TOPIC])
    eng = SummaryEngine(window_seconds=a.window, budget=a.budget)
    proc = psutil.Process()
    lat, counts, raw_n, t0, last_m, logged = deque(maxlen=5000), {m: 0 for m in ALL_METHODS}, 0, time.time(), 0, 0
    run = [True]
    signal.signal(signal.SIGINT, lambda *_: run.__setitem__(0, False))
    signal.signal(signal.SIGTERM, lambda *_: run.__setitem__(0, False))

    def emit(recs, drifts):
        for r in recs:
            counts[r["method"]] += 1
            s = json.dumps(r); fsum.write(s + "\n")
            prod.produce(SUMMARY_TOPIC, key=r["symbol"], value=s)
        for d in drifts:
            s = json.dumps(d); fdr.write(s + "\n"); prod.produce(DRIFT_TOPIC, key=d["symbol"], value=s)

    def lag():
        total = 0
        for tp in cons.assignment():
            lo, hi = cons.get_watermark_offsets(tp, timeout=2)
            pos = cons.position([tp])[0].offset
            total += max(hi - (pos if pos >= 0 else lo), 0)
        return total

    def write_metrics():
        w = [l for l in eng.adaptive.log if l["type"] == "window"]
        json.dump({"updated": time.time(), "raw_events": raw_n, "retained": counts,
                   "compression": {m: (raw_n / c if c else None) for m, c in counts.items()},
                   "throughput_eps": raw_n / max(time.time() - t0, 1e-9),
                   "latency_ms_p50": 1000 * _p(lat, .5), "latency_ms_p99": 1000 * _p(lat, .99),
                   "consumer_lag": lag(), "cpu_percent": proc.cpu_percent(), "rss_mb": proc.memory_info().rss / 2**20,
                   "budget_utilisation": (sum(x["utilisation"] for x in w[-50:]) / max(len(w[-50:]), 1))},
                  open(OUT_DIR / "metrics.json", "w"))

    try:
        while run[0]:
            msg = cons.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("%s", msg.error())
                continue
            try:
                p = json.loads(msg.value())
            except (ValueError, TypeError):
                continue
            t = time.perf_counter()
            recs, drifts = eng.handle(p)
            lat.append(time.perf_counter() - t)
            raw_n += 1
            fproc.write(json.dumps(p) + "\n")
            emit(recs, drifts)
            if raw_n % 200 == 0:
                for f in (fproc, fsum, fdr):
                    f.flush()
                for rec in eng.adaptive.log[logged:]:
                    fwin.write(json.dumps(rec) + "\n")
                logged = len(eng.adaptive.log); fwin.flush()
            if time.time() - last_m > 2:
                write_metrics(); last_m = time.time()
            prod.poll(0)
    finally:
        emit(eng.flush(), [])
        for rec in eng.adaptive.log[logged:]:
            fwin.write(json.dumps(rec) + "\n")
        write_metrics(); prod.flush(10); cons.close()
        for f in (fproc, fsum, fdr, fwin):
            f.close()


if __name__ == "__main__":
    main()
