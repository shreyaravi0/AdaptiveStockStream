"""Streaming performance benchmark (Phase 7 step 32 and Phase 8 stress test), offline & Kafka-free.
Measures throughput, per-event latency percentiles, CPU time and peak memory for each algorithm."""
import time, json, argparse, tracemalloc
import numpy as np
from common import synthetic
from common.config import OUT_DIR
from processor.stream_processor import EventProcessor
from summariser.summary_service import SummaryEngine, ALL_METHODS


def bench(stream, methods, budget=12, window=3600, drift=True):
    syms = sorted({e["symbol"] for e in stream})
    proc = EventProcessor()
    processed = [p for p in (proc.handle(e) for e in stream) if p]
    eng = SummaryEngine(symbols=syms, window_seconds=window, budget=budget, methods=methods, drift=drift)
    lat, kept = [], 0
    tracemalloc.start()
    c0, w0 = time.process_time(), time.perf_counter()
    for p in processed:
        t = time.perf_counter()
        r, _ = eng.handle(p)
        lat.append(time.perf_counter() - t); kept += len(r)
    kept += len(eng.flush())
    wall, cpu = time.perf_counter() - w0, time.process_time() - c0
    _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
    lat = np.array(lat) * 1e6
    return {"methods": "+".join(methods), "events": len(processed), "retained": kept,
            "throughput_eps": len(processed) / wall, "lat_us_p50": float(np.percentile(lat, 50)),
            "lat_us_p95": float(np.percentile(lat, 95)), "lat_us_p99": float(np.percentile(lat, 99)),
            "cpu_util_pct": 100 * cpu / wall, "peak_mem_mb": peak / 2**20}


def run(n=1950, seed=7):
    from summariser.drift import make_adwin; make_adwin()      # warm-up: exclude lazy river import from timings
    base, _ = synthetic.generate(n=n, seed=seed)
    stream = synthetic.interleave(base)
    out = {"per_algorithm": [], "budget_sweep": [], "scale_sweep": []}
    for m in ALL_METHODS:                                   # all algorithms, drift detection off -> isolates the algorithm
        out["per_algorithm"].append(dict(bench(stream, (m,), drift=False), algorithm=m))
    for b in (6, 12, 24, 48):                               # retention budgets (adaptive, with drift)
        out["budget_sweep"].append(dict(bench(stream, ("adaptive",), budget=b), budget=b))
    for k in (5, 20, 50):                                   # more concurrent stock streams (stress)
        syms = tuple(f"S{i:03d}" for i in range(k))
        b2, _ = synthetic.generate(symbols=syms, n=n // 2, seed=seed)
        out["scale_sweep"].append(dict(bench(synthetic.interleave(b2), ("adaptive",)), n_symbols=k))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1950)
    res = run(ap.parse_args().n)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    json.dump(res, open(OUT_DIR / "benchmark.json", "w"), indent=2)
    for k, rows in res.items():
        print(f"\n== {k}")
        for r in rows:
            print({a: (round(b, 2) if isinstance(b, float) else b) for a, b in r.items()})
