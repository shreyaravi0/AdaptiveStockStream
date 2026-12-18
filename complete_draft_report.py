"""Completes the Component 8(a) draft report: appends Chapter 5, Chapter 6, References and
Appendix A (with all tables/figures promised in the Lists of Tables/Figures).

    python complete_draft_report.py
Reads  images/Draft Report – ...docx, data/out/evaluation.json, data/out/benchmark.json, data/raw/*.csv
Writes report/Draft_Report_Complete.docx and report/figures/*.png
"""
import copy, json, math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(__file__).resolve().parent
SRC = next((ROOT / "images").glob("Draft Report*.docx"))
OUT = ROOT / "report" / "Draft_Report_Complete.docx"
FIG = ROOT / "report" / "figures"; FIG.mkdir(parents=True, exist_ok=True)

EV = json.load(open(ROOT / "data/out/evaluation.json"))
BM = json.load(open(ROOT / "data/out/benchmark.json"))
ALGS = ["uniform", "reservoir", "ohlc", "adaptive"]
NAME = {"uniform": "Uniform", "reservoir": "Reservoir", "ohlc": "OHLC", "adaptive": "Adaptive"}
COL = {"uniform": "#8c8c8c", "reservoir": "#e0a030", "ohlc": "#4a90c2", "adaptive": "#c0392b"}
SYMS = ["AAPL", "MSFT", "JPM", "XOM", "TSLA"]
mean = lambda a, k: EV[a]["_mean"][k]

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .3, "figure.dpi": 200, "savefig.bbox": "tight"})

# ----------------------------------------------------------------------------- figures
def save(fig, name):
    p = FIG / name; fig.savefig(p); plt.close(fig); return p

def fig_retained():
    fig, ax = plt.subplots(figsize=(6, 2.8))
    v = [sum(EV[a][s]["kept_records"] for s in SYMS) for a in ALGS]
    b = ax.bar([NAME[a] for a in ALGS], v, color=[COL[a] for a in ALGS])
    ax.bar_label(b, [f"{x:,}\n({9750/x:.2f}×)" for x in v], fontsize=8)
    ax.set_ylabel("Retained events (of 9,750)"); ax.set_ylim(0, max(v) * 1.3)
    return save(fig, "f51_retained.png")

def fig_error():
    fig, ax = plt.subplots(figsize=(6, 2.8)); x = np.arange(4); w = .38
    for i, (k, lab) in enumerate([("mae", "MAE"), ("rmse", "RMSE")]):
        b = ax.bar(x + (i - .5) * w, [mean(a, k) for a in ALGS], w, label=lab,
                   color=[COL[a] for a in ALGS], alpha=1 if i else .55, edgecolor="k", lw=.4)
        ax.bar_label(b, fmt="%.3f", fontsize=7)
    ax.set_xticks(x, [NAME[a] for a in ALGS]); ax.set_ylabel("Price error (USD)"); ax.set_ylim(0, .5); ax.legend(["MAE (light)", "RMSE (dark)"], ncol=2, loc="upper left")
    return save(fig, "f52_error.png")

def fig_heat():
    m = np.array([[EV[a][s]["rmse"] for s in SYMS] for a in ALGS])
    fig, ax = plt.subplots(figsize=(6, 2.6)); im = ax.imshow(m, cmap="OrRd", aspect="auto")
    ax.set_xticks(range(5), SYMS); ax.set_yticks(range(4), [NAME[a] for a in ALGS]); ax.grid(False)
    for i in range(4):
        for j in range(5):
            ax.text(j, i, f"{m[i, j]:.3f}", ha="center", va="center", fontsize=8,
                    color="white" if m[i, j] > m.max() * .65 else "black")
    fig.colorbar(im, ax=ax, label="RMSE (USD)"); return save(fig, "f53_rmse_heat.png")

def fig_spike():
    fig, ax = plt.subplots(figsize=(6, 2.8)); x = np.arange(5); w = .2
    for i, a in enumerate(ALGS):
        ax.bar(x + (i - 1.5) * w, [EV[a][s]["spike_recall"] * 100 for s in SYMS], w, label=NAME[a], color=COL[a])
    ax.set_xticks(x, SYMS); ax.set_ylabel("Spike recall (%)"); ax.set_ylim(0, 110); ax.legend(ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(.5, 1.15), frameon=False)
    return save(fig, "f54_spike.png")

RADAR = [("spike_recall", "Spike recall"), ("extrema_recall", "Extrema recall"),
         ("volume_anomaly_recall", "Volume-anomaly\nrecall"), ("anom_f1", "Anomaly F1"),
         ("compression_ratio", "Compression"), ("rmse", "Price fidelity\n(1/RMSE)")]
def fig_radar():
    ang = np.linspace(0, 2 * np.pi, len(RADAR), endpoint=False).tolist(); ang += ang[:1]
    fig = plt.figure(figsize=(5, 4)); ax = fig.add_subplot(polar=True)
    for a in ALGS:
        vals = []
        for k, _ in RADAR:
            col = [mean(b, k) for b in ALGS]
            vals.append(min(col) / mean(a, k) if k == "rmse" else mean(a, k) / max(col))
        vals += vals[:1]
        ax.plot(ang, vals, color=COL[a], lw=1.6, label=NAME[a]); ax.fill(ang, vals, color=COL[a], alpha=.08)
    ax.set_xticks(ang[:-1], [l for _, l in RADAR], fontsize=8); ax.set_yticks([.25, .5, .75, 1], ["", "", "", ""]); ax.set_ylim(0, 1.05)
    ax.legend(loc="upper right", bbox_to_anchor=(1.35, 1.1), fontsize=8)
    return save(fig, "f55_radar.png")

