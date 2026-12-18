# Adaptive Stock Stream
Adaptive information-preserving summarisation for resource-constrained data streams
(Kafka + Yahoo Finance). Implements Phases 1–10 of the checklist.

## Quick start (no Kafka, no network) – verifies the whole algorithmic stack
```bash
pip install -r requirements.txt
python -m pytest -q tests                # 13 unit / integration tests
python run_demo.py                       # synthetic data -> features -> 4 summarisers -> drift -> evaluation
python -m analytics.benchmark            # throughput / latency / CPU / memory / budget + scale sweeps
streamlit run dashboard/app.py           # dashboard reads data/out/*
```
Use real data offline: `python -m common.download --period 5d --interval 1m && python run_demo.py --real`
(Yahoo serves 1-minute bars for only the last ~7–8 days; use `--interval 5m/15m/1h` for longer history
and set `BAR_SECONDS` accordingly.)

## Kafka run (macOS / Homebrew)
```bash
./scripts/phase1_setup.sh                                    # Phase 1: brew, venv, deps, topics (1 partition)
python -m producer.stock_producer --mode sample              # Phase 1: one AAPL event
python -m consumer.stock_consumer --topic raw-ticks --max 5
python -m common.download                                    # Phase 2: download + clean + store 5 stocks
python scripts/create_topics.py --partitions 5               # Phase 2: grow raw-ticks partitions
python -m processor.stream_processor &                       # Phase 3: raw-ticks -> processed-ticks
python -m summariser.summary_service &                       # Phases 4-6: -> summary-ticks, drift-events, data/out/*
python -m producer.stock_producer --mode replay --speed 600  # or --mode live --interval 60
python -m analytics.ingestion_check                          # counts, dups, ordering, key->partition, lag
streamlit run dashboard/app.py                               # tick "Auto-refresh"
```
Console check from the checklist: `kafka-console-consumer --bootstrap-server localhost:9092 --topic raw-ticks --from-beginning`.
`./scripts/run_pipeline.sh` runs the whole thing (Phase 10, step 39).

## Phase → file map
| Phase | Files |
|---|---|
| 1 Kafka pipeline | `scripts/phase1_setup.sh`, `scripts/create_topics.py`, `producer/stock_producer.py`, `consumer/stock_consumer.py` |
| 2 Ingestion | `common/data.py` (fetch/clean/store), `common/download.py`, `producer/historical_replay.py`, `producer/stock_producer.py` (`replay` / `live` modes), `analytics/ingestion_check.py` |
| 3 Stream processing | `processor/features.py` (returns, rolling mean/std, EWMA vol, volume MA & z-score, RSI, SMA), `processor/stream_processor.py` (validation, per-symbol state, duplicates/out-of-order) |
| 4 Baselines | `summariser/baselines.py` (uniform, reservoir, OHLC) |
| 5 Adaptive | `summariser/adaptive.py` (importance score, pinned boundaries/extrema, bounded heap, `BudgetAllocator`) |
| 6 Drift | `summariser/drift.py` (ADWIN via River, Page-Hinkley), wiring in `summariser/summary_service.py` |
| 7 Evaluation | `analytics/evaluation.py`, `analytics/benchmark.py`, `common/synthetic.py` |
| 8 Constraints | `docker/Dockerfile`, `docker-compose.yml` (cpus / mem_limit), `analytics/benchmark.py` scale sweep |
| 9 Dashboard | `dashboard/app.py` |
| 10 Integration | `common/pipeline.py`, `run_demo.py`, `scripts/run_pipeline.sh`, `tests/` |

## Algorithm in brief
* **Budget**: per window (default 1 h) each stock may keep ≤ `BUDGET_PER_SYMBOL` events (default 12 → ~5x compression);
  global budget = 12 × #stocks, 15 % held as a drift reserve.
* **Score** = 0.35·|return|/σ_prev + 0.10·relative volatility + 0.25·volume anomaly + 0.30·local curvature (+ drift transition bonus).
* **Retention**: window open/close and window max/min are always kept; remaining slots go to the highest scores (bounded min-heap).
* **Budget allocation**: water-filling over relative volatility with per-stock floor (½ equal share) and cap (2× equal share).
* **Drift**: ADWIN on |return| regime, Page-Hinkley on volume surge, per stock. On drift: extra slots from the reserve (≤ half the reserve per stock), boosted allocation decaying over 3 windows, score bonus for 10 events.

## Fair-comparison notes (read before quoting results)
* Baselines get the same per-window budget: uniform = every 5th, reservoir = 12/window, OHLC = 12 bars/window (5-min bars).
  Partial windows (end of session) make retained counts differ slightly – always report `retained_pct`.
* OHLC is credited with the 4 observations each bar represents (open/high/low/close) for extrema/spike recall – generous to OHLC.
* Anomaly-detection F1 uses a detector run on the raw stream as reference (for real data there are no ground-truth labels);
  summary detectors work on gap-normalised returns between retained points and are matched by interval.
* Forecasting = ridge AR(5) on log-returns, trained on raw vs. interpolated-summary series, tested on raw (last 30 %).
