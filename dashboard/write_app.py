"""Helper: writes the new app.py"""
import pathlib, textwrap

content = r'''"""Streamlit dashboard — Adaptive Information-Preserving Summarisation
Run:  streamlit run dashboard/app.py
Reads JSONL / JSON files written by the summariser service (or run_demo.py) in data/out/.
"""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from common.config import OUT_DIR

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Adaptive Stock Stream — Kafka Analytics",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
html, body, [data-testid="stAppViewContainer"] {
    background: #0d1117; color: #e6edf3;
    font-family: 'Inter', 'Segoe UI', sans-serif;
}
[data-testid="stSidebar"] { background: #161b22; border-right: 1px solid #30363d; }
[data-testid="stSidebar"] * { color: #c9d1d9 !important; }
[data-baseweb="tab-list"] {
    background: #161b22; border-radius: 10px; padding: 4px; gap: 4px;
}
[data-baseweb="tab"] { border-radius: 8px; color: #8b949e; font-weight: 500; }
[aria-selected="true"][data-baseweb="tab"] {
    background: linear-gradient(135deg, #1f6feb, #388bfd); color: white !important;
}
[data-testid="stMetric"] {
    background: #161b22; border: 1px solid #21262d;
    border-radius: 12px; padding: 16px 20px;
}
[data-testid="stMetricLabel"] {
    color: #8b949e !important; font-size: 0.75rem;
    letter-spacing: .05em; text-transform: uppercase;
}
[data-testid="stMetricValue"] {
    color: #58a6ff !important; font-size: 1.5rem; font-weight: 700;
}
.section-header {
    font-size: 1.1rem; font-weight: 600; color: #58a6ff;
    border-left: 3px solid #1f6feb; padding-left: 10px;
    margin: 28px 0 10px 0;
}
.explain-box {
    background: #161b22; border: 1px solid #21262d; border-left: 3px solid #388bfd;
    border-radius: 8px; padding: 14px 18px; margin: 8px 0 20px 0;
    color: #8b949e; font-size: 0.84rem; line-height: 1.65;
}
.hero-title {
    font-size: 1.9rem; font-weight: 800;
    background: linear-gradient(135deg, #58a6ff, #bc8cff);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    margin-bottom: 4px;
}
.hero-sub { color: #8b949e; font-size: 0.9rem; margin-bottom: 20px; }
.legend-pill {
    display: inline-block; border-radius: 20px; padding: 3px 10px;
    font-size: 0.74rem; font-weight: 600; margin: 2px 3px;
}
</style>
""", unsafe_allow_html=True)

# ── Plotly shared dark theme ──────────────────────────────────────────────────
_PT = dict(
    template="plotly_dark",
    paper_bgcolor="#0d1117",
    plot_bgcolor="#0d1117",
    font=dict(family="Inter, sans-serif", color="#c9d1d9", size=12),
    margin=dict(l=65, r=35, t=55, b=55),
    legend=dict(
        bgcolor="#161b22", bordercolor="#30363d", borderwidth=1,
        font=dict(size=11), orientation="h",
        yanchor="bottom", y=1.02, xanchor="right", x=1,
    ),
    xaxis=dict(gridcolor="#21262d", zerolinecolor="#30363d"),
    yaxis=dict(gridcolor="#21262d", zerolinecolor="#30363d"),
)

ALGO_COLORS = {
    "adaptive":  "#58a6ff",
    "ohlc":      "#3fb950",
    "reservoir": "#d2a8ff",
    "uniform":   "#ffa657",
}

# ── Data helpers ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=2)
def load_jsonl(name: str) -> pd.DataFrame:
    f = OUT_DIR / name
    if not f.exists():
        return pd.DataFrame()
    rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()]
    return pd.DataFrame(rows)

@st.cache_data(ttl=2)
def load_json(name: str) -> dict:
    f = OUT_DIR / name
    return json.loads(f.read_text()) if f.exists() else {}

def _hex_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

def algo_fill(algo: str, alpha: float = 0.15) -> str:
    r, g, b = _hex_rgb(ALGO_COLORS.get(algo, "#58a6ff"))
    return f"rgba({r},{g},{b},{alpha})"

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Controls")
    proc0   = load_jsonl("processed.jsonl")
    symbols = sorted(proc0.symbol.unique()) if not proc0.empty else []
    symbol  = st.selectbox("📈 Stock Symbol", symbols) if symbols else None

    st.markdown("---")
    method = st.selectbox(
        "🔬 Summarisation Method",
        ["adaptive", "ohlc", "uniform", "reservoir"],
        help="Which algorithm's retained events to overlay on the price chart."
    )
    max_pts = st.slider("Max points shown", 200, 5000, 2000, 100,
                        help="Limit rendered points for performance.")
    st.markdown("---")
    auto  = st.checkbox("🔄 Auto-refresh (live Kafka)", value=False)
    every = st.slider("Refresh interval (s)", 2, 30, 5)
    st.markdown("---")
    st.markdown("### 🎨 Legend")
    st.markdown("""
    <div>
      <span class='legend-pill' style='background:#1f6feb22;color:#58a6ff;border:1px solid #58a6ff'>● Raw close</span>
      <span class='legend-pill' style='background:#3fb95022;color:#3fb950;border:1px solid #3fb950'>● Retained</span>
      <span class='legend-pill' style='background:#55555522;color:#8b949e;border:1px solid #555'>✕ Discarded</span>
      <span class='legend-pill' style='background:#ff7b7222;color:#ff7b72;border:1px solid #ff7b72'>◆ Spike</span>
      <span class='legend-pill' style='background:#ffa65722;color:#ffa657;border:1px solid #ffa657'>─ SMA-S</span>
      <span class='legend-pill' style='background:#56d36422;color:#56d364;border:1px solid #56d364'>─ SMA-L</span>
      <span class='legend-pill' style='background:#ff7b7222;color:#ff7b72;border:1px solid #ff7b72'>⋯ Drift</span>
    </div>
    """, unsafe_allow_html=True)

# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown("""
<div class='hero-title'>Adaptive Information-Preserving Summarisation</div>
<div class='hero-sub'>
  Kafka-based streaming analytics on Yahoo Finance stock-market data &nbsp;|&nbsp;
  Comparing <b>Adaptive</b>, <b>OHLC</b>, <b>Uniform</b> and <b>Reservoir</b> summarisation algorithms
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — Stock Monitor
# ══════════════════════════════════════════════════════════════════════════════
def stock_tab():
    proc, summ, drift = (
        load_jsonl("processed.jsonl"),
        load_jsonl("summary.jsonl"),
        load_jsonl("drift.jsonl"),
    )
    if proc.empty or symbol is None:
        st.info("🚀 No data yet — run `python run_demo.py` or start the Kafka services.")
        return

    p = proc[proc.symbol == symbol].tail(max_pts).copy()
    p["t"] = pd.to_datetime(p.epoch, unit="s")

    s = (summ[(summ.symbol == symbol) & (summ.method == method)]
         if not summ.empty else pd.DataFrame())
    s = s[s.epoch >= p.epoch.min()] if not s.empty else s

    kept = set(s.seq) if not s.empty else set()
    if not s.empty and "seqs" in s.columns:
        for q in s.seqs.dropna():
            kept.update(q)
    p["kept"] = p.seq.isin(kept)
    p["sig"]  = (p.log_return.abs() / p.roll_std.replace(0, np.nan)) >= 3

    drift_sym = (drift[(drift.symbol == symbol) & (drift.epoch >= p.epoch.min())]
                 if not drift.empty else pd.DataFrame())

    # ── KPI strip ─────────────────────────────────────────────────────────────
    total_raw   = len(p)
    total_kept  = int(p.kept.sum())
    compression = total_raw / total_kept if total_kept else 0
    n_spikes    = int(p.sig.sum())
    n_drift     = len(drift_sym)

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Raw Events Shown",          f"{total_raw:,}")
    k2.metric("Retained Events",           f"{total_kept:,}",
              delta=f"{100*total_kept/total_raw:.1f}% kept" if total_raw else None)
    k3.metric("Compression Ratio",         f"{compression:.2f}×")
    k4.metric("Significant Price Spikes",  f"{n_spikes}")
    k5.metric("Drift Events",              f"{n_drift}")

    st.markdown("""
    <div class='explain-box'>
    <b>Reading the KPIs:</b><br>
    &nbsp;&nbsp;• <b>Raw Events</b> = total 1-minute OHLCV bars loaded for this symbol in the selected window.<br>
    &nbsp;&nbsp;• <b>Retained Events</b> = bars the selected algorithm decided to keep in its output summary
    (shown as coloured circles on the chart). The delta shows the retention percentage.<br>
    &nbsp;&nbsp;• <b>Compression Ratio</b> = Raw ÷ Retained — a ratio of 5× means every retained bar
    represents 5 raw bars on average.<br>
    &nbsp;&nbsp;• <b>Significant Price Spikes</b> = bars where |log-return| ≥ 3σ of the 20-bar rolling
    standard deviation — statistically extreme price moves that the system must always capture.<br>
    &nbsp;&nbsp;• <b>Drift Events</b> = how many times the Page-Hinkley change-point detector fired for
    this symbol, indicating a sudden distributional shift in volume or returns.
    </div>
    """, unsafe_allow_html=True)

    # ── 4-panel chart ─────────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>📉 Price · Volume · Volatility · RSI</div>",
                unsafe_allow_html=True)

    fig = make_subplots(
        rows=4, cols=1, shared_xaxes=True,
        row_heights=[0.46, 0.18, 0.18, 0.18],
        vertical_spacing=0.055,
        subplot_titles=(
            f"Close Price — Raw vs {method.upper()} Summary  ({symbol})",
            "Volume  (shares traded per 1-min bar)",
            "EWMA Volatility  (exponentially-weighted moving σ of log-returns)",
            "RSI-14  (momentum oscillator — overbought > 70, oversold < 30)",
        ),
    )

    # Row 1 — price
    fig.add_trace(go.Scatter(
        x=p.t, y=p.close, name="Raw close",
        line=dict(color="#3d5068", width=1),
        hovertemplate="%{x|%Y-%m-%d %H:%M}<br>Close: $%{y:.2f}<extra>Raw</extra>",
    ), 1, 1)

    d = p[~p.kept]
    if not d.empty:
        fig.add_trace(go.Scatter(
            x=d.t, y=d.close, mode="markers", name="Discarded",
            marker=dict(color="#444d56", size=3, symbol="x"),
            hovertemplate="%{x|%H:%M} · $%{y:.2f} (discarded)<extra></extra>",
        ), 1, 1)

    k = p[p.kept]
    if not k.empty:
        fig.add_trace(go.Scatter(
            x=k.t, y=k.close, mode="lines+markers",
            name=f"Retained ({method})",
            line=dict(color=ALGO_COLORS.get(method, "#58a6ff"), width=2),
            marker=dict(size=5, line=dict(width=1, color="#0d1117")),
            hovertemplate="%{x|%Y-%m-%d %H:%M}<br>Close: $%{y:.2f}<extra>Retained</extra>",
        ), 1, 1)

    sg = p[p.sig]
    if not sg.empty:
        fig.add_trace(go.Scatter(
            x=sg.t, y=sg.close, mode="markers", name="|log-ret| ≥ 3σ spike",
            marker=dict(color="#ff7b72", size=12, symbol="diamond-open",
                        line=dict(width=2, color="#ff7b72")),
            hovertemplate="%{x|%H:%M} · $%{y:.2f} — EXTREME MOVE<extra></extra>",
        ), 1, 1)

    if "sma_short" in p.columns:
        fig.add_trace(go.Scatter(
            x=p.t, y=p.sma_short, name="SMA-short (5)",
            line=dict(color="#ffa657", width=1.2, dash="dot"),
            hovertemplate="SMA-short: $%{y:.2f}<extra></extra>",
        ), 1, 1)
    if "sma_long" in p.columns:
        fig.add_trace(go.Scatter(
            x=p.t, y=p.sma_long, name="SMA-long (20)",
            line=dict(color="#56d364", width=1.2, dash="dot"),
            hovertemplate="SMA-long: $%{y:.2f}<extra></extra>",
        ), 1, 1)

    # Row 2 — volume (heat-colour by magnitude)
    fig.add_trace(go.Bar(
        x=p.t, y=p.volume, name="Volume",
        marker=dict(
            color=p.volume,
            colorscale=[[0, "#1a3550"], [0.6, "#1b6ca8"], [1, "#58a6ff"]],
            showscale=False,
        ),
        hovertemplate="%{x|%H:%M}<br>Volume: %{y:,.0f} shares<extra></extra>",
    ), 2, 1)

    # Row 3 — EWMA volatility
    if "ewma_vol" in p.columns:
        fig.add_trace(go.Scatter(
            x=p.t, y=p.ewma_vol, name="EWMA Vol",
            line=dict(color="#d2a8ff", width=1.5),
            fill="tozeroy", fillcolor="rgba(210,168,255,0.07)",
            hovertemplate="%{x|%H:%M}<br>EWMA Vol: %{y:.5f}<extra></extra>",
        ), 3, 1)

    # Row 4 — RSI
    if "rsi" in p.columns:
        fig.add_trace(go.Scatter(
            x=p.t, y=p.rsi, name="RSI-14",
            line=dict(color="#79c0ff", width=1.5),
            hovertemplate="%{x|%H:%M}<br>RSI: %{y:.1f}<extra></extra>",
        ), 4, 1)
        fig.add_hline(y=70, line=dict(color="#ff7b72", width=1, dash="dash"),
                      row=4, col=1, annotation_text="Overbought (70)",
                      annotation_font=dict(color="#ff7b72", size=9))
        fig.add_hline(y=30, line=dict(color="#56d364", width=1, dash="dash"),
                      row=4, col=1, annotation_text="Oversold (30)",
                      annotation_font=dict(color="#56d364", size=9))

    # Drift verticals across all panels
    if not drift_sym.empty:
        for _, r in drift_sym.iterrows():
            ts = pd.to_datetime(r.epoch, unit="s")
            for row in (1, 2, 3, 4):
                fig.add_vline(
                    x=ts, row=row, col=1,
                    line=dict(color="#ff7b72", width=1, dash="dash"),
                    annotation_text="drift" if row == 1 else "",
                    annotation_font=dict(color="#ff7b72", size=9),
                )
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="lines", name="Drift event",
            line=dict(color="#ff7b72", dash="dash"),
        ), 1, 1)

    fig.update_layout(
        height=900, **_PT,
        xaxis4_title="Time (UTC)",
        yaxis_title="Price (USD)",
        yaxis2_title="Volume",
        yaxis3_title="EWMA σ",
        yaxis4_title="RSI",
    )
    fig.update_yaxes(tickprefix="$", row=1, col=1)
    fig.update_yaxes(range=[0, 100], row=4, col=1)
    fig.update_yaxes(showgrid=True, gridwidth=1, gridcolor="#21262d")

    st.plotly_chart(fig, use_container_width=True)

    st.markdown("""
    <div class='explain-box'>
    <b>How to read this 4-panel chart:</b><br>
    &nbsp;&nbsp;• <b>Panel 1 — Price:</b> The thin dark-blue line is the <em>complete</em> raw 1-min close price stream.
      Coloured circles + line = only the events retained by the selected algorithm.
      Grey ✕ = discarded (dropped) bars. Red ◆ = extreme price spikes (|log-return| ≥ 3σ) —
      these are the most information-dense moments. Dotted lines = short (5-bar) and long (20-bar) SMAs;
      a crossover is a classic trend-change signal. Red dashed verticals = Page-Hinkley drift events.<br>
    &nbsp;&nbsp;• <b>Panel 2 — Volume:</b> Shares traded each minute. Brighter blue = higher activity.
      Volume spikes often precede price spikes and are a key signal for the drift detector.<br>
    &nbsp;&nbsp;• <b>Panel 3 — EWMA Volatility:</b> Exponentially-weighted moving standard deviation of
      log-returns. Peaks signal high-uncertainty regimes (earnings, macro events). The adaptive
      algorithm raises its retention budget when this rises.<br>
    &nbsp;&nbsp;• <b>Panel 4 — RSI-14:</b> Relative Strength Index over 14 bars. Above 70 = overbought
      (potential reversal down); below 30 = oversold (potential reversal up). Hovering near 50 = neutral momentum.
    </div>
    """, unsafe_allow_html=True)

    # ── Distribution comparison ───────────────────────────────────────────────
    if not summ.empty:
        st.markdown("<div class='section-header'>🔍 Retained vs Discarded Distribution</div>",
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)

        with c1:
            fig_h = go.Figure()
            fig_h.add_trace(go.Histogram(
                x=p[~p.kept].close, name="Discarded",
                marker_color="#444d56", opacity=0.6, nbinsx=40,
                hovertemplate="$%{x:.1f} — %{y} bars<extra>Discarded</extra>",
            ))
            fig_h.add_trace(go.Histogram(
                x=p[p.kept].close, name=f"Retained ({method})",
                marker_color=ALGO_COLORS.get(method, "#58a6ff"),
                opacity=0.8, nbinsx=40,
                hovertemplate="$%{x:.1f} — %{y} bars<extra>Retained</extra>",
            ))
            fig_h.update_layout(
                barmode="overlay",
                title="Price distribution: retained vs discarded bars",
                xaxis_title="Close price (USD)", yaxis_title="Bar count",
                height=360, **_PT,
            )
            st.plotly_chart(fig_h, use_container_width=True)

        with c2:
            fig_v = go.Figure()
            fig_v.add_trace(go.Box(
                y=p[~p.kept].volume, name="Discarded",
                marker_color="#444d56", boxmean="sd",
                hovertemplate="Volume: %{y:,.0f}<extra>Discarded</extra>",
            ))
            fig_v.add_trace(go.Box(
                y=p[p.kept].volume, name=f"Retained ({method})",
                marker_color=ALGO_COLORS.get(method, "#58a6ff"), boxmean="sd",
                hovertemplate="Volume: %{y:,.0f}<extra>Retained</extra>",
            ))
            fig_v.update_layout(
                title="Volume distribution: retained vs discarded bars",
                yaxis_title="Volume (shares per bar)", height=360, **_PT,
            )
            st.plotly_chart(fig_v, use_container_width=True)

        st.markdown("""
        <div class='explain-box'>
        <b>Price histogram</b>: If the retained distribution (coloured) overlaps well with the discarded
        (grey), the algorithm is not over-selecting a narrow price band — it covers the full price range
        representatively. A biased summariser would leave systematic gaps in price coverage.<br>
        <b>Volume box-plot</b>: An information-aware summariser should preferentially keep
        <em>high-volume</em> bars (more market activity = more information). A higher median/IQR
        in the retained box vs the discarded box confirms this priority.
        The box shows Q1–Q3; the whiskers extend to 1.5× IQR; the diamond (◆) marks the mean.
        </div>
        """, unsafe_allow_html=True)

    # ── Log-return timeline ───────────────────────────────────────────────────
    if "log_return" in p.columns and p.log_return.notna().any():
        st.markdown("<div class='section-header'>📐 Log-Return Timeline & Rolling Volatility Bands</div>",
                    unsafe_allow_html=True)

        fig_lr = go.Figure()

        if "roll_std" in p.columns and p.roll_std.notna().any():
            for n, alpha, label in [(2, 0.07, "±2σ volatility band"),
                                     (1, 0.13, "±1σ volatility band")]:
                upper =  p.roll_std * n
                lower = -p.roll_std * n
                t_fwd = p.t.tolist()
                t_rev = p.t.tolist()[::-1]
                fig_lr.add_trace(go.Scatter(
                    x=t_fwd + t_rev,
                    y=upper.tolist() + lower.tolist()[::-1],
                    fill="toself",
                    fillcolor=f"rgba(88,166,255,{alpha})",
                    line=dict(width=0), showlegend=True, name=label,
                    hoverinfo="skip",
                ))

        pos = p.log_return >= 0
        fig_lr.add_trace(go.Bar(
            x=p.t[pos], y=p.log_return[pos], name="Positive return",
            marker_color="#3fb950", opacity=0.85,
            hovertemplate="%{x|%H:%M}<br>Log-return: %{y:.5f}<extra>+</extra>",
        ))
        fig_lr.add_trace(go.Bar(
            x=p.t[~pos], y=p.log_return[~pos], name="Negative return",
            marker_color="#f85149", opacity=0.85,
            hovertemplate="%{x|%H:%M}<br>Log-return: %{y:.5f}<extra>−</extra>",
        ))

        if not k.empty and "log_return" in k.columns:
            fig_lr.add_trace(go.Scatter(
                x=k.t, y=k.log_return, mode="markers",
                name=f"Retained ({method})",
                marker=dict(color=ALGO_COLORS.get(method, "#58a6ff"),
                            size=6, symbol="circle",
                            line=dict(width=1, color="#0d1117")),
                hovertemplate="%{x|%H:%M} · %{y:.5f}<extra>Retained</extra>",
            ))

        fig_lr.update_layout(
            height=400,
            title=f"Minute-by-minute log-returns with rolling volatility envelope  ({symbol})",
            xaxis_title="Time (UTC)", yaxis_title="Log-return",
            barmode="relative", **_PT,
        )
        st.plotly_chart(fig_lr, use_container_width=True)

        st.markdown("""
        <div class='explain-box'>
        <b>Log-return bars</b>: ln(close_t / close_{t-1}). Green = price rose; red = fell.
        Bar height reflects magnitude — taller bars are bigger moves.<br>
        <b>Blue shaded bands</b> = ±1σ and ±2σ of the 20-bar rolling standard deviation.
        Bars that exceed ±2σ are statistically rare, high-information events — these are the
        spikes the adaptive summariser prioritises. When bands widen, volatility is high
        (uncertainty regime). When they narrow, the market is calm.<br>
        <b>Coloured circles</b> = events actually kept by the selected algorithm, overlaid on
        the return bars — letting you verify whether the algorithm captured the extreme moves.
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — System & Evaluation
# ══════════════════════════════════════════════════════════════════════════════
def system_tab():
    m, ev, bench = (
        load_json("metrics.json"),
        load_json("evaluation.json"),
        load_json("benchmark.json"),
    )
    proc, summ = load_jsonl("processed.jsonl"), load_jsonl("summary.jsonl")

    raw_n = m.get("raw_events", len(proc))
    cnt   = m.get("retained") or (
        summ.groupby("method").size().to_dict() if not summ.empty else {}
    )

    # ── Pipeline overview ─────────────────────────────────────────────────────
    st.markdown("<div class='section-header'>🖥️ Pipeline Overview</div>", unsafe_allow_html=True)
    st.markdown("""
    <div class='explain-box'>
    This panel summarises the <b>entire Kafka streaming pipeline</b>: total raw tick events ingested
    across all symbols, how many the adaptive algorithm retained, the achieved compression ratio,
    and live system-level performance characteristics (memory, CPU, throughput, latency, consumer lag)
    when the Kafka services are running.
    </div>
    """, unsafe_allow_html=True)

    a0, a1, a2, a3 = st.columns(4)
    a0.metric("Total Raw Events",    f"{raw_n:,}")
    a1.metric("Retained (adaptive)", f"{cnt.get('adaptive', 0):,}")
    a2.metric("Compression Ratio",
              f"{raw_n/cnt['adaptive']:.2f}x" if cnt.get("adaptive") else "—")
    a3.metric("Budget Utilisation",
              f"{100*m['budget_utilisation']:.0f}%" if "budget_utilisation" in m else "—")

    if m:
        b0, b1, b2, b3, b4 = st.columns(5)
        b0.metric("Memory (RSS)",      f"{m['rss_mb']:.0f} MB")
        b1.metric("CPU",               f"{m['cpu_percent']:.0f}%")
        b2.metric("Throughput",        f"{m['throughput_eps']:.0f} ev/s")
        b3.metric("Latency p50/p99",   f"{m['latency_ms_p50']:.2f}/{m['latency_ms_p99']:.2f} ms")
        b4.metric("Consumer Lag",      str(m["consumer_lag"]))
    else:
        st.caption("💡 Live Kafka metrics appear when the summariser service is running.")

    # ── Retained events per algorithm ─────────────────────────────────────────
    if cnt:
        st.markdown("<div class='section-header'>📊 Retained Events per Algorithm</div>",
                    unsafe_allow_html=True)
        st.markdown("""
        <div class='explain-box'>
        Each algorithm processes the <em>same</em> raw stream but makes different retention decisions.
        <b>Uniform</b> keeps every k-th event (fixed stride). <b>Reservoir</b> samples uniformly at
        random with equal probability. <b>OHLC</b> always keeps the Open/High/Low/Close of each
        fixed time-window — maximising extrema recall at the cost of event-level precision. <b>Adaptive</b>
        scores each event by information content (volatility score, drift signal, volume z-score)
        and dynamically adjusts its per-window budget — it retains <em>fewer</em> events overall
        but concentrates them on the most informative moments.
        </div>
        """, unsafe_allow_html=True)

        cnt_df = pd.DataFrame({"Algorithm": list(cnt.keys()), "Retained": list(cnt.values())})
        fig_cnt = go.Figure(go.Bar(
            x=cnt_df["Algorithm"], y=cnt_df["Retained"],
            marker_color=[ALGO_COLORS.get(a, "#58a6ff") for a in cnt_df["Algorithm"]],
            text=cnt_df["Retained"], textposition="outside",
            hovertemplate="<b>%{x}</b><br>Retained: %{y:,}<extra></extra>",
        ))
        fig_cnt.update_layout(
            height=360, yaxis_title="Events retained",
            xaxis_title="Algorithm",
            title="Total retained events across all stocks and windows, by algorithm",
            **_PT,
        )
        st.plotly_chart(fig_cnt, use_container_width=True)

    # ── Evaluation metrics ────────────────────────────────────────────────────
    if ev:
        df = pd.DataFrame({k: v["_mean"] for k, v in ev.items()}).T
        eval_cols = [
            "mae", "rmse", "mape_pct", "extrema_recall",
            "spike_recall", "volume_anomaly_recall",
            "anom_precision", "anom_recall", "anom_f1",
            "fc_rmse_summary", "fc_dir_acc_summary",
        ]
        df = df[[c for c in eval_cols if c in df.columns]]

        st.markdown("<div class='section-header'>📖 Metric Glossary & Mean Scores</div>",
                    unsafe_allow_html=True)
        st.markdown("""
        <div class='explain-box'>
        All values are averaged across the five stock streams (AAPL, MSFT, JPM, XOM, TSLA).
        Arrows show the optimal direction (↓ lower is better, ↑ higher is better).<br><br>
        <b>Reconstruction quality (↓ better):</b><br>
        &nbsp;&nbsp;• <b>MAE</b> — Mean Absolute Error between raw price and linearly-interpolated summary price (USD).<br>
        &nbsp;&nbsp;• <b>RMSE</b> — Root Mean Square Error; penalises large deviations more than MAE.<br>
        &nbsp;&nbsp;• <b>MAPE %</b> — Mean Absolute Percentage Error; scale-free, comparable across stocks.<br><br>
        <b>Information-preservation quality (↑ better):</b><br>
        &nbsp;&nbsp;• <b>Extrema Recall</b> — Fraction of local price peaks and troughs captured in the summary.
          Critical for technical analysis (support/resistance, candlestick patterns).<br>
        &nbsp;&nbsp;• <b>Spike Recall</b> — Fraction of |log-return| ≥ 3σ bars retained.
          The primary criterion for this paper: an ideal lossless summariser scores 1.0.<br>
        &nbsp;&nbsp;• <b>Volume Anomaly Recall</b> — Fraction of abnormal-volume bars kept
          (z-score > 2 relative to rolling window).<br>
        &nbsp;&nbsp;• <b>Anomaly Precision / Recall / F1</b> — Precision-recall tradeoff for detecting
          combined price+volume anomaly events via the compressed summary stream.<br><br>
        <b>Forecasting quality:</b><br>
        &nbsp;&nbsp;• <b>Forecast RMSE</b> — 1-step ARIMA forecast RMSE when trained on summary stream.
          Closer to raw-stream RMSE = summary preserves price predictability.<br>
        &nbsp;&nbsp;• <b>Forecast Dir-Acc</b> — % of 1-step forecasts with correct ↑/↓ direction (baseline ≈ 50%).
        </div>
        """, unsafe_allow_html=True)

        # ── Radar chart ───────────────────────────────────────────────────────
        st.markdown("<div class='section-header'>🕸️ Algorithm Quality Radar</div>",
                    unsafe_allow_html=True)

        radar_metrics = [c for c in [
            "spike_recall", "volume_anomaly_recall", "extrema_recall",
            "anom_f1", "anom_precision", "anom_recall",
        ] if c in df.columns]

        fig_radar = go.Figure()
        for algo in df.index:
            vals   = [df.loc[algo, m] for m in radar_metrics]
            closed = vals + [vals[0]]
            fig_radar.add_trace(go.Scatterpolar(
                r=closed, theta=radar_metrics + [radar_metrics[0]],
                fill="toself", fillcolor=algo_fill(algo, 0.14),
                line=dict(color=ALGO_COLORS.get(algo, "#58a6ff"), width=2),
                name=algo.upper(),
                hovertemplate="<b>%{theta}</b>: %{r:.3f}<extra>" + algo.upper() + "</extra>",
            ))
        fig_radar.update_layout(
            polar=dict(
                bgcolor="#161b22",
                radialaxis=dict(visible=True, range=[0, 1],
                                gridcolor="#30363d", linecolor="#30363d",
                                tickfont=dict(color="#8b949e", size=9)),
                angularaxis=dict(gridcolor="#30363d", linecolor="#30363d",
                                 tickfont=dict(color="#c9d1d9", size=10)),
            ),
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Inter", color="#c9d1d9"),
            legend=dict(bgcolor="#161b22", bordercolor="#30363d", borderwidth=1),
            height=480,
            title="Holistic quality comparison — larger polygon = better across all axes",
            margin=dict(l=60, r=60, t=70, b=50),
        )
        st.plotly_chart(fig_radar, use_container_width=True)
        st.markdown("""
        <div class='explain-box'>
        A <b>larger polygon area</b> = better overall quality. <b>Adaptive</b> should dominate
        <em>Spike Recall</em> and <em>Volume Anomaly Recall</em> because its dynamic budget-boosting
        mechanism specifically reacts to those signals. <b>OHLC</b> dominates <em>Extrema Recall</em>
        because it always captures the bar's high and low by design.
        The trade-off: no single algorithm dominates all axes simultaneously — this is the fundamental
        information-compression dilemma this study characterises.
        </div>
        """, unsafe_allow_html=True)

        # ── Anomaly quality vs reconstruction error ───────────────────────────
        st.markdown("<div class='section-header'>📊 Anomaly Detection Quality vs Reconstruction Error</div>",
                    unsafe_allow_html=True)

        c_l, c_r = st.columns(2)

        with c_l:
            anom_cols = [c for c in ["anom_f1", "spike_recall", "volume_anomaly_recall"]
                         if c in df.columns]
            col_labels = {
                "anom_f1": "Anomaly F1",
                "spike_recall": "Spike Recall",
                "volume_anomaly_recall": "Vol-Anomaly Recall",
            }
            fig_a = go.Figure()
            for col in anom_cols:
                fig_a.add_trace(go.Bar(
                    name=col_labels.get(col, col),
                    x=df.index.str.upper(), y=df[col],
                    text=df[col].map("{:.3f}".format), textposition="outside",
                    hovertemplate="<b>%{x}</b><br>" + col_labels.get(col, col) + ": %{y:.3f}<extra></extra>",
                ))
            fig_a.update_layout(
                barmode="group",
                title="Anomaly detection quality  (↑ higher is better)",
                xaxis_title="Algorithm", yaxis_title="Score (0–1)",
                yaxis_range=[0, 1.18], height=390, **_PT,
            )
            st.plotly_chart(fig_a, use_container_width=True)
            st.markdown("""
            <div class='explain-box'>
            <b>Anomaly F1</b> = harmonic mean of anomaly precision and recall — a balanced single-number
            summary of anomaly detection capability via the compressed stream.<br>
            <b>Spike Recall</b> = fraction of extreme price moves (|r| ≥ 3σ) retained.<br>
            <b>Vol-Anomaly Recall</b> = fraction of unusual-volume bars kept.<br>
            Adaptive scores highest because its scoring function directly optimises for these signals,
            dynamically boosting the per-window budget when it detects them.
            </div>
            """, unsafe_allow_html=True)

        with c_r:
            err_cols = [c for c in ["mae", "rmse"] if c in df.columns]
            fig_e = go.Figure()
            for col in err_cols:
                fig_e.add_trace(go.Bar(
                    name=col.upper(),
                    x=df.index.str.upper(), y=df[col],
                    text=df[col].map("{:.4f}".format), textposition="outside",
                    hovertemplate="<b>%{x}</b><br>" + col.upper() + ": $%{y:.4f}<extra></extra>",
                ))
            fig_e.update_layout(
                barmode="group",
                title="Price reconstruction error  (↓ lower is better)",
                xaxis_title="Algorithm", yaxis_title="Error (USD)",
                height=390, **_PT,
            )
            st.plotly_chart(fig_e, use_container_width=True)
            st.markdown("""
            <div class='explain-box'>
            <b>MAE</b> and <b>RMSE</b> measure how well the original price series can be reconstructed
            by linear interpolation between retained summary points.<br>
            Uniform and OHLC minimise reconstruction error because they distribute retained points
            evenly across time — good for smooth reconstruction but poor for capturing rare events.<br>
            <b>Adaptive accepts slightly higher reconstruction error</b> in exchange for capturing
            rare, high-magnitude events. This is the core information-preservation trade-off.
            </div>
            """, unsafe_allow_html=True)

        # ── Full metric table ─────────────────────────────────────────────────
        st.markdown("<div class='section-header'>📋 Full Metric Table — Mean over All Stocks</div>",
                    unsafe_allow_html=True)

        disp = df.rename(columns={
            "mae": "MAE ↓", "rmse": "RMSE ↓", "mape_pct": "MAPE% ↓",
            "extrema_recall": "Extrema Rec ↑", "spike_recall": "Spike Rec ↑",
            "volume_anomaly_recall": "Vol-Anom Rec ↑",
            "anom_precision": "Anom Prec ↑", "anom_recall": "Anom Rec ↑",
            "anom_f1": "Anom F1 ↑",
            "fc_rmse_summary": "Fcst RMSE ↓", "fc_dir_acc_summary": "Fcst Dir-Acc ↑",
        })
        disp.index = disp.index.str.upper()

        good_cols = [c for c in ["Spike Rec ↑", "Vol-Anom Rec ↑", "Anom F1 ↑"] if c in disp.columns]
        bad_cols  = [c for c in ["MAE ↓", "RMSE ↓"] if c in disp.columns]

        styled = disp.style.format("{:.4f}")
        if good_cols:
            styled = styled.background_gradient(cmap="Blues", subset=good_cols)
        if bad_cols:
            styled = styled.background_gradient(cmap="RdYlGn_r", subset=bad_cols)
        st.dataframe(styled, use_container_width=True)

        # ── RMSE heatmap ──────────────────────────────────────────────────────
        st.markdown("<div class='section-header'>🗺️ Reconstruction RMSE — Per Stock × Algorithm</div>",
                    unsafe_allow_html=True)

        rmse_data = {
            algo: {sym: vals["rmse"] for sym, vals in ev[algo].items() if sym != "_mean"}
            for algo in ev
        }
        sym_df = pd.DataFrame(rmse_data).T
        sym_df.index = sym_df.index.str.upper()

        fig_hm = go.Figure(go.Heatmap(
            z=sym_df.values,
            x=sym_df.columns.tolist(),
            y=sym_df.index.tolist(),
            colorscale="Blues", reversescale=True,
            text=[[f"{v:.3f}" for v in row] for row in sym_df.values],
            texttemplate="%{text}",
            colorbar=dict(title="RMSE (USD)", tickfont=dict(color="#c9d1d9")),
            hovertemplate="<b>%{y}</b> × <b>%{x}</b><br>RMSE: $%{z:.4f}<extra></extra>",
        ))
        fig_hm.update_layout(
            height=320,
            title="Reconstruction RMSE per stock symbol and algorithm  (lighter = lower = better)",
            xaxis_title="Stock Symbol", yaxis_title="Algorithm",
            paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
            font=dict(family="Inter", color="#c9d1d9"),
            margin=dict(l=100, r=40, t=55, b=50),
        )
        st.plotly_chart(fig_hm, use_container_width=True)
        st.markdown("""
        <div class='explain-box'>
        Each cell is the RMSE when reconstructing raw price from that algorithm's summary for one stock.
        <b>TSLA and MSFT</b> have higher absolute RMSE across all algorithms because their prices are
        higher and move more in absolute terms — this is expected and not a failure of the algorithm.
        Compare <em>within each column</em> to rank algorithms for a specific stock, or
        <em>within each row</em> to see which stock is hardest to summarise losslessly.
        </div>
        """, unsafe_allow_html=True)

        # ── Spike recall per stock ─────────────────────────────────────────────
        st.markdown("<div class='section-header'>⚡ Spike Recall — Per Stock × Algorithm</div>",
                    unsafe_allow_html=True)

        spike_data = {
            algo: {sym: vals["spike_recall"] for sym, vals in ev[algo].items() if sym != "_mean"}
            for algo in ev
        }
        spk_df = pd.DataFrame(spike_data).T
        spk_df.index = spk_df.index.str.upper()

        fig_spk = go.Figure()
        for sym in spk_df.columns:
            fig_spk.add_trace(go.Bar(
                name=sym, x=spk_df.index, y=spk_df[sym],
                text=spk_df[sym].map("{:.0%}".format),
                textposition="outside",
                hovertemplate=f"<b>%{{x}}</b> — {sym}<br>Spike Recall: %{{y:.1%}}<extra></extra>",
            ))
        fig_spk.update_layout(
            barmode="group",
            title="Spike recall per stock and algorithm  (↑ higher = algorithm captured more extreme price moves)",
            xaxis_title="Algorithm", yaxis_title="Spike Recall (0–1)",
            yaxis_range=[0, 1.22], height=420, **_PT,
        )
        st.plotly_chart(fig_spk, use_container_width=True)
        st.markdown("""
        <div class='explain-box'>
        A <b>spike</b> is a 1-min bar where |log-return| ≥ 3σ of the rolling 20-bar window.
        These are statistically rare (< 1% of bars) but carry the highest information content —
        they correspond to earnings releases, macro shocks, flash crashes, or large institutional orders.<br>
        Adaptive's dynamic budget-boosting scores these events highest and always retains them when
        budget allows, typically achieving <b>100% spike recall</b> on most stocks.
        Other algorithms miss spikes simply because they sample uniformly without awareness of magnitude.
        </div>
        """, unsafe_allow_html=True)

    # ── Benchmark ─────────────────────────────────────────────────────────────
    if bench:
        st.markdown("<div class='section-header'>⚡ Streaming Benchmark Results</div>",
                    unsafe_allow_html=True)
        st.markdown("""
        <div class='explain-box'>
        The benchmark measures raw in-process throughput and per-event latency for each algorithm
        on a 2,500-event stream (5 symbols × 500 bars), <em>without</em> Kafka overhead to isolate
        pure algorithm cost. <b>Budget sweep</b>: varies the per-window retention budget (6→48 events)
        to quantify the resource–quality trade-off. <b>Scale sweep</b>: varies the number of parallel
        symbol streams (5→50) to characterise scalability and O(S) memory growth.
        </div>
        """, unsafe_allow_html=True)

        algo_df = pd.DataFrame(bench["per_algorithm"]).set_index("algorithm")
        c1, c2  = st.columns(2)

        with c1:
            fig_tp = go.Figure(go.Bar(
                x=algo_df.index.str.upper(),
                y=algo_df["throughput_eps"] / 1000,
                marker_color=[ALGO_COLORS.get(a, "#58a6ff") for a in algo_df.index],
                text=(algo_df["throughput_eps"] / 1000).map("{:.1f}K".format),
                textposition="outside",
                hovertemplate="<b>%{x}</b><br>Throughput: %{y:.1f}K ev/s<extra></extra>",
            ))
            fig_tp.update_layout(
                title="Peak throughput  (K events/sec — ↑ higher is faster)",
                xaxis_title="Algorithm", yaxis_title="Throughput (K ev/s)",
                height=380, **_PT,
            )
            st.plotly_chart(fig_tp, use_container_width=True)
            st.caption(
                "Uniform is fastest — zero scoring overhead. "
                "Adaptive is ~8× slower because it maintains a per-symbol volatility model, "
                "computes information scores, runs a priority queue, and operates a drift detector "
                "— all online, per event. This is the CPU cost of intelligence."
            )

        with c2:
            fig_lat = go.Figure()
            for pct, col in [("lat_us_p50", "#58a6ff"),
                              ("lat_us_p95", "#ffa657"),
                              ("lat_us_p99", "#ff7b72")]:
                label = pct.replace("lat_us_", "").replace("_", " ").upper()
                fig_lat.add_trace(go.Bar(
                    name=label, x=algo_df.index.str.upper(),
                    y=algo_df[pct], marker_color=col,
                    hovertemplate="<b>%{x}</b><br>" + label + ": %{y:.1f} µs<extra></extra>",
                ))
            fig_lat.update_layout(
                barmode="group",
                title="Per-event processing latency  (µs — ↓ lower is better)",
                xaxis_title="Algorithm", yaxis_title="Latency (µs)",
                height=380, **_PT,
            )
            st.plotly_chart(fig_lat, use_container_width=True)
            st.caption(
                "p50 = median latency (typical case). "
                "p95 = 95th percentile. "
                "p99 = worst-case. Adaptive's p99 spikes because budget redistribution "
                "and anomaly scoring occasionally require extra computation. "
                "For real-time trading, sub-millisecond p99 is desirable."
            )

        # Budget sweep
        st.markdown("<div class='section-header'>📐 Adaptive Budget Sweep — Retention vs Latency</div>",
                    unsafe_allow_html=True)

        bud_df = pd.DataFrame(bench["budget_sweep"])
        fig_bud = make_subplots(
            rows=1, cols=2,
            subplot_titles=(
                "Retained events vs budget  (expected linear growth)",
                "p99 latency vs budget  (cost of larger queues)",
            ),
        )
        fig_bud.add_trace(go.Scatter(
            x=bud_df["budget"], y=bud_df["retained"],
            mode="lines+markers",
            line=dict(color="#58a6ff", width=2), marker=dict(size=9),
            name="Retained events",
            hovertemplate="Budget: %{x} ev/win<br>Retained: %{y}<extra></extra>",
        ), 1, 1)
        fig_bud.add_trace(go.Scatter(
            x=bud_df["budget"], y=bud_df["lat_us_p99"],
            mode="lines+markers",
            line=dict(color="#ffa657", width=2), marker=dict(size=9),
            name="Latency p99 (µs)",
            hovertemplate="Budget: %{x} ev/win<br>p99 latency: %{y:.1f} µs<extra></extra>",
        ), 1, 2)
        fig_bud.update_layout(
            height=380, **_PT,
            xaxis_title="Budget (events/window)",
            xaxis2_title="Budget (events/window)",
            yaxis_title="Retained events",
            yaxis2_title="Latency p99 (µs)",
        )
        st.plotly_chart(fig_bud, use_container_width=True)
        st.markdown("""
        <div class='explain-box'>
        As <b>budget</b> (max events retained per time-window per symbol) increases:
        retained count grows approximately linearly — expected because more budget = more slots filled.<br>
        p99 latency also grows because priority-queue eviction and scoring are O(log B) in budget B.
        This plot quantifies the core <b>resource–quality trade-off</b>: a higher budget yields
        better information preservation but at the cost of CPU time and memory.
        </div>
        """, unsafe_allow_html=True)

        # Scale sweep
        st.markdown("<div class='section-header'>📈 Scalability: Symbol Stream Scaling</div>",
                    unsafe_allow_html=True)

        sc_df  = pd.DataFrame(bench["scale_sweep"])
        fig_sc = make_subplots(
            rows=1, cols=2,
            subplot_titles=(
                "Throughput vs number of parallel symbols  (should stay flat)",
                "Peak memory vs number of symbols  (expected linear O(S))",
            ),
        )
        fig_sc.add_trace(go.Scatter(
            x=sc_df["n_symbols"], y=sc_df["throughput_eps"] / 1000,
            mode="lines+markers",
            line=dict(color="#3fb950", width=2), marker=dict(size=9),
            name="Throughput (K ev/s)",
            hovertemplate="Symbols: %{x}<br>Throughput: %{y:.1f}K ev/s<extra></extra>",
        ), 1, 1)
        fig_sc.add_trace(go.Scatter(
            x=sc_df["n_symbols"], y=sc_df["peak_mem_mb"],
            mode="lines+markers",
            line=dict(color="#d2a8ff", width=2), marker=dict(size=9),
            name="Peak memory (MB)",
            hovertemplate="Symbols: %{x}<br>Memory: %{y:.2f} MB<extra></extra>",
        ), 1, 2)
        fig_sc.update_layout(
            height=380, **_PT,
            xaxis_title="# parallel symbol streams",
            xaxis2_title="# parallel symbol streams",
            yaxis_title="Throughput (K ev/s)",
            yaxis2_title="Peak memory (MB)",
        )
        st.plotly_chart(fig_sc, use_container_width=True)
        st.markdown("""
        <div class='explain-box'>
        <b>Throughput</b> remains approximately flat (~12K ev/s) as symbol count grows from 5 to 50,
        demonstrating <b>horizontal scalability</b> — per-symbol state is fully independent
        (no cross-symbol locking), and Kafka's topic partitioning allows adding consumer replicas
        transparently.<br>
        <b>Memory</b> grows <em>linearly</em> with symbol count — each symbol maintains its own
        window buffer, priority queue, and EWMA volatility state. This confirms O(S × W) space
        complexity where S = number of symbols and W = window size (bars retained per window).
        Linear memory growth is acceptable and predictable for capacity planning.
        </div>
        """, unsafe_allow_html=True)

    # ── Window budget allocation ───────────────────────────────────────────────
    w = load_jsonl("windows.jsonl")
    if not w.empty and "type" in w.columns:
        win = w[w.type == "window"]

        st.markdown("<div class='section-header'>🪟 Adaptive Budget Allocation per Window</div>",
                    unsafe_allow_html=True)
        st.markdown("""
        <div class='explain-box'>
        Each line tracks the <b>retention budget</b> (maximum events to keep) assigned by the adaptive
        algorithm to each symbol for each processing window (1-hour windows by default).
        When the drift detector fires or EWMA volatility exceeds a threshold, the algorithm
        <em>boosts</em> that symbol's budget — allowing more events to be retained during turbulent
        periods. During quiet, low-volatility windows, budget is reduced to enforce compression.
        </div>
        """, unsafe_allow_html=True)

        piv = win.pivot_table(index="wid", columns="symbol", values="budget", aggfunc="last")
        fig_win = go.Figure()
        for sym in piv.columns:
            fig_win.add_trace(go.Scatter(
                x=piv.index, y=piv[sym], name=sym,
                mode="lines+markers", marker=dict(size=5),
                hovertemplate=f"Window %{{x}}<br>{sym} budget: %{{y}} events<extra></extra>",
            ))
        fig_win.update_layout(
            height=380,
            title="Per-window retention budget by symbol  (spikes = adaptive boost events)",
            xaxis_title="Window ID (time-ordered, one per hour)",
            yaxis_title="Budget (max events retained)",
            **_PT,
        )
        st.plotly_chart(fig_win, use_container_width=True)

        if "utilisation" in win.columns:
            st.markdown("<div class='section-header'>📉 Budget Utilisation per Window</div>",
                        unsafe_allow_html=True)

            piv_u = win.pivot_table(index="wid", columns="symbol", values="utilisation", aggfunc="last")
            fig_u  = go.Figure()
            for sym in piv_u.columns:
                fig_u.add_trace(go.Scatter(
                    x=piv_u.index, y=piv_u[sym] * 100,
                    name=sym, mode="lines",
                    hovertemplate=f"Window %{{x}}<br>{sym} utilisation: %{{y:.0f}}%<extra></extra>",
                ))
            fig_u.add_hline(y=100, line=dict(color="#ff7b72", dash="dash", width=1),
                            annotation_text="100% budget used",
                            annotation_font=dict(color="#ff7b72", size=9))
            fig_u.update_layout(
                height=320,
                title="Budget utilisation % per window  (100% = every allocated slot was filled)",
                xaxis_title="Window ID",
                yaxis_title="Utilisation (%)",
                yaxis_range=[0, 118],
                **_PT,
            )
            st.plotly_chart(fig_u, use_container_width=True)
            st.markdown("""
            <div class='explain-box'>
            <b>Near 100%</b> = the window was information-dense; all allocated slots were filled.
            Consistently high utilisation suggests the base budget may be too small to fully capture
            the available information — consider increasing <code>BUDGET_PER_SYMBOL</code>.<br>
            <b>Near 0%</b> = the window was quiet and the algorithm stopped retaining events early
            (all remaining events scored below the eviction threshold). Consistently low utilisation
            means the budget is over-provisioned — events are cheaper than budgeted.
            </div>
            """, unsafe_allow_html=True)


# ── Main layout ───────────────────────────────────────────────────────────────
tab_stock, tab_system = st.tabs(["📈  Stock Monitor", "🖥️  System & Evaluation"])

with tab_stock:
    stock_tab()

with tab_system:
    system_tab()

# ── Auto-refresh ──────────────────────────────────────────────────────────────
if auto:
    import time
    time.sleep(every)
    st.rerun()
'''

out = pathlib.Path(__file__).parent / "app.py"
out.write_text(content, encoding="utf-8")
print(f"Written {len(content)} bytes to {out}")