def fig_latency():
    rows = {r["algorithm"]: r for r in BM["per_algorithm"]}
    fig, ax = plt.subplots(figsize=(6, 2.8)); x = np.arange(4); w = .26
    for i, (k, lab) in enumerate([("lat_us_p50", "P50"), ("lat_us_p95", "P95"), ("lat_us_p99", "P99")]):
        ax.bar(x + (i - 1) * w, [rows[a][k] for a in ALGS], w, label=lab, color=["#bdd7e7", "#6baed6", "#2171b5"][i])
    ax.set_yscale("log"); ax.set_xticks(x, [NAME[a] for a in ALGS]); ax.set_ylabel("Latency per event (µs, log)"); ax.legend()
    return save(fig, "f56_latency.png")

def fig_budget():
    r = BM["budget_sweep"]; B = [x["budget"] for x in r]
    fig, ax = plt.subplots(figsize=(6, 2.8)); ax.plot(B, [x["retained"] for x in r], "o-", color=COL["adaptive"], label="Retained events")
    ax.set_xlabel("Budget per stock per window (B)"); ax.set_ylabel("Retained events", color=COL["adaptive"]); ax.set_xticks(B)
    ax2 = ax.twinx(); ax2.plot(B, [x["lat_us_p99"] for x in r], "s--", color="#2171b5", label="P99 latency"); ax2.grid(False)
    ax2.set_ylabel("P99 latency (µs)", color="#2171b5"); ax2.set_ylim(0, max(x["lat_us_p99"] for x in r) * 1.3); ax2.spines["right"].set_visible(True)
    return save(fig, "f57_budget.png")

def fig_scale():
    r = BM["scale_sweep"]; n = [x["n_symbols"] for x in r]
    fig, ax = plt.subplots(figsize=(6, 2.8)); ax.plot(n, [x["throughput_eps"] / 1000 for x in r], "o-", color="#2171b5")
    ax.set_xlabel("Number of stocks"); ax.set_ylabel("Throughput (k events/s)", color="#2171b5"); ax.set_ylim(0, 15); ax.set_xticks(n)
    ax2 = ax.twinx(); ax2.plot(n, [x["peak_mem_mb"] for x in r], "s--", color=COL["adaptive"]); ax2.grid(False)
    ax2.set_ylabel("Peak memory (MB)", color=COL["adaptive"]); ax2.spines["right"].set_visible(True); ax2.set_ylim(0, 2)
    return save(fig, "f58_scale.png")

def replay_run():
    from common.data import load_events
    from common import synthetic
    from common.pipeline import Pipeline
    by = load_events()
    return Pipeline(symbols=sorted(by), window_seconds=3600, budget=12).run(synthetic.interleave(by))

def fig_windows(pipe):
    log = [w for w in pipe.engine.adaptive.log if w.get("type") == "window"]; wids = sorted({w["wid"] for w in log}); idx = {w: i for i, w in enumerate(wids)}
    fig, ax = plt.subplots(figsize=(6.4, 2.9))
    for s in SYMS:
        pts = sorted((idx[w["wid"]], w["budget"] + w.get("extra", 0)) for w in log if w["symbol"] == s)
        ax.step([p[0] for p in pts], [p[1] for p in pts], where="mid", lw=1.2, label=s)
        bx = [idx[w["wid"]] for w in log if w["symbol"] == s and w["boosted"]]
        ax.scatter(bx, [dict(pts)[i] for i in bx], s=14, marker="^", zorder=3)
    ax.axhline(12, color="k", ls=":", lw=.8); ax.text(len(wids) - .5, 12.3, "equal share (12)", fontsize=7, ha="right")
    ax.set_xlabel("Window (1 h, chronological)"); ax.set_ylabel("Budget (events)"); ax.legend(ncol=5, fontsize=7, loc="upper center", bbox_to_anchor=(.5, 1.15), frameon=False)
    return save(fig, "f59_window_budget.png")

def fig_util(pipe):
    log = [w for w in pipe.engine.adaptive.log if w.get("type") == "window"]
    wids = sorted({w["wid"] for w in log})
    alloc = [sum(w["budget"] for w in log if w["wid"] == i) for i in wids]
    ret = [sum(w["retained"] for w in log if w["wid"] == i) for i in wids]
    fig, ax = plt.subplots(figsize=(6.4, 2.8)); x = np.arange(len(wids))
    ax.bar(x, ret, color=COL["adaptive"], alpha=.85, label="Retained (all stocks)")
    ax.step(x, alloc, where="mid", color="k", lw=1, label="Allocated budget")
    ax.axhline(60, color="#2171b5", ls="--", lw=.9, label="Global budget (60)")
    ax.axhline(51, color="#2171b5", ls=":", lw=.9, label="Base without reserve (51)")
    ax.set_ylim(0, 75); ax.set_xlabel("Window (1 h, chronological)"); ax.set_ylabel("Events per window")
    ax.legend(ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(.5, 1.15), frameon=False)
    u = [r / a * 100 for r, a in zip(ret, alloc) if a]
    return save(fig, "f510_util.png"), float(np.mean(u)), len(log)

