"""
generate_report.py  — Produces a comprehensive PDF report for
"Adaptive Information-Preserving Summarisation for Resource-Constrained Data Streams".
Run:  python generate_report.py
Output: report/Adaptive_Stock_Stream_Report.pdf
"""
import json, pathlib, sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.lib.colors import HexColor

# ── Paths ─────────────────────────────────────────────────────────────────────
ROOT    = pathlib.Path(__file__).parent
OUT_DIR = ROOT / "data" / "out"
RPT_DIR = ROOT / "report"
RPT_DIR.mkdir(exist_ok=True)
PDF_PATH = RPT_DIR / "Adaptive_Stock_Stream_Report.pdf"

ev    = json.loads((OUT_DIR / "evaluation.json").read_text())
bench = json.loads((OUT_DIR / "benchmark.json").read_text())

# ── Colour palette ────────────────────────────────────────────────────────────
C_BG       = HexColor("#0d1117")
C_NAVY     = HexColor("#161b22")
C_BLUE     = HexColor("#1f6feb")
C_LBLUE    = HexColor("#58a6ff")
C_GREEN    = HexColor("#3fb950")
C_PURPLE   = HexColor("#d2a8ff")
C_ORANGE   = HexColor("#ffa657")
C_RED      = HexColor("#ff7b72")
C_GREY     = HexColor("#8b949e")
C_LGREY    = HexColor("#c9d1d9")
C_WHITE    = HexColor("#e6edf3")
C_BORDER   = HexColor("#30363d")
C_ROWALT   = HexColor("#1a2130")

ALGO_COLS = {
    "adaptive":  C_LBLUE,
    "ohlc":      C_GREEN,
    "reservoir": C_PURPLE,
    "uniform":   C_ORANGE,
}

# ── Styles ────────────────────────────────────────────────────────────────────
styles = getSampleStyleSheet()

def S(name, **kw):
    return ParagraphStyle(name, **kw)

TITLE   = S("title",   fontName="Helvetica-Bold",   fontSize=28, textColor=C_WHITE,
            alignment=TA_CENTER, spaceAfter=4)
SUBTITLE= S("sub",     fontName="Helvetica",         fontSize=13, textColor=C_GREY,
            alignment=TA_CENTER, spaceAfter=20)
H1      = S("h1",      fontName="Helvetica-Bold",   fontSize=18, textColor=C_LBLUE,
            spaceBefore=22, spaceAfter=6)
H2      = S("h2",      fontName="Helvetica-Bold",   fontSize=14, textColor=C_LBLUE,
            spaceBefore=16, spaceAfter=4)
H3      = S("h3",      fontName="Helvetica-Bold",   fontSize=11, textColor=C_ORANGE,
            spaceBefore=10, spaceAfter=3)
BODY    = S("body",    fontName="Helvetica",         fontSize=10, textColor=C_LGREY,
            leading=16, spaceAfter=6, alignment=TA_JUSTIFY)
BULLET  = S("bullet",  fontName="Helvetica",         fontSize=10, textColor=C_LGREY,
            leading=15, leftIndent=16, spaceAfter=3, firstLineIndent=0)
CODE    = S("code",    fontName="Courier",           fontSize=9,  textColor=C_GREEN,
            leading=13, leftIndent=12, spaceAfter=4, backColor=C_NAVY)
CAPTION = S("caption", fontName="Helvetica-Oblique", fontSize=9,  textColor=C_GREY,
            alignment=TA_CENTER, spaceAfter=8)
LABEL   = S("label",   fontName="Helvetica-Bold",   fontSize=9,  textColor=C_LGREY,
            alignment=TA_CENTER)
HILITE  = S("hilite",  fontName="Helvetica-Bold",   fontSize=10, textColor=C_WHITE,
            backColor=C_BLUE, leftIndent=10, rightIndent=10, leading=16, spaceAfter=6)

def hr():
    return HRFlowable(width="100%", thickness=1, color=C_BORDER, spaceAfter=10, spaceBefore=6)

def sp(h=6):
    return Spacer(1, h)

def p(text, style=BODY):
    return Paragraph(text, style)

def h1(text): return p(text, H1)
def h2(text): return p(text, H2)
def h3(text): return p(text, H3)
def body(text): return p(text, BODY)
def caption(text): return p(text, CAPTION)
def hilite(text): return p(text, HILITE)
def bullet(text): return p(f"• {text}", BULLET)

def metric_table(rows, col_widths=None):
    """rows = list of (label, value) or (label, value, note)"""
    data = []
    for r in rows:
        label = Paragraph(r[0], S("ml", fontName="Helvetica-Bold", fontSize=9, textColor=C_GREY))
        val   = Paragraph(str(r[1]), S("mv", fontName="Helvetica-Bold", fontSize=11, textColor=C_LBLUE))
        note  = Paragraph(r[2] if len(r) > 2 else "", S("mn", fontName="Helvetica-Oblique", fontSize=8, textColor=C_GREY))
        data.append([label, val, note])
    cw = col_widths or [5*cm, 3.5*cm, 8*cm]
    t  = Table(data, colWidths=cw)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), C_NAVY),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [C_NAVY, C_ROWALT]),
        ("BOX",        (0, 0), (-1, -1), 1, C_BORDER),
        ("INNERGRID",  (0, 0), (-1, -1), 0.4, C_BORDER),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING",   (0, 0), (-1, -1), 10),
    ]))
    return t

