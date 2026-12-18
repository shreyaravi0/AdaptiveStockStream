"""Offline end-to-end demo: (synthetic | downloaded) data -> pipeline -> evaluation -> files for the dashboard.
    python run_demo.py                 # synthetic data, no network / Kafka needed
    python run_demo.py --real          # use data/raw/*.csv from `python -m common.download`
"""
import argparse, json
import pandas as pd
from common import synthetic
from common.config import OUT_DIR, SYMBOLS, WINDOW_SECONDS, BUDGET_PER_SYMBOL
from common.data import load_events
from common.pipeline import Pipeline
from analytics.evaluation import evaluate_all

ap = argparse.ArgumentParser()
ap.add_argument("--real", action="store_true"); ap.add_argument("--n", type=int, default=1950)
ap.add_argument("--window", type=int, default=WINDOW_SECONDS); ap.add_argument("--budget", type=int, default=BUDGET_PER_SYMBOL)
a = ap.parse_args()

if a.real:
    by_sym = load_events(); assert by_sym, "no data in data/raw - run: python -m common.download"
else:
    by_sym, _ = synthetic.generate(n=a.n)
stream = synthetic.interleave(by_sym)
pipe = Pipeline(symbols=sorted(by_sym), window_seconds=a.window, budget=a.budget).run(stream)

OUT_DIR.mkdir(parents=True, exist_ok=True)
w = lambda name, rows: open(OUT_DIR / name, "w").write("".join(json.dumps(r) + "\n" for r in rows))
w("processed.jsonl", pipe.processed); w("summary.jsonl", pipe.summaries); w("drift.jsonl", pipe.drifts)
w("windows.jsonl", pipe.engine.adaptive.log)
res = evaluate_all(pipe.processed_by_symbol(), pipe.summaries_by_method())
json.dump(res, open(OUT_DIR / "evaluation.json", "w"), indent=2)

print(f"events={len(pipe.processed)}  drift events={len(pipe.drifts)}  rejected={pipe.proc.stats}")
cols = ["retained_pct", "compression_ratio", "mae", "rmse", "extrema_recall", "spike_recall",
        "volume_anomaly_recall", "anom_f1", "fc_rmse_raw", "fc_rmse_summary", "fc_dir_acc_summary"]
print(pd.DataFrame({m: v["_mean"] for m, v in res.items()}).T[cols].round(4).to_string())