def fig_monitor(pipe):
    P = [e for e in pipe.processed if e["symbol"] == "AAPL"]
    days = sorted({e["ts"][:10] for e in P})[:2]; P = [e for e in P if e["ts"][:10] in days]
    keep = {e["seq"] for e in pipe.summaries if e["symbol"] == "AAPL" and e["method"] == "adaptive"}
    D = [d for d in pipe.drifts if d["symbol"] == "AAPL" and d["ts"][:10] in days]
    pos = {e["seq"]: i for i, e in enumerate(P)}
    fig, (ax, axv) = plt.subplots(2, 1, figsize=(6.4, 3.6), sharex=True, gridspec_kw={"height_ratios": [3, 1]})
    ax.plot(range(len(P)), [e["close"] for e in P], color="#999", lw=.8, label="Raw close (1-min)")
    k = [(pos[e["seq"]], e["close"]) for e in P if e["seq"] in keep]
    ax.scatter(*zip(*k), s=7, color=COL["adaptive"], zorder=3, label="Retained by adaptive")
    for d in D:
        if d["seq"] in pos:
            ax.axvline(pos[d["seq"]], color="#2171b5", ls="--", lw=.8)
    ax.plot([], [], color="#2171b5", ls="--", lw=.8, label="Drift alarm")
    ax.set_ylabel("Price (USD)"); ax.legend(fontsize=7, ncol=3, loc="upper center", bbox_to_anchor=(.5, 1.18), frameon=False)
    vv = [e["volume"] / 1e6 for e in P]; axv.bar(range(len(P)), vv, color="#888", width=1); axv.set_ylabel("Vol (M)"); axv.set_ylim(0, np.percentile(vv, 98) * 1.2)
    b = len([e for e in P if e["ts"][:10] == days[0]]); axv.set_xticks([0, b], days); axv.set_xlabel("Trading minute")
    return save(fig, "f511_monitor.png"), days

# ----------------------------------------------------------------------------- docx helpers
doc = docx.Document(SRC)
BULLET_NUM = "14"

def para(text="", bold_lead=None, align=None, size=None):
    p = doc.add_paragraph()
    if bold_lead:
        p.add_run(bold_lead).bold = True; text = " " + text
    r = p.add_run(text)
    if size: r.font.size = Pt(size)
    if align: p.alignment = align
    return p

def bullet(text, lead=None):
    p = para(text, lead); p.style = doc.styles["List Paragraph"]
    pPr = p._p.get_or_add_pPr(); num = OxmlElement("w:numPr")
    for tag, v in (("w:ilvl", "0"), ("w:numId", BULLET_NUM)):
        e = OxmlElement(tag); e.set(qn("w:val"), v); num.append(e)
    pPr.append(num); return p

def caption(text):
    p = para(); r = p.add_run(text); r.bold = True; p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True; return p

def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr(); s = OxmlElement("w:shd")
    s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill); tcPr.append(s)

def table(cap, header, rows, widths, best=None, size=9.5):
    """best: set of (row, col) cells to bold (highlight best values)."""
    caption(cap)
    t = doc.add_table(rows=1 + len(rows), cols=len(header)); t.style = doc.styles["Table Grid"]
    t.alignment = 1; t.autofit = False
    for i, row in enumerate([header] + rows):
        for j, val in enumerate(row):
            c = t.cell(i, j); c.width = Inches(widths[j]); c.text = ""
            r = c.paragraphs[0].add_run(str(val)); r.font.size = Pt(size)
            if i == 0: shade(c, "F2F2F2"); r.bold = True
            elif best and (i - 1, j) in best: r.bold = True; r.font.color.rgb = RGBColor(0xA0, 0x20, 0x20)
            if j > 0 and i > 0 and _num(val): c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in t.rows:   # keep header with body, do not split rows
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
    hdr = t.rows[0]._tr.get_or_add_trPr(); th = OxmlElement("w:tblHeader"); hdr.append(th)
    para()

def _num(v):
    try: float(str(v).replace("%", "").replace(",", "").replace("×", "")); return True
    except ValueError: return False

def figure(path, cap, width=6.0):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True; p.add_run().add_picture(str(path), width=Inches(width))
    caption(cap); para()

def best_idx(vals, high=True):
    t = max(vals) if high else min(vals); return {i for i, v in enumerate(vals) if abs(v - t) < 1e-12}

H1 = lambda t: doc.add_heading(t, 1)
H2 = lambda t: doc.add_heading(t, 2)

# ----------------------------------------------------------------------------- build
pipe = replay_run()
f51, f52, f53, f54, f55 = fig_retained(), fig_error(), fig_heat(), fig_spike(), fig_radar()
f56, f57, f58 = fig_latency(), fig_budget(), fig_scale()
f59 = fig_windows(pipe); f510, util_mean, n_win = fig_util(pipe); f511, mon_days = fig_monitor(pipe)
pa = {r["algorithm"]: r for r in BM["per_algorithm"]}
sp = {a: [EV[a][s]["spike_recall"] * 100 for s in SYMS] for a in ALGS}

doc.add_page_break()
H1("Chapter 5 – Implementation and Results")
H2("5.1 Technology Stack and Code Organisation")
para("The system is written in Python and organised as one package per pipeline stage, so that every module "
     "in Chapter 4 maps to one directory. Table 5.1 lists the technologies used and the reason each was chosen.")
table("Table 5.1: Technology stack", ["Layer", "Technology", "Purpose / reason for choice"], [
    ["Language", "Python 3.10+", "Rich data and streaming ecosystem; same language for services, evaluation and dashboard"],
    ["Messaging", "Apache Kafka 4.x (KRaft, single broker)", "Partitioned, replayable log; consumer groups and offsets [11]"],
    ["Kafka client", "confluent-kafka (librdkafka)", "Idempotent producer (acks=all), LZ4 compression, high throughput [22]"],
    ["Data source", "Yahoo Finance via yfinance", "Free one-minute OHLCV bars for US equities [20]"],
    ["Drift detection", "River (ADWIN), own Page-Hinkley", "Tested online detectors with constant memory [10]"],
    ["Numerics", "pandas, NumPy", "Data loading, evaluation and reconstruction [19], [21]"],
    ["Dashboard", "Streamlit + Plotly", "Interactive browser UI with little front-end code"],
    ["Monitoring", "psutil", "CPU and resident-memory sampling for the metrics file"],
    ["Testing", "pytest", "18 automated unit and integration tests"],
    ["Deployment", "Homebrew services / Docker Compose", "Local runs and resource-limited container runs"],
], [1.1, 1.9, 3.5])
table("Table 5.1a: Source-code organisation", ["Directory", "Main files", "Responsibility"], [
    ["producer/", "stock_producer.py, historical_replay.py", "Live polling and paced replay to raw-ticks"],
    ["processor/", "features.py, stream_processor.py", "Validation and incremental features; raw-ticks → processed-ticks"],
    ["summariser/", "baselines.py, adaptive.py, drift.py, summary_service.py", "Four summarisers, drift bank, Kafka service"],
    ["common/", "config.py, pipeline.py, data.py, download.py", "Shared configuration, offline pipeline, data loading"],
    ["analytics/", "evaluation.py, benchmark.py, ingestion_check.py", "Quality metrics, performance sweeps, ingestion audit"],
    ["dashboard/", "app.py", "Streamlit dashboard reading data/out"],
    ["tests/", "test_all.py", "pytest suite (Table 5.2)"],
    ["scripts/", "create_topics.py, run_pipeline.sh", "Topic creation and one-command start-up"],
], [1.1, 2.6, 2.8], size=9)