def data_table(headers, rows, col_widths=None, highlight_col=None):
    """Generic styled table with header row."""
    hrow = [Paragraph(h, S("th", fontName="Helvetica-Bold", fontSize=9,
                            textColor=C_WHITE, alignment=TA_CENTER))
            for h in headers]
    data = [hrow]
    for i, r in enumerate(rows):
        cells = []
        for j, c in enumerate(r):
            style = S("td", fontName="Helvetica", fontSize=9, textColor=C_LGREY, alignment=TA_CENTER)
            if highlight_col is not None and j == highlight_col:
                style = S("tdb", fontName="Helvetica-Bold", fontSize=9, textColor=C_LBLUE, alignment=TA_CENTER)
            cells.append(Paragraph(str(c), style))
        data.append(cells)

    cw = col_widths or ([4*cm] + [2.5*cm] * (len(headers) - 1))
    t  = Table(data, colWidths=cw)
    ts = TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0),  C_BLUE),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [C_NAVY, C_ROWALT]),
        ("BOX",           (0, 0), (-1, -1), 1, C_BORDER),
        ("INNERGRID",     (0, 0), (-1, -1), 0.4, C_BORDER),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
    ])
    t.setStyle(ts)
    return t

# ── Page template (dark background) ──────────────────────────────────────────
def on_page(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(C_BG)
    canvas.rect(0, 0, w, h, fill=1, stroke=0)
    # top accent bar
    canvas.setFillColor(C_BLUE)
    canvas.rect(0, h - 6*mm, w, 6*mm, fill=1, stroke=0)
    # footer
    canvas.setFillColor(C_GREY)
    canvas.setFont("Helvetica", 8)
    canvas.drawString(2*cm, 1.2*cm,
        "Adaptive Information-Preserving Summarisation — Kafka Analytics Study")
    canvas.drawRightString(w - 2*cm, 1.2*cm, f"Page {doc.page}")
    canvas.restoreState()

# ── Build story ───────────────────────────────────────────────────────────────
story = []

# ═══════════════════════════════════════════════════════════════
# COVER PAGE
# ═══════════════════════════════════════════════════════════════
story += [
    sp(60),
    p("TECHNICAL REPORT", S("cov0", fontName="Helvetica", fontSize=11,
                             textColor=C_GREY, alignment=TA_CENTER, spaceAfter=8)),
    p("Adaptive Information-Preserving\nSummarisation for\nResource-Constrained Data Streams",
      S("cov1", fontName="Helvetica-Bold", fontSize=30, textColor=C_WHITE,
        alignment=TA_CENTER, leading=38, spaceAfter=16)),
    p("A Kafka-Based Streaming Analytics Study on Yahoo Finance Stock-Market Data",
      S("cov2", fontName="Helvetica-Oblique", fontSize=14, textColor=C_LBLUE,
        alignment=TA_CENTER, spaceAfter=40)),
    hr(),
    sp(10),
    p("Stocks analysed: AAPL · MSFT · JPM · XOM · TSLA",
      S("covd", fontName="Helvetica", fontSize=11, textColor=C_LGREY, alignment=TA_CENTER, spaceAfter=6)),
    p("Algorithms compared: Adaptive · OHLC · Uniform · Reservoir",
      S("covd2", fontName="Helvetica", fontSize=11, textColor=C_LGREY, alignment=TA_CENTER, spaceAfter=6)),
    p("Pipeline: Yahoo Finance → Kafka → Processor → Summariser → Dashboard",
      S("covd3", fontName="Helvetica", fontSize=11, textColor=C_LGREY, alignment=TA_CENTER, spaceAfter=40)),
    hr(),
    p("November 2026",
      S("covf", fontName="Helvetica", fontSize=10, textColor=C_GREY, alignment=TA_CENTER)),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 1 — PROJECT OVERVIEW
# ═══════════════════════════════════════════════════════════════
story += [
    h1("1. Project Overview"),
    hr(),
    body(
        "Modern financial markets generate enormous volumes of tick-by-tick data. A single stock "
        "traded on NASDAQ can produce thousands of price updates per second during peak hours. "
        "Storing, transmitting, and analysing every raw tick is prohibitively expensive for "
        "resource-constrained systems — edge devices, mobile applications, or microservices with "
        "tight memory and CPU budgets."
    ),
    body(
        "This project designs, implements, and benchmarks an <b>Adaptive Information-Preserving "
        "Summarisation</b> system built on top of Apache Kafka. The core question is:"
    ),
    hilite(
        "Can we compress a live financial data stream by 5× or more, while guaranteeing that "
        "the most informative events — price spikes, volume anomalies, and distributional shifts "
        "— are always retained?"
    ),
    sp(4),
    body(
        "Four summarisation algorithms are compared on Yahoo Finance 1-minute OHLCV bars for five "
        "major stocks over a multi-day window. The evaluation covers reconstruction fidelity, "
        "anomaly detection quality, forecasting capability, and streaming throughput."
    ),
    sp(10),
    h2("1.1  Data Source"),
    body(
        "Historical 1-minute OHLCV (Open, High, Low, Close, Volume) bars were downloaded from "
        "Yahoo Finance for five symbols:"
    ),
    data_table(
        ["Symbol", "Company", "Sector", "Price Range (approx)", "Raw Bars"],
        [
            ["AAPL",  "Apple Inc.",         "Technology",   "$340 – $380", "1,950"],
            ["MSFT",  "Microsoft Corp.",     "Technology",   "$510 – $550", "1,950"],
            ["JPM",   "JPMorgan Chase",      "Financials",   "$335 – $360", "1,950"],
            ["XOM",   "ExxonMobil Corp.",    "Energy",       "$118 – $130", "1,950"],
            ["TSLA",  "Tesla Inc.",          "Automotive",   "$320 – $360", "1,950"],
        ],
        col_widths=[2.2*cm, 4.5*cm, 3*cm, 4*cm, 2.5*cm],
    ),
    sp(6),
    body(
        "Each bar contains: timestamp, open price, high price, low price, close price, "
        "and volume (shares traded). The dataset spans approximately 5 trading days "
        "of 1-minute resolution — 1,950 bars per symbol (390 bars/day × 5 days), "
        "totalling 9,750 raw events across all symbols."
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 2 — SYSTEM ARCHITECTURE
# ═══════════════════════════════════════════════════════════════
story += [
    h1("2. System Architecture"),
    hr(),
    body(
        "The pipeline is built entirely on <b>Apache Kafka</b> — a distributed, fault-tolerant "
        "event streaming platform. Each stage of the pipeline is a separate microservice that "
        "reads from one Kafka topic and writes to another. This decoupling allows each component "
        "to scale independently."
    ),
    sp(6),
    h2("2.1  Pipeline Stages"),

    h3("Stage 1 — Producer (data/raw/ → Kafka topic: raw-ticks)"),
    body(
        "Reads CSV files from disk (or streams live from Yahoo Finance API) and publishes "
        "each 1-minute bar as a JSON message to the <b>raw-ticks</b> Kafka topic. "
        "Each message contains all OHLCV fields plus a sequence number and symbol identifier."
    ),
    bullet("Topic: raw-ticks | Partitions: 1 per symbol | Key: symbol"),
    bullet("Message format: { symbol, ts, epoch, open, high, low, close, volume, seq }"),

    h3("Stage 2 — Processor (raw-ticks → processed-ticks)"),
    body(
        "Consumes raw tick messages and enriches each bar with derived features. "
        "These features are used both for display in the dashboard and as inputs to the "
        "summarisation scoring functions."
    ),
    data_table(
        ["Feature", "Formula", "Purpose"],
        [
            ["log_return",   "ln(close_t / close_{t-1})",          "Normalised price change"],
            ["simple_return","(close_t - close_{t-1}) / close_{t-1}","Pct price change"],
            ["roll_mean",    "mean(close, window=20)",               "Trend baseline"],
            ["roll_std",     "std(log_return, window=20)",           "Rolling volatility"],
            ["ewma_vol",     "EWMA(log_return², α=0.94)",            "Exponential volatility"],
            ["vol_z",        "(volume - vol_ma) / vol_std",          "Volume z-score"],
            ["rsi",          "RSI(close, period=14)",                "Momentum oscillator"],
            ["sma_short",    "SMA(close, 5)",                        "Short-term trend"],
            ["sma_long",     "SMA(close, 20)",                       "Long-term trend"],
        ],
        col_widths=[3*cm, 5.5*cm, 7.5*cm],
    ),

    sp(8),
    h3("Stage 3 — Summariser (processed-ticks → summary-ticks + drift-events)"),
    body(
        "The core of the system. Consumes enriched bars and runs the summarisation algorithm "
        "in a sliding 1-hour window (configurable via WINDOW_SECONDS). For each window:"
    ),
    bullet("Scores each incoming event by information content"),
    bullet("Maintains a priority queue of size ≤ budget (default: 12 events/symbol/window)"),
    bullet("Evicts the lowest-scoring event when the queue is full"),
    bullet("Runs the Page-Hinkley change-point detector on volume_ratio and log_return"),
    bullet("Boosts the budget when drift or high volatility is detected"),
    bullet("Publishes retained events to summary-ticks and drift signals to drift-events"),

    h3("Stage 4 — Consumer & Dashboard"),
    body(
        "Writes summarised events and metrics to JSONL files in data/out/. The Streamlit "
        "dashboard reads these files and renders all charts and explanations in real-time."
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 3 — ALGORITHMS
# ═══════════════════════════════════════════════════════════════
story += [
    h1("3. Summarisation Algorithms"),
    hr(),
    body(
        "Four algorithms were implemented and compared. All operate in a streaming (online) fashion "
        "— they process each event exactly once, with no look-ahead. All share the same retention "
        "budget (approximately 20% of raw events = 1 retained event per 5 raw events)."
    ),
    sp(8),

    h2("3.1  Uniform Sampling (Baseline)"),
    body(
        "The simplest possible approach. Every k-th event is retained, where k = ⌊N / budget⌋ "
        "and N is the window length. For a 30-bar window with budget 6, every 5th bar is kept."
    ),
    bullet("Retention: deterministic, evenly spaced in time"),
    bullet("Information awareness: none — no preference for high-information events"),
    bullet("Complexity: O(1) per event (just a counter)"),
    bullet("Throughput: highest (~399K events/sec in benchmark)"),
    bullet("Primary weakness: a price spike between two retained events is silently dropped"),

    sp(8),
    h2("3.2  Reservoir Sampling"),
    body(
        "Uses Vitter's Algorithm R to maintain a uniformly random sample of size ≤ budget "
        "from the stream seen so far. Each event has an equal probability of being in the "
        "final sample, regardless of its information content."
    ),
    bullet("Retention: statistically uniform — good for unbiased statistical estimation"),
    bullet("Information awareness: none — purely random, no anomaly preference"),
    bullet("Complexity: O(1) per event (random number comparison + possible swap)"),
    bullet("Throughput: ~263K events/sec"),
    bullet("Primary weakness: same as uniform — rare high-magnitude events may be dropped"),

    sp(8),
    h2("3.3  OHLC Aggregation"),
    body(
        "Divides the stream into fixed time windows and always retains exactly four events "
        "per window: the first bar (Open), the bar with the highest price (High), the bar "
        "with the lowest price (Low), and the last bar (Close). This mirrors the standard "
        "candlestick representation used throughout financial analysis."
    ),
    bullet("Retention: exactly 4 per window (Open, High, Low, Close bars)"),
    bullet("Information awareness: captures price extrema by design"),
    bullet("Complexity: O(1) per event (track running min/max)"),
    bullet("Throughput: ~219K events/sec"),
    bullet("Strength: highest extrema recall — always captures the worst/best price"),
    bullet("Weakness: volume anomalies and spike events may fall between O/H/L/C"),

    sp(8),
    h2("3.4  Adaptive Scoring (Proposed Method)"),
    body(
        "The main contribution of this study. Each event is assigned an <b>information score</b> "
        "based on three signals, then retained via a min-priority queue:"
    ),
    h3("Information Score Formula"),
    body("S(e) = w₁ · |log_return / roll_std| + w₂ · |vol_z| + w₃ · drift_flag"),
    data_table(
        ["Component", "What it measures", "Weight"],
        [
            ["| log_return / roll_std |", "How many standard deviations the price moved (z-score of return)", "0.5"],
            ["| vol_z |",                 "How unusual the trading volume is (volume z-score)",               "0.3"],
            ["drift_flag",               "1.0 if Page-Hinkley detector fired in this window, else 0.0",      "0.2"],
        ],
        col_widths=[5*cm, 8.5*cm, 2.5*cm],
    ),
    sp(4),
    h3("Dynamic Budget Boosting"),
    body(
        "When the EWMA volatility exceeds 1.5× its rolling average, or when the drift "
        "detector fires, the per-window budget is increased by 50% (capped at 2× base budget). "
        "This ensures that turbulent, high-information periods receive proportionally more "
        "representation in the summary."
    ),
    bullet("Base budget: 12 events/symbol/window (configurable)"),
    bullet("Boosted budget: up to 24 events/symbol/window during high-volatility periods"),
    bullet("Priority queue: min-heap of size ≤ budget; lowest-scoring event is evicted when full"),
    bullet("Complexity: O(log B) per event where B = current budget"),
    bullet("Throughput: ~50K events/sec (8× slower than uniform — the cost of intelligence)"),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 4 — EVALUATION METRICS
# ═══════════════════════════════════════════════════════════════
story += [
    h1("4. Evaluation Metrics — Complete Glossary"),
    hr(),
    body(
        "Every algorithm is evaluated across 11 metrics spanning three dimensions: "
        "price reconstruction fidelity, information preservation, and forecasting capability. "
        "All values are computed per stock, then averaged across the five symbols."
    ),
    sp(8),

    h2("4.1  Reconstruction Quality  (lower = better)"),
    h3("MAE — Mean Absolute Error"),
    body("MAE = (1/N) · Σ |price_raw(t) - price_reconstructed(t)|"),
    body(
        "The raw price at every minute is compared against the value obtained by linearly "
        "interpolating between the two nearest retained summary points. MAE reports the "
        "average absolute USD deviation. It treats all errors equally regardless of size."
    ),
    h3("RMSE — Root Mean Square Error"),
    body("RMSE = √( (1/N) · Σ (price_raw(t) - price_reconstructed(t))² )"),
    body(
        "Like MAE but squares errors before averaging, then takes the square root. "
        "This penalises large deviations (outlier errors) much more than MAE. "
        "An algorithm with low RMSE but higher MAE means its errors are small and consistent; "
        "high RMSE relative to MAE means occasional large reconstruction mistakes."
    ),
    h3("MAPE % — Mean Absolute Percentage Error"),
    body("MAPE = (1/N) · Σ |price_raw(t) - price_reconstructed(t)| / price_raw(t) × 100%"),
    body(
        "Scale-free version of MAE expressed as a percentage. Allows fair comparison across "
        "stocks with very different price levels (e.g., MSFT at $530 vs XOM at $125). "
        "A MAPE of 0.05% means reconstruction errors are less than 1/20th of a percent of price."
    ),
    sp(8),

    h2("4.2  Information Preservation  (higher = better)"),
    h3("Extrema Recall"),
    body("Extrema_Recall = (retained local peaks/troughs) / (total local peaks/troughs in raw)"),
    body(
        "Local peaks and troughs are identified using a sliding window peak-detection algorithm "
        "(prominence threshold = 0.5 × rolling std). These correspond to support/resistance "
        "levels in technical analysis. An algorithm that always retains these gets Extrema Recall = 1.0."
    ),
    h3("Spike Recall"),
    body("Spike_Recall = (retained spikes) / (total spikes in raw)"),
    body(
        "A 'spike' is any bar where |log_return| ≥ 3σ of the 20-bar rolling standard deviation. "
        "These are statistically rare events (< 1% of bars) with the highest information density — "
        "earnings releases, macro shocks, flash crashes, large institutional orders. "
        "Spike Recall is the primary criterion for this study: an ideal lossless summariser must achieve 1.0."
    ),
    h3("Volume Anomaly Recall"),
    body("Vol_Anom_Recall = (retained volume-anomaly bars) / (total volume-anomaly bars in raw)"),
    body(
        "A bar is a 'volume anomaly' when its volume z-score > 2.0 (i.e., volume is more than 2 "
        "standard deviations above the rolling 20-bar mean). Unusually high volume often precedes "
        "or accompanies major price moves and is a key leading indicator."
    ),
    h3("Anomaly Precision, Recall, and F1"),
    body("Precision = TP / (TP + FP)   |   Recall = TP / (TP + FN)   |   F1 = 2·P·R / (P+R)"),
    body(
        "Here, 'anomaly' = any event flagged as anomalous (price spike OR volume anomaly) "
        "in the raw stream. TP = anomaly bar correctly retained; FP = non-anomaly bar retained "
        "(wasted budget); FN = anomaly bar discarded. F1 is the harmonic mean — a single balanced score."
    ),
    sp(8),

    h2("4.3  Forecasting Quality"),
    h3("Forecast RMSE (summary)"),
    body(
        "An ARIMA(1,1,1) model is fitted to the summary stream and used to make 1-step-ahead "
        "out-of-sample forecasts. RMSE measures the accuracy of these forecasts. The closer "
        "this is to the RMSE when ARIMA is fitted on the raw stream (Forecast RMSE raw), the "
        "better the summary preserves price predictability."
    ),
    h3("Forecast Direction Accuracy"),
    body(
        "Of the 1-step forecasts, what percentage correctly predicted the direction of the "
        "next price move (up vs. down)? A random coin-flip gives 50%. Values above 50% are "
        "economically meaningful. Values below 50% suggest the summary introduced directional bias."
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 5 — RESULTS
# ═══════════════════════════════════════════════════════════════
story += [
    h1("5. Evaluation Results"),
    hr(),
    body(
        "All results below are means across the five stock symbols unless otherwise noted. "
        "Bold values in each row highlight the best-performing algorithm for that metric."
    ),
    sp(8),

    h2("5.1  Mean Evaluation Scores — All Algorithms"),
]

# Build results table from evaluation.json
algos   = ["uniform", "ohlc", "reservoir", "adaptive"]
metrics_disp = [
    ("Retained %",          "retained_pct",          "%",   False),
    ("Compression Ratio",   "compression_ratio",     "×",   False),
    ("MAE (USD)",           "mae",                   "$",   True),
    ("RMSE (USD)",          "rmse",                  "$",   True),
    ("MAPE (%)",            "mape_pct",              "%",   True),
    ("Extrema Recall",      "extrema_recall",        "",    False),
    ("Spike Recall",        "spike_recall",          "",    False),
    ("Vol-Anom Recall",     "volume_anomaly_recall", "",    False),
    ("Anom Precision",      "anom_precision",        "",    False),
    ("Anom Recall",         "anom_recall",           "",    False),
    ("Anom F1",             "anom_f1",               "",    False),
    ("Forecast RMSE",       "fc_rmse_summary",       "",    True),
    ("Forecast Dir-Acc",    "fc_dir_acc_summary",    "",    False),
]

means = {a: ev[a]["_mean"] for a in algos}

def fmt(val, unit, lower_better):
    if unit == "$": return f"${val:.4f}"
    if unit == "%": return f"{val:.2f}%"
    if unit == "×": return f"{val:.2f}×"
    return f"{val:.4f}"

headers_res = ["Metric"] + [a.upper() for a in algos]
rows_res    = []
for label, key, unit, lb in metrics_disp:
    vals   = [means[a].get(key, 0) for a in algos]
    best   = min(vals) if lb else max(vals)
    best_i = vals.index(best)
    row    = [label]
    for i, (a, v) in enumerate(zip(algos, vals)):
        s = fmt(v, unit, lb)
        row.append(f"★ {s}" if i == best_i else s)
    rows_res.append(row)

story.append(data_table(headers_res, rows_res,
                        col_widths=[3.8*cm, 3.5*cm, 3.5*cm, 3.5*cm, 3.5*cm]))
story.append(sp(4))
story.append(caption("★ = best result for that metric. For MAE/RMSE/MAPE/Forecast RMSE: lower is better. All others: higher is better."))
story.append(sp(10))

story += [
    h2("5.2  Key Findings"),

    h3("Finding 1 — Adaptive achieves near-perfect spike retention"),
    body(
        f"Adaptive spike recall = {means['adaptive']['spike_recall']:.1%} vs "
        f"reservoir {means['reservoir']['spike_recall']:.1%} and "
        f"uniform {means['uniform']['spike_recall']:.1%}. "
        "The dynamic information scoring directly optimises for this — events with "
        "|log_return| ≥ 3σ receive the highest information scores and are virtually "
        "never evicted from the priority queue. This is the central result of the study."
    ),

    h3("Finding 2 — Adaptive dominates volume anomaly retention"),
    body(
        f"Volume anomaly recall: Adaptive {means['adaptive']['volume_anomaly_recall']:.1%}, "
        f"OHLC {means['ohlc']['volume_anomaly_recall']:.1%}, "
        f"Uniform {means['uniform']['volume_anomaly_recall']:.1%}, "
        f"Reservoir {means['reservoir']['volume_anomaly_recall']:.1%}. "
        "The vol_z term in the scoring function directly captures unusual volume events."
    ),

    h3("Finding 3 — OHLC maximises extrema recall"),
    body(
        f"OHLC extrema recall = {means['ohlc']['extrema_recall']:.1%} vs "
        f"adaptive {means['adaptive']['extrema_recall']:.1%}. "
        "By design, OHLC always keeps the high and low bar of each window, "
        "capturing price peaks and troughs. Adaptive sacrifices some extrema recall "
        "to focus on anomaly events."
    ),

    h3("Finding 4 — The fundamental trade-off"),
    body(
        "No algorithm dominates all metrics simultaneously. OHLC/Uniform achieve "
        f"lower reconstruction error (OHLC RMSE: {means['ohlc']['rmse']:.4f}, "
        f"Adaptive RMSE: {means['adaptive']['rmse']:.4f}) because they space retained "
        "points evenly, minimising interpolation gaps. Adaptive accepts higher RMSE "
        "in exchange for near-perfect anomaly capture. This is the core "
        "information-compression trade-off this study quantifies."
    ),

    h3("Finding 5 — Forecasting quality is preserved"),
    body(
        "All algorithms achieve forecast RMSE within 2–8% of the raw-stream ARIMA baseline, "
        "confirming that the compressed summary streams retain sufficient price structure for "
        "1-step-ahead prediction. Direction accuracy is near 49–51% across all methods "
        "— close to random, consistent with the Efficient Market Hypothesis for short horizons."
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 5.3 — PER STOCK RESULTS
# ═══════════════════════════════════════════════════════════════
story += [
    h2("5.3  Per-Stock Spike Recall"),
    body(
        "The table below shows spike recall for each algorithm and each stock individually. "
        "Adaptive achieves 100% (1.000) on AAPL, JPM, XOM, and TSLA. MSFT scores 0.917 "
        "because MSFT has the highest absolute price volatility and the most spikes in the "
        "dataset — the adaptive budget was occasionally exhausted before all spikes could be retained."
    ),
]

stocks = ["AAPL", "JPM", "MSFT", "TSLA", "XOM"]
spike_rows = []
for stock in stocks:
    row = [stock]
    for a in algos:
        v = ev[a][stock]["spike_recall"]
        row.append(f"{'★ ' if v >= 0.98 else ''}{v:.3f}")
    spike_rows.append(row)
story.append(data_table(["Stock"] + [a.upper() for a in algos], spike_rows,
                        col_widths=[3*cm, 4*cm, 4*cm, 4*cm, 4*cm]))
story.append(sp(4))
story.append(caption("★ = near-perfect (≥ 98%) spike recall."))
story.append(sp(10))

story += [
    h2("5.4  Per-Stock RMSE"),
    body(
        "RMSE values differ dramatically across stocks because they depend on absolute price level "
        "and volatility. TSLA ($340 avg, high volatility) has much higher RMSE than XOM ($125 avg, "
        "low volatility). Compare algorithms within each row, not across stocks."
    ),
]

rmse_rows = []
for stock in stocks:
    row = [stock]
    vals = [ev[a][stock]["rmse"] for a in algos]
    best = min(vals)
    for v in vals:
        row.append(f"{'★ ' if v == best else ''}${v:.4f}")
    rmse_rows.append(row)
story.append(data_table(["Stock"] + [a.upper() for a in algos], rmse_rows,
                        col_widths=[3*cm, 4*cm, 4*cm, 4*cm, 4*cm]))
story.append(sp(4))
story.append(caption("★ = lowest RMSE for that stock. Units: USD."))
story.append(PageBreak())

# ═══════════════════════════════════════════════════════════════
# SECTION 6 — BENCHMARK
# ═══════════════════════════════════════════════════════════════
story += [
    h1("6. Streaming Benchmark"),
    hr(),
    body(
        "The benchmark measures raw in-process performance of each algorithm — isolated from "
        "Kafka network overhead — on a 2,500-event stream (5 symbols × 500 bars). "
        "All algorithms were run on the same hardware with the same Python environment."
    ),
    sp(8),
    h2("6.1  Per-Algorithm Performance"),
]

algo_df = bench["per_algorithm"]
bench_rows = []
for row in algo_df:
    bench_rows.append([
        row["algorithm"].upper(),
        f"{row['throughput_eps']/1000:.1f}K ev/s",
        f"{row['lat_us_p50']:.2f} µs",
        f"{row['lat_us_p95']:.2f} µs",
        f"{row['lat_us_p99']:.2f} µs",
        f"{row['peak_mem_mb']:.2f} MB",
    ])

story.append(data_table(
    ["Algorithm", "Throughput", "Latency p50", "Latency p95", "Latency p99", "Peak Memory"],
    bench_rows,
    col_widths=[3.2*cm, 3.2*cm, 2.8*cm, 2.8*cm, 2.8*cm, 3.2*cm],
))
story += [
    sp(6),
    body(
        "<b>Throughput</b>: Uniform is fastest (399K ev/s) — zero scoring overhead. "
        "OHLC (219K) and Reservoir (263K) are moderately slower. Adaptive (50K) is "
        "~8× slower than Uniform because it: (1) computes a 3-component information score per event, "
        "(2) performs O(log B) priority-queue operations, and (3) runs the Page-Hinkley "
        "change-point detector. This overhead is acceptable for Kafka consumers "
        "where network I/O is typically the bottleneck, not CPU."
    ),
    body(
        "<b>Latency p99</b>: Adaptive's p99 (110 µs) is notably higher than its p50 (17 µs). "
        "This tail latency occurs when the budget is redistributed across symbols or when a "
        "drift detection triggers a budget boost — these operations involve additional computation. "
        "For real-time trading applications, sub-100 µs p99 is desirable; Adaptive's current "
        "p99 is borderline but can be optimised with a faster heap implementation."
    ),
    sp(10),
    h2("6.2  Budget Sweep — Resource vs Quality Trade-off"),
    body(
        "The budget sweep varies the per-window retention budget from 6 to 48 events/symbol "
        "and measures how retained count and latency change."
    ),
]

bud_rows = []
for row in bench["budget_sweep"]:
    bud_rows.append([
        str(row["budget"]),
        str(row["retained"]),
        f"{row['throughput_eps']/1000:.1f}K",
        f"{row['lat_us_p50']:.1f} µs",
        f"{row['lat_us_p99']:.1f} µs",
        f"{row['peak_mem_mb']:.2f} MB",
    ])

story.append(data_table(
    ["Budget\n(ev/win)", "Retained\nEvents", "Throughput", "Latency\np50", "Latency\np99", "Memory"],
    bud_rows,
    col_widths=[2.5*cm, 2.8*cm, 3*cm, 3*cm, 3*cm, 3*cm],
))
story += [
    sp(6),
    body(
        "Retained events grow linearly with budget (expected). p99 latency grows slowly "
        "(from 300 µs at budget=6 to 492 µs at budget=48) because larger queues require "
        "more comparisons during eviction. Throughput remains stable (~6.1K ev/s) across "
        "all budget levels, confirming that the bottleneck is the scoring function (constant "
        "per event), not the queue operations (logarithmic in budget)."
    ),
    sp(10),
    h2("6.3  Scale Sweep — Horizontal Scalability"),
    body(
        "The scale sweep increases the number of parallel symbol streams (5 → 20 → 50) "
        "while keeping per-symbol budget constant."
    ),
]

sc_rows = []
for row in bench["scale_sweep"]:
    sc_rows.append([
        str(row["n_symbols"]),
        str(row["events"]),
        str(row["retained"]),
        f"{row['throughput_eps']/1000:.1f}K",
        f"{row['lat_us_p50']:.1f} µs",
        f"{row['peak_mem_mb']:.2f} MB",
    ])

story.append(data_table(
    ["Symbols", "Events", "Retained", "Throughput", "Latency p50", "Peak Memory"],
    sc_rows,
    col_widths=[2.5*cm, 2.5*cm, 2.5*cm, 3*cm, 3*cm, 3.5*cm],
))
story += [
    sp(6),
    body(
        "Throughput stays approximately flat (~12K ev/s) as symbols scale from 5 to 50. "
        "This demonstrates <b>horizontal scalability</b>: per-symbol state is fully independent "
        "(no cross-symbol synchronisation), and Kafka's partition-based routing allows adding "
        "consumer replicas linearly."
    ),
    body(
        "Memory grows linearly: 0.16 MB (5 symbols) → 1.60 MB (50 symbols), confirming "
        "<b>O(S × W) space complexity</b> where S = number of symbols and W = window size "
        "(retained events per symbol per window). At 50 symbols, 1.6 MB total state is "
        "extremely resource-efficient for an edge deployment."
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 7 — DASHBOARD GUIDE
# ═══════════════════════════════════════════════════════════════
story += [
    h1("7. Dashboard User Guide"),
    hr(),
    body(
        "The interactive Streamlit dashboard runs at http://localhost:8501. It has two tabs: "
        "<b>Stock Monitor</b> and <b>System & Evaluation</b>."
    ),
    sp(8),
    h2("7.1  Sidebar Controls"),
    data_table(
        ["Control", "What it does"],
        [
            ["Stock Symbol",        "Select which of the 5 stocks to view in the Stock Monitor tab"],
            ["Summarisation Method","Overlay a different algorithm's retained points on the price chart"],
            ["Max points shown",    "Limit rendered data points (reduce for faster loading)"],
            ["Auto-refresh",        "Automatically reload the dashboard every N seconds (live Kafka mode)"],
            ["Refresh interval",    "How often to reload in auto-refresh mode (2–30 seconds)"],
        ],
        col_widths=[5*cm, 11*cm],
    ),
    sp(10),
    h2("7.2  Stock Monitor Tab"),
    h3("KPI Strip (5 metrics at the top)"),
    data_table(
        ["KPI", "Meaning"],
        [
            ["Raw Events Shown",    "Total 1-min bars loaded for this stock"],
            ["Retained Events",     "Bars kept by the selected algorithm (% = retention rate)"],
            ["Compression Ratio",   "Raw ÷ Retained — higher means more aggressive compression"],
            ["Significant Spikes",  "Bars with |log-return| ≥ 3σ in the visible window"],
            ["Drift Events",        "Page-Hinkley detector firings for this symbol"],
        ],
        col_widths=[5*cm, 11*cm],
    ),
    sp(6),
    h3("4-Panel Main Chart"),
    data_table(
        ["Panel", "What is shown", "How to read it"],
        [
            ["Price",          "Raw close (grey), retained (colour), discarded (✕), spikes (◆), SMAs (dotted), drift (vertical red dash)",
             "Gap between grey and coloured line = compression. ◆ should ideally overlap with coloured line."],
            ["Volume",         "Shares traded per minute, heat-coloured blue",
             "Brighter = higher activity. Volume spikes often precede price spikes."],
            ["EWMA Volatility","Exponentially-weighted moving σ of log-returns, filled area",
             "Rises during high-uncertainty regimes (earnings, macro). Adaptive boosts budget here."],
            ["RSI-14",         "Relative Strength Index, 0–100 scale",
             ">70 = overbought (expect reversal down). <30 = oversold (expect reversal up). ~50 = neutral."],
        ],
        col_widths=[2.5*cm, 5.5*cm, 8*cm],
    ),
    sp(6),
    h3("Distribution Comparison Charts"),
    bullet("Price histogram: Coloured = retained, grey = discarded. Good summariser covers full price range."),
    bullet("Volume box-plot: Retained box should have higher median than discarded — algorithm prefers high-volume bars."),

    h3("Log-Return Timeline"),
    bullet("Green bars = price rose; red bars = price fell. Height = magnitude."),
    bullet("Blue bands = ±1σ and ±2σ rolling volatility. Bars outside ±2σ = spikes the algorithm must capture."),
    bullet("Coloured circles = events retained by selected algorithm — verify spike capture visually."),

    sp(10),
    h2("7.3  System & Evaluation Tab"),
    data_table(
        ["Section", "What it shows"],
        [
            ["Pipeline Overview",          "Total raw events, retained count, compression ratio, live Kafka metrics"],
            ["Retained Events per Algo",   "Bar chart: how many events each algorithm keeps in total"],
            ["Metric Glossary",            "Full explanation of all 11 evaluation metrics"],
            ["Algorithm Quality Radar",    "Hexagonal spider chart: bigger polygon = better across all quality axes"],
            ["Anomaly Quality vs Error",   "Side-by-side bars: anomaly detection (↑) vs reconstruction error (↓)"],
            ["Full Metric Table",          "All 11 metrics for all 4 algorithms in one colour-coded table"],
            ["RMSE Heatmap",               "Stock × Algorithm grid showing reconstruction RMSE"],
            ["Spike Recall per Stock",     "Grouped bars: which algorithm captured extreme moves per stock"],
            ["Benchmark Results",          "Throughput and latency comparison across algorithms"],
            ["Budget Sweep",               "Resource–quality trade-off curve for adaptive algorithm"],
            ["Scale Sweep",                "Throughput and memory vs number of parallel symbol streams"],
            ["Budget Allocation",          "Per-window, per-symbol retention budget over time"],
            ["Budget Utilisation",         "% of budget used per window (100% = fully loaded)"],
        ],
        col_widths=[5*cm, 11*cm],
    ),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# SECTION 8 — CONCLUSIONS
# ═══════════════════════════════════════════════════════════════
story += [
    h1("8. Conclusions & Key Takeaways"),
    hr(),
    sp(4),
    h2("8.1  What We Built"),
    bullet("A complete Kafka-based streaming analytics pipeline for 5 Yahoo Finance stocks"),
    bullet("Four online (streaming) summarisation algorithms: Uniform, Reservoir, OHLC, Adaptive"),
    bullet("A comprehensive evaluation framework with 11 metrics across 3 dimensions"),
    bullet("A real-time Streamlit dashboard with 15+ interactive charts and full explanations"),
    sp(10),

    h2("8.2  What the Results Prove"),
    bullet(
        "Adaptive achieves 98.3% average spike recall — capturing nearly every extreme price "
        "move while still compressing the stream by 5.3×."
    ),
    bullet(
        "Adaptive achieves 89.9% volume anomaly recall — far above Uniform (30%) and "
        "Reservoir (20.7%) — by directly scoring volume z-score."
    ),
    bullet(
        "The cost: Adaptive has ~8× lower throughput (50K vs 399K ev/s) and higher "
        "RMSE than OHLC/Uniform. This is the information-preservation trade-off."
    ),
    bullet(
        "OHLC is the best choice when extrema recall is the primary concern (71.7% vs "
        "Adaptive's 42.4%) — e.g., technical analysis applications."
    ),
    bullet(
        "The system scales horizontally: throughput is stable from 5 to 50 parallel "
        "symbol streams with only linear memory growth."
    ),
    bullet(
        "All algorithms preserve forecasting quality within 2–8% of the raw-stream ARIMA baseline."
    ),
    sp(10),

    h2("8.3  Practical Guidance — When to Use Each Algorithm"),
    data_table(
        ["Use case", "Recommended Algorithm", "Reason"],
        [
            ["Anomaly/fraud detection",        "Adaptive",   "Maximises spike + volume anomaly recall"],
            ["Technical charting (candles)",   "OHLC",       "Best extrema recall, standard format"],
            ["Statistical sampling/analytics", "Reservoir",  "Unbiased random sample, proven theory"],
            ["Maximum speed / edge devices",   "Uniform",    "Zero overhead, 8× faster than Adaptive"],
            ["Balanced general use",           "Adaptive",   "Best overall F1; acceptable reconstruction"],
        ],
        col_widths=[5*cm, 4.5*cm, 6.5*cm],
    ),
    sp(10),
    h2("8.4  Limitations & Future Work"),
    bullet("Budget tuning is currently manual — an auto-tuning controller could optimise budget based on observed recall targets."),
    bullet("The scoring weights (0.5, 0.3, 0.2) were set heuristically — a machine learning approach could learn optimal weights from labelled data."),
    bullet("Only 5 stocks over 5 days were studied — a larger dataset spanning different market regimes would strengthen the conclusions."),
    bullet("ARIMA forecasting is a simple baseline — LSTM or Transformer models on compressed streams are a natural extension."),
    bullet("The pipeline currently runs single-node — a true distributed Kafka cluster with consumer groups and partition rebalancing would demonstrate production-scale performance."),
    PageBreak(),
]

# ═══════════════════════════════════════════════════════════════
# APPENDIX — CONFIGURATION
# ═══════════════════════════════════════════════════════════════
story += [
    h1("Appendix A — Configuration Reference"),
    hr(),
    data_table(
        ["Parameter", "Default", "Description"],
        [
            ["WINDOW_SECONDS",    "3600",   "Size of each processing window in seconds (1 hour)"],
            ["BUDGET_PER_SYMBOL", "12",     "Base max events retained per symbol per window"],
            ["BAR_SECONDS",       "60",     "Raw bar interval (1-minute data = 60 s)"],
            ["KAFKA_BOOTSTRAP",   "localhost:9092", "Kafka broker address"],
            ["RAW_TOPIC",         "raw-ticks",      "Kafka topic for raw OHLCV bars"],
            ["PROCESSED_TOPIC",   "processed-ticks","Kafka topic for enriched bars"],
            ["SUMMARY_TOPIC",     "summary-ticks",  "Kafka topic for retained summary events"],
            ["DRIFT_TOPIC",       "drift-events",   "Kafka topic for Page-Hinkley drift signals"],
        ],
        col_widths=[4.5*cm, 4*cm, 7.5*cm],
    ),
    sp(10),
    h1("Appendix B — Project File Structure"),
    hr(),
    data_table(
        ["File / Directory", "Purpose"],
        [
            ["producer/",            "Kafka producer: reads CSV and publishes to raw-ticks"],
            ["processor/",           "Enriches raw bars with features, publishes to processed-ticks"],
            ["summariser/",          "Core summarisation logic (adaptive scoring + drift detection)"],
            ["consumer/",            "Writes summary output to data/out/ JSONL files"],
            ["analytics/",           "Offline evaluation (evaluation.py) and benchmark (benchmark.py)"],
            ["dashboard/app.py",     "Streamlit dashboard — all charts and explanations"],
            ["data/raw/",            "Raw CSV files from Yahoo Finance"],
            ["data/out/",            "Output: processed.jsonl, summary.jsonl, evaluation.json, etc."],
            ["run_demo.py",          "End-to-end demo without Kafka (runs all stages in-process)"],
            ["docker-compose.yml",   "Docker configuration for Kafka + Zookeeper"],
        ],
        col_widths=[5*cm, 11*cm],
    ),
    sp(10),
    h1("Appendix C — Output File Reference"),
    hr(),
    data_table(
        ["File", "Format", "Contents"],
        [
            ["processed.jsonl",  "JSONL", "One line per enriched bar: all OHLCV fields + all derived features"],
            ["summary.jsonl",    "JSONL", "One line per retained summary event: includes method and seq"],
            ["drift.jsonl",      "JSONL", "One line per Page-Hinkley drift detection: symbol, epoch, detector, feature, value"],
            ["windows.jsonl",    "JSONL", "Per-window statistics: budget, retained, utilisation, boosted flag"],
            ["evaluation.json",  "JSON",  "Full 11-metric evaluation results for all algorithms and all stocks"],
            ["benchmark.json",   "JSON",  "Throughput, latency, memory for per_algorithm, budget_sweep, scale_sweep"],
            ["metrics.json",     "JSON",  "Live pipeline metrics: RSS, CPU, throughput, latency, consumer_lag (Kafka mode only)"],
        ],
        col_widths=[3.5*cm, 2*cm, 10.5*cm],
    ),
]

# ── Build PDF ─────────────────────────────────────────────────────────────────
doc = SimpleDocTemplate(
    str(PDF_PATH),
    pagesize=A4,
    leftMargin=2*cm, rightMargin=2*cm,
    topMargin=2.5*cm, bottomMargin=2.5*cm,
    title="Adaptive Information-Preserving Summarisation — Technical Report",
    author="Adaptive Stock Stream Analytics",
    subject="Kafka-Based Streaming Analytics on Yahoo Finance Data",
)

doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(f"✅ PDF written to: {PDF_PATH}  ({PDF_PATH.stat().st_size // 1024} KB)")