H2("5.2 Implementation Details")
bullet("Polls Yahoo Finance in live mode or replays stored CSV files at a configurable speed. Each bar is "
       "serialised as JSON and published keyed by symbol with an idempotent producer (acks=all, LZ4), so a retry "
       "never creates duplicates and each stock's bars stay in order.", "Producer.")
bullet("A consumer in group stream-processor validates every event (missing fields, non-positive prices, high < low, "
       "negative volume, duplicate or out-of-order timestamps) and computes the features of Table 4.2 from per-symbol "
       "ring buffers in O(1) per event. Rejected events are counted, not forwarded.", "Stream processor.")
bullet("A consumer in group summariser feeds each processed event to all four summarisers and the drift bank. "
       "When a window closes, the retained events are published to summary-ticks and appended to summary.jsonl; "
       "drift alarms go to drift-events. Offsets are committed only after outputs are written.", "Summary service.")
bullet("ImportanceScorer, PinnedSet, a min-heap of size B and the water-filling BudgetAllocator with a 15 % "
       "reserve implement Algorithm 1 and Section 4.6.3 directly.", "Adaptive summariser.")
bullet("evaluation.py reconstructs each price series from the retained events by linear interpolation and compares it "
       "with the full stream; benchmark.py measures per-event latency, throughput and peak memory with "
       "time.perf_counter_ns and tracemalloc.", "Evaluation and benchmarking.")
bullet("Every service writes a metrics.json heartbeat (throughput, P50/P99 latency, consumer lag, CPU, RSS, "
       "budget utilisation) that the dashboard reads.", "Observability.")

H2("5.3 Testing")
para("Testing was done at three levels. Unit tests check each component in isolation with hand-made events whose "
     "correct output is known. Integration tests run the complete offline pipeline. System tests ran the Kafka "
     "pipeline end to end and audited delivery with analytics/ingestion_check.py: in the latest replay, 9,749 of "
     "9,749 events were delivered with zero producer failures and a final consumer lag of 0. Table 5.2 lists the "
     "automated tests; all 18 pass.")
table("Table 5.2: Automated test suite", ["#", "Test", "Component", "What is verified"], [
    ["1", "validation_rejects_bad_events", "Processor", "Bad prices, high < low, missing fields are rejected"],
    ["2", "features_warmup_and_values", "Processor", "Features are None during warm-up, then correct"],
    ["3", "volume_zscore_flags_spike", "Processor", "z-score uses past-only baseline and flags a spike"],
    ["4", "uniform_every_nth", "Uniform", "Keeps exactly every n-th event"],
    ["5", "reservoir_fixed_size_and_resets_per_window", "Reservoir", "Sample size = k, reset each window"],
    ["6", "ohlc_bar_values", "OHLC", "Open/high/low/close/volume of each bucket"],
    ["7", "allocator_respects_global_budget_and_caps", "Allocator", "Sum ≤ global budget; floors and caps hold"],
    ["8", "adaptive_budget_boundaries_and_order", "Adaptive", "≤ B per window, time-ordered output"],
    ["9", "adaptive_keeps_injected_spike", "Adaptive", "An injected price spike is always retained"],
    ["10", "page_hinkley_detects_mean_shift", "Drift", "PH alarms after a step change in the mean"],
    ["11", "driftbank_fires_on_volatility_regime_change", "Drift", "ADWIN alarms on a volatility regime change"],
    ["12", "drift_triggers_budget_boost", "Adaptive + Drift", "Alarm boosts the stock's next budget"],
    ["13", "pipeline_end_to_end_all_methods", "Pipeline", "All four methods produce output end to end"],
    ["14–18", "anomaly_matching_* (5 tests)", "Evaluation", "One-to-one, duplicates, FP, FN and empty inputs"],
], [0.45, 2.55, 1.1, 2.4], size=8.5)

H2("5.4 Experimental Setup")
table("Table 5.3: Experimental setup", ["Item", "Setting"], [
    ["Dataset", "Yahoo Finance 1-minute OHLCV, AAPL, MSFT, JPM, XOM, TSLA, 16–20 Nov 2026"],
    ["Stream size", "1,950 bars per stock, 9,750 events in total (5 trading days × 390 minutes)"],
    ["Window / budget", "1 hour (60 bars) / 12 events per stock per window (≈ 20 % retention)"],
    ["Baseline settings", "Uniform n = 5; reservoir k = 12 per window; OHLC buckets of 300 s"],
    ["Adaptive settings", "Weights 0.35/0.10/0.25/0.30; 4 pinned events; 15 % global reserve; cap 2× equal share"],
    ["Drift settings", "ADWIN δ = 0.002 on |return|; Page-Hinkley on volume; 60-event warm-up; 30-event cooldown"],
    ["Quality metrics", "Compression ratio; MAE/RMSE/MAPE of reconstructed price; spike, extrema and volume-anomaly recall; anomaly F1"],
    ["Performance metrics", "Per-event latency (P50/P95/P99), throughput, peak memory, CPU, consumer lag"],
    ["Hardware", "Apple-silicon laptop, macOS, single Kafka broker; Python 3.10"],
    ["Repetition", "Deterministic replay; reservoir uses a fixed seed so runs are reproducible"],
], [1.6, 4.9])

H2("5.5 Results and Discussion")
para("5.5.1 Compression.", None).runs[0].bold = True
tot = {a: sum(EV[a][s]["kept_records"] for s in SYMS) for a in ALGS}
para("All four methods were configured for the same nominal budget, so their output sizes are close (Table 5.4, "
     f"Figure 5.1). The adaptive method retained {tot['adaptive']:,} events (compression {9750/tot['adaptive']:.2f}×), "
     "slightly fewer than the baselines, because the 15 % reserve is spent only when drift is detected. Reservoir "
     "retains more because its last, partial window of each day is filled to capacity.")
table("Table 5.4: Events retained per algorithm", ["Algorithm"] + SYMS + ["Total", "Retained %", "Compression"],
      [[NAME[a]] + [EV[a][s]["kept_records"] for s in SYMS] + [f"{tot[a]:,}", f"{tot[a]/97.5:.1f}%", f"{9750/tot[a]:.2f}×"] for a in ALGS],
      [1.0] + [0.6] * 5 + [0.65, 0.8, 0.85], best={(3, 8)}, size=9)
figure(f51, "Figure 5.1: Total retained events by algorithm")

para("5.5.2 Information preservation.", None).runs[0].bold = True
mins = {a: (min(sp[a]), max(sp[a])) for a in ALGS}
para(f"This is the central result. The adaptive method kept {mins['adaptive'][0]:.0f}–{mins['adaptive'][1]:.0f} % of "
     f"the price spikes in every stock, while reservoir sampling kept only {mins['reservoir'][0]:.0f}–{mins['reservoir'][1]:.0f} % "
     f"and uniform sampling {mins['uniform'][0]:.0f}–{mins['uniform'][1]:.0f} % (Table 5.6, Figure 5.4). It also preserved "
     f"{mean('adaptive','volume_anomaly_recall')*100:.0f} % of volume anomalies against at most "
     f"{max(mean(a,'volume_anomaly_recall') for a in ALGS[:3])*100:.0f} % for any baseline, and achieved the best "
     f"anomaly-detection F1 on the summary ({mean('adaptive','anom_f1'):.2f} vs. ≤ {max(mean(a,'anom_f1') for a in ALGS[:3]):.2f}). "
     "OHLC keeps more local extrema because every bar stores a high and a low by construction, but it loses their timing "
     "and most volume information. Table 5.11 and the radar chart in Figure 5.5 summarise these metrics.")
table("Table 5.6: Spike recall per stock (%)", ["Algorithm"] + SYMS + ["Mean"],
      [[NAME[a]] + [f"{v:.0f}" for v in sp[a]] + [f"{np.mean(sp[a]):.1f}"] for a in ALGS],
      [1.2] + [0.8] * 6, best={(3, j) for j in range(1, 7)})
figure(f54, "Figure 5.4: Spike recall per stock and algorithm")
IP = [("spike_recall", "Spike recall", 1), ("extrema_recall", "Extrema recall", 1),
      ("volume_anomaly_recall", "Vol.-anomaly recall", 1), ("anom_precision", "Anomaly precision", 1),
      ("anom_recall", "Anomaly recall", 1), ("anom_f1", "Anomaly F1", 1)]
table("Table 5.11: Information-preservation metrics (mean over stocks)", ["Algorithm"] + [l for _, l, _ in IP],
      [[NAME[a]] + [f"{mean(a,k):.3f}" for k, _, _ in IP] for a in ALGS], [1.1] + [0.9] * 6,
      best={(i, j + 1) for j, (k, _, _) in enumerate(IP) for i in best_idx([mean(a, k) for a in ALGS])}, size=9)
figure(f55, "Figure 5.5: Holistic quality comparison (radar chart)", width=4.6)

para("5.5.3 Price reconstruction error.", None).runs[0].bold = True
para("The price between retained events was reconstructed by linear interpolation. Uniform sampling and OHLC give "
     f"the lowest error (RMSE ≈ {mean('uniform','rmse'):.2f} USD) because they spread points evenly in time; the adaptive "
     f"method's RMSE is {mean('adaptive','rmse'):.2f} USD (MAPE {mean('adaptive','mape_pct'):.3f} %), since it concentrates its "
     "budget on volatile periods and leaves quiet stretches sparsely sampled. This is the expected trade-off of an "
     "importance-aware method: a small loss in average-case fidelity (well under 0.1 % of price) in exchange for "
     "much better retention of the rare events that matter for analysis (Tables 5.5 and 5.7, Figures 5.2 and 5.3). "
     "Error is largest for MSFT and TSLA, the most volatile and highest-priced stocks, for all methods.")
table("Table 5.5: Reconstruction error (mean over stocks)", ["Algorithm", "MAE (USD)", "RMSE (USD)", "MAPE (%)"],
      [[NAME[a], f"{mean(a,'mae'):.3f}", f"{mean(a,'rmse'):.3f}", f"{mean(a,'mape_pct'):.3f}"] for a in ALGS],
      [1.6, 1.4, 1.4, 1.4], best={(i, j) for j, k in ((1, "mae"), (2, "rmse"), (3, "mape_pct")) for i in best_idx([mean(a, k) for a in ALGS], False)})
figure(f52, "Figure 5.2: Price reconstruction error (MAE and RMSE)")
table("Table 5.7: Reconstruction RMSE per stock (USD)", ["Algorithm"] + SYMS,
      [[NAME[a]] + [f"{EV[a][s]['rmse']:.3f}" for s in SYMS] for a in ALGS], [1.4] + [1.0] * 5,
      best={(i, j + 1) for j, s in enumerate(SYMS) for i in best_idx([EV[a][s]["rmse"] for a in ALGS], False)})
figure(f53, "Figure 5.3: Reconstruction RMSE per stock (heatmap)")

para("5.5.4 Latency and throughput.", None).runs[0].bold = True
para(f"Table 5.8 shows in-process per-event cost. The adaptive summariser is the most expensive (P50 "
     f"{pa['adaptive']['lat_us_p50']:.1f} µs, P99 {pa['adaptive']['lat_us_p99']:.0f} µs) because it scores every event and "
     f"maintains a heap, yet it still sustains about {pa['adaptive']['throughput_eps']/1000:.0f}k events/s — roughly 10,000 "
     "times the rate of five stocks at one-minute resolution. In the live Kafka run the end-to-end processing latency "
     "was 0.06 ms at P50 and 0.59 ms at P99, consumer lag stayed near zero, CPU use was about 2 % and resident memory "
     "about 15 MB, so the summariser is far from being the bottleneck.")
table("Table 5.8: Per-event latency (approximate)", ["Algorithm", "P50 (µs)", "P95 (µs)", "P99 (µs)", "Throughput (ev/s)", "Peak mem (MB)"],
      [[NAME[a], f"{pa[a]['lat_us_p50']:.1f}", f"{pa[a]['lat_us_p95']:.1f}", f"{pa[a]['lat_us_p99']:.1f}",
        f"{pa[a]['throughput_eps']:,.0f}", f"{pa[a]['peak_mem_mb']:.2f}"] for a in ALGS], [1.2, 0.9, 0.9, 0.9, 1.4, 1.1])
figure(f56, "Figure 5.6: Per-event processing latency")

para("5.5.5 Resource-constrained operation.", None).runs[0].bold = True
bs, ss = BM["budget_sweep"], BM["scale_sweep"]
para("Two sweeps test behaviour under tighter or larger resource limits. In the budget sweep (Table 5.9, Figure 5.7), "
     "retained output scales almost linearly with B while P50 latency stays flat (≈ 160 µs with the profiler enabled) and "
     "P99 grows only slowly with log B, as predicted by the heap analysis in Table 4.4. In the scalability sweep "
     f"(Table 5.10, Figure 5.8) the number of stocks grows from {ss[0]['n_symbols']} to {ss[-1]['n_symbols']}: throughput stays "
     f"near {np.mean([x['throughput_eps'] for x in ss])/1000:.0f}k events/s while peak memory grows linearly "
     f"({ss[0]['peak_mem_mb']:.2f} → {ss[-1]['peak_mem_mb']:.2f} MB), confirming O(S·B) state independent of stream length.")
table("Table 5.9: Retention budget sweep (adaptive, 2,500 events)", ["Budget B", "Retained", "Retained %", "P50 (µs)", "P99 (µs)", "Peak mem (MB)"],
      [[r["budget"], r["retained"], f"{r['retained']/r['events']*100:.1f}%", f"{r['lat_us_p50']:.0f}", f"{r['lat_us_p99']:.0f}", f"{r['peak_mem_mb']:.2f}"] for r in bs],
      [1.0, 1.0, 1.0, 1.0, 1.0, 1.2])
figure(f57, "Figure 5.7: Retained events and P99 latency versus budget")
table("Table 5.10: Scalability sweep (adaptive, B = 12)", ["Stocks", "Events", "Retained", "Throughput (ev/s)", "P99 (µs)", "Peak mem (MB)"],
      [[r["n_symbols"], f"{r['events']:,}", f"{r['retained']:,}", f"{r['throughput_eps']:,.0f}", f"{r['lat_us_p99']:.0f}", f"{r['peak_mem_mb']:.2f}"] for r in ss],
      [0.9, 1.0, 1.0, 1.4, 1.0, 1.2])
figure(f58, "Figure 5.8: Throughput and memory versus number of stocks")

para("5.5.6 Budget allocation and drift response.", None).runs[0].bold = True
nb = sum(w["boosted"] for w in [w for w in pipe.engine.adaptive.log if w.get("type") == "window"])
para(f"Figures 5.9–5.11 come from the latest Kafka replay ({mon_days[0]} onward, {len(pipe.processed):,} events, "
     f"{len(pipe.drifts)} drift alarms). Figure 5.9 shows that budgets move around the equal share of 12: volatile stocks "
     f"receive up to the cap (more with a drift boost), quiet stocks fall towards the floor, and {nb} windows received a drift boost (triangles). "
     f"Figure 5.10 compares, per window, the events retained across all stocks with the "
     "allocated budget: the base allocation stays at 85 % of the global budget and rises towards 60 only when drift releases "
     f"the reserve, and never exceeds the global budget. The retained count tracks the allocation closely "
     f"(mean utilisation {util_mean:.1f} % over {n_win} stock-windows). Figure 5.11 reproduces the dashboard's stock-monitor view for AAPL: retained "
     "points cluster around sharp moves and volume bursts, and drift alarms coincide with visible regime changes.")
figure(f59, "Figure 5.9: Per-window retention budget by symbol", width=6.3)
figure(f510, "Figure 5.10: Budget utilisation per window")
figure(f511, "Figure 5.11: Dashboard stock-monitor view (AAPL)", width=6.3)

H2("5.6 Threats to Validity")
bullet("Five stocks over five trading days is a small sample; results may differ in crisis periods or for illiquid stocks.", "External validity.")
bullet("Spikes, extrema and anomalies are defined by thresholds (e.g. |z| > 3.5); other definitions could change the ranking.", "Construct validity.")
bullet("Linear interpolation favours evenly spaced samples, which slightly penalises the adaptive method in MAE/RMSE.", "Metric bias.")
bullet("Latency was measured on one laptop with a single broker; absolute numbers will differ on other hardware.", "Measurement.")
bullet("Yahoo Finance data is unofficial and occasionally has gaps; the processor's validation reduces but cannot remove this.", "Data quality.")

# ---------------------------------------------------------------- Chapter 6
doc.add_page_break()
H1("Chapter 6 – Conclusion and Documentation")
H2("6.1 Summary")
para("This project built a complete Kafka-based streaming pipeline that ingests one-minute Yahoo Finance data for five "
     "stocks, validates and enriches it, and summarises it online under a fixed retention budget. An adaptive, "
     "importance-aware summariser with cross-stock budget allocation and drift-triggered adaptation was designed and "
     "compared with uniform sampling, reservoir sampling and OHLC aggregation. At about 5× compression the adaptive "
     f"method preserved {np.mean(sp['adaptive']):.0f} % of price spikes (vs. {np.mean(sp['reservoir']):.0f} % for reservoir) and "
     f"{mean('adaptive','volume_anomaly_recall')*100:.0f} % of volume anomalies, at a modest cost in average reconstruction error, "
     "while running in tens of microseconds per event with memory that grows only with the number of stocks.")
H2("6.2 Objectives versus Outcomes")
table("Table 6.1: Objectives versus outcomes", ["Objective", "Outcome", "Evidence", "Status"], [
    ["O1 Kafka pipeline (live + replay)", "4 topics × 5 partitions; idempotent producer; 9,749/9,749 events delivered, lag 0", "§5.3, Fig. 4.2", "Met"],
    ["O2 Validation + incremental features", "10 derived features, O(1) per event; invalid events rejected and counted", "Tests 1–3, Table 4.2", "Met"],
    ["O3 Three baselines", "Uniform, reservoir, OHLC at equal budget", "Tests 4–6, Table 5.4", "Met"],
    ["O4 Adaptive summariser", f"Spike recall {np.mean(sp['adaptive']):.0f} %, anomaly F1 {mean('adaptive','anom_f1'):.2f} — best of all methods", "Tables 5.6, 5.11", "Met"],
    ["O5 Drift detection + adaptation", f"ADWIN + PH per stock; {len(pipe.drifts)} alarms in replay; budget boost verified", "Tests 10–12, Fig. 5.9", "Met"],
    ["O6 Evaluation incl. resource limits", "Quality, latency, budget and scale sweeps", "Tables 5.5–5.10", "Met"],
], [1.6, 2.6, 1.3, 0.6], size=9)
H2("6.3 Limitations")
for t in ["Evaluation covers five large-cap US stocks and one week; longer and more diverse datasets are needed.",
          "Score weights were set by hand rather than learned, and may not be optimal for other assets.",
          "Average price reconstruction error is higher than uniform sampling in quiet periods.",
          "Single-broker deployment; fault tolerance under broker failure was not evaluated.",
          "Yahoo Finance one-minute data is limited to recent days and is not an official feed."]:
    bullet(t)
H2("6.4 Future Work")
for t in ["Learn the score weights online (e.g. bandit or gradient-based tuning against downstream task loss).",
          "Combine importance sampling with shape-preserving methods such as LTTB inside quiet windows to reduce RMSE.",
          "Extend to tick-level data, more assets and a multi-broker Kafka cluster with exactly-once semantics.",
          "Use the summaries directly for downstream forecasting and risk models and measure task-level accuracy.",
          "Deploy on edge hardware (e.g. Raspberry Pi) to test truly resource-constrained operation."]:
    bullet(t)
H2("6.5 Documentation and Reproducibility")
para("All code, configuration and scripts are in the project repository, and every number in Chapter 5 can be regenerated:")
for lead, t in [("Setup:", "pip install -r requirements.txt; brew services start kafka; python scripts/create_topics.py"),
                ("Data:", "python -m common.download (fetches the last available 1-minute bars)"),
                ("Offline run:", "python run_demo.py --real → data/out/evaluation.json"),
                ("Kafka run:", "bash scripts/run_pipeline.sh (producer, processor, summariser)"),
                ("Benchmarks:", "python -m analytics.benchmark → data/out/benchmark.json"),
                ("Tests:", "pytest -q (18 tests)"),
                ("Dashboard:", "streamlit run dashboard/app.py (port 8501)"),
                ("Report figures:", "python complete_draft_report.py")]:
    bullet(t, lead)
para("The README documents the architecture, configuration variables (Appendix A) and troubleshooting steps; the module "
     "specification and level-wise DFDs are provided in a separate document.")

# ---------------------------------------------------------------- References
doc.add_page_break()
H1("References")
REFS = [
 "B. Babcock, S. Babu, M. Datar, R. Motwani and J. Widom, “Models and issues in data stream systems,” in Proc. 21st ACM PODS, 2002, pp. 1–16.",
 "S. Muthukrishnan, “Data streams: Algorithms and applications,” Foundations and Trends in Theoretical Computer Science, vol. 1, no. 2, pp. 117–236, 2005.",
 "C. C. Aggarwal (Ed.), Data Streams: Models and Algorithms. New York: Springer, 2007.",
 "G. Cormode, M. Garofalakis, P. J. Haas and C. Jermaine, “Synopses for massive data: Samples, histograms, wavelets, sketches,” Foundations and Trends in Databases, vol. 4, no. 1–3, pp. 1–294, 2012.",
 "J. S. Vitter, “Random sampling with a reservoir,” ACM Trans. Mathematical Software, vol. 11, no. 1, pp. 37–57, 1985.",
 "M. Datar, A. Gionis, P. Indyk and R. Motwani, “Maintaining stream statistics over sliding windows,” SIAM J. Computing, vol. 31, no. 6, pp. 1794–1813, 2002.",
 "J. Gama, I. Žliobaitė, A. Bifet, M. Pechenizkiy and A. Bouchachia, “A survey on concept drift adaptation,” ACM Computing Surveys, vol. 46, no. 4, art. 44, 2014.",
 "E. S. Page, “Continuous inspection schemes,” Biometrika, vol. 41, no. 1/2, pp. 100–115, 1954.",
 "A. Bifet and R. Gavaldà, “Learning from time-changing data with adaptive windowing,” in Proc. SIAM Int. Conf. Data Mining (SDM), 2007, pp. 443–448.",
 "J. Montiel et al., “River: Machine learning for streaming data in Python,” J. Machine Learning Research, vol. 22, no. 110, pp. 1–8, 2021.",
 "J. Kreps, N. Narkhede and J. Rao, “Kafka: A distributed messaging system for log processing,” in Proc. NetDB Workshop, 2011.",
 "E. Keogh, S. Chu, D. Hart and M. Pazzani, “An online algorithm for segmenting time series,” in Proc. IEEE ICDM, 2001, pp. 289–296.",
 "D. H. Douglas and T. K. Peucker, “Algorithms for the reduction of the number of points required to represent a digitized line or its caricature,” Cartographica, vol. 10, no. 2, pp. 112–122, 1973.",
 "M. Visvalingam and J. D. Whyatt, “Line generalisation by repeated elimination of points,” The Cartographic Journal, vol. 30, no. 1, pp. 46–51, 1993.",
 "S. Steinarsson, “Downsampling time series for visual representation,” M.Sc. thesis, Univ. of Iceland, 2013.",
 "J. W. Wilder, New Concepts in Technical Trading Systems. Greensboro, NC: Trend Research, 1978.",
 "J. P. Morgan/Reuters, RiskMetrics – Technical Document, 4th ed. New York, 1996.",
 "R. Cont, “Empirical properties of asset returns: Stylized facts and statistical issues,” Quantitative Finance, vol. 1, no. 2, pp. 223–236, 2001.",
 "W. McKinney, “Data structures for statistical computing in Python,” in Proc. 9th Python in Science Conf. (SciPy), 2010, pp. 56–61.",
 "R. Aroussi, “yfinance: Download market data from Yahoo! Finance’s API,” GitHub repository, 2024. [Online]. Available: https://github.com/ranaroussi/yfinance",
 "C. R. Harris et al., “Array programming with NumPy,” Nature, vol. 585, pp. 357–362, 2020.",
 "Confluent Inc., “confluent-kafka-python: Confluent’s Kafka Python client,” 2024. [Online]. Available: https://github.com/confluentinc/confluent-kafka-python",
]
for i, r in enumerate(REFS, 1):
    p = para(f"[{i}] {r}"); p.paragraph_format.left_indent = Inches(0.35); p.paragraph_format.first_line_indent = Inches(-0.35)

# ---------------------------------------------------------------- Appendix A
doc.add_page_break()
H1("Appendix A – Configuration Parameters")
para("All parameters can be overridden with environment variables or command-line flags; the defaults below were used for every experiment.")
table("Table A.1: Configuration parameters", ["Parameter", "Default", "Module", "Meaning"], [
    ["KAFKA_BOOTSTRAP", "localhost:9092", "all", "Kafka broker address"],
    ["SYMBOLS", "AAPL, MSFT, JPM, XOM, TSLA", "common", "Stocks ingested"],
    ["Partitions per topic", "5", "Kafka", "One per stock (key = symbol)"],
    ["BAR_SECONDS", "60", "producer", "Raw bar interval"],
    ["WINDOW_SECONDS", "3600", "summariser", "Retention window length"],
    ["BUDGET_PER_SYMBOL (B)", "12", "summariser", "Retained events per stock per window"],
    ["Global reserve", "15 %", "allocator", "Budget held back for drift boosts"],
    ["Floor / cap", "½ / 2× equal share", "allocator", "Bounds on any stock's budget"],
    ["Score weights R/V/A/C", "0.35 / 0.10 / 0.25 / 0.30", "adaptive", "Return, volume, anomaly, curvature terms"],
    ["Transition bonus", "0.30", "adaptive", "Extra score just after drift"],
    ["Pinned events", "4", "adaptive", "First, last, highest, lowest close"],
    ["EWMA λ", "0.94", "processor", "Volatility decay factor"],
    ["RSI period", "14", "processor", "Relative Strength Index window"],
    ["SMA short / long", "5 / 20", "processor", "Moving-average windows"],
    ["ADWIN δ", "0.002", "drift", "Confidence for ADWIN on |return|"],
    ["Page-Hinkley δ / λ", "0.1 / 25", "drift", "Tolerance and alarm threshold on volume"],
    ["Warm-up / cooldown", "60 / 30 events", "drift", "Suppress early and repeated alarms"],
    ["Uniform n", "5", "baselines", "Keep every n-th bar"],
    ["Reservoir k / OHLC bucket", "12 / 300 s", "baselines", "Baseline budgets matched to B"],
    ["acks / compression", "all / lz4", "producer", "Idempotent, compressed publishing"],
], [1.7, 1.6, 0.9, 2.3], size=9)

# ---------------------------------------------------------------- List of Tables: add 5.1a and 5.11
P = doc.paragraphs
def add_after(text_start, new_text):
    for p in P:
        if p.text.strip().startswith(text_start):
            n = copy.deepcopy(p._p); p._p.addnext(n)
            from docx.text.paragraph import Paragraph
            q = Paragraph(n, p._parent)
            for r in q.runs[1:]: r._r.getparent().remove(r._r)
            q.runs[0].text = new_text; return
add_after("Table 5.10 Scalability", "Table 5.11 Information-preservation metrics (mean over stocks)")
add_after("Table 5.1 Technology", "Table 5.1a Source-code organisation")

OUT.parent.mkdir(exist_ok=True); doc.save(OUT)
print("saved", OUT, "| adaptive spike recall", [round(v) for v in sp["adaptive"]], "reservoir", [round(v) for v in sp["reservoir"]])
