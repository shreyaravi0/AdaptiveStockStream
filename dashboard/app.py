"""Streamlit dashboard — Adaptive Information-Preserving Summarisation
Run:  streamlit run dashboard/app.py
Reads JSONL / JSON files written by the summariser service (or run_demo.py) in data/out/.
"""
import json, sys, pathlib, subprocess, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from common.config import OUT_DIR

st.set_page_config(page_title="Stock Stream Summariser", layout="wide",
                   initial_sidebar_state="expanded")

# ── Styling ───────────────────────────────────────────────────────────────────
st.markdown("""
<style>
html, body, [data-testid="stAppViewContainer"] { background:#0d1117; color:#e6edf3; }
[data-testid="stSidebar"] { background:#161b22; border-right:1px solid #30363d; }
[data-testid="stMetric"] { background:#161b22; border:1px solid #21262d; border-radius:12px; padding:14px 18px; }
[data-testid="stMetricLabel"] { color:#8b949e !important; }
[data-testid="stMetricValue"] { color:#e6edf3 !important; font-size:1.6rem; font-weight:700; }
.title { font-size:1.8rem; font-weight:800; color:#e6edf3; margin-bottom:2px; }
.sub   { color:#8b949e; font-size:0.95rem; margin-bottom:14px; }
.intro { background:#161b22; border:1px solid #21262d; border-radius:12px; padding:16px 20px;
         color:#c9d1d9; font-size:0.95rem; line-height:1.6; margin-bottom:18px; }
.h2    { font-size:1.2rem; font-weight:700; color:#e6edf3; margin:30px 0 4px 0; }
.guide { background:#0f1a2a; border-left:3px solid #388bfd; border-radius:8px;
         padding:10px 14px; color:#c9d1d9; font-size:0.88rem; line-height:1.55; margin:4px 0 10px 0; }
.guide b { color:#79c0ff; }
.takeaway { background:#11251a; border-left:3px solid #3fb950; border-radius:8px;
            padding:10px 14px; color:#c9d1d9; font-size:0.9rem; line-height:1.55; margin:6px 0 16px 0; }
.card  { background:#161b22; border:1px solid #21262d; border-radius:12px; padding:12px 14px; height:100%; }
.card .n { font-weight:700; font-size:1rem; margin-bottom:4px; }
.card .d { color:#8b949e; font-size:0.85rem; line-height:1.45; }
</style>
""", unsafe_allow_html=True)

PLOT = dict(
    template="plotly_dark", paper_bgcolor="#0d1117", plot_bgcolor="#0d1117",
    font=dict(color="#c9d1d9", size=13), margin=dict(l=60, r=30, t=30, b=45),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
    hovermode="x unified",
)
GRID = dict(gridcolor="#21262d", zerolinecolor="#30363d")
# Hide nights and weekends so the price line is continuous (times are New York time)
MARKET_HOURS = [dict(bounds=["sat", "mon"]), dict(bounds=[16, 9.5], pattern="hour")]

METHODS = {   # key -> (friendly name, colour, one-line explanation)
    "adaptive":  ("Adaptive (smart)", "#58a6ff",
                  "Scores every minute by how unusual it is (big price move, unusual volume, "
                  "turning point) and keeps the most important ones."),
    "uniform":   ("Every 5th minute", "#ffa657",
                  "Keeps one point at fixed intervals, no matter what the market is doing."),
    "reservoir": ("Random sample", "#d2a8ff",
                  "Keeps a random selection of points."),
    "ohlc":      ("OHLC bars", "#3fb950",
                  "Splits time into 5-minute blocks and keeps each block's open, high, low and close price."),
}
name = lambda m: METHODS.get(m, (m,))[0]
color = lambda m: METHODS.get(m, (m, "#58a6ff"))[1]


def guide(what, read):
    st.markdown(f"<div class='guide'><b>What it shows:</b> {what}<br><b>How to read it:</b> {read}</div>",
                unsafe_allow_html=True)


def takeaway(text):
    st.markdown(f"<div class='takeaway'>💡 {text}</div>", unsafe_allow_html=True)


def h2(text):
    st.markdown(f"<div class='h2'>{text}</div>", unsafe_allow_html=True)


# ── Data ──────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=5)
def load_jsonl(fname):
    f = OUT_DIR / fname
    if not f.exists():
        return pd.DataFrame()
    return pd.DataFrame([json.loads(l) for l in f.read_text().splitlines() if l.strip()])


@st.cache_data(ttl=5)
def load_json(fname):
    f = OUT_DIR / fname
    return json.loads(f.read_text()) if f.exists() else {}


def to_ny(epoch):
    return (pd.to_datetime(epoch, unit="s", utc=True)
            .dt.tz_convert("America/New_York").dt.tz_localize(None))


def refresh_data():
    """Download the latest Yahoo Finance 1-minute data and re-run the summarisation pipeline."""
    for cmd in ([sys.executable, "-m", "common.download", "--period", "5d", "--interval", "1m"],
                [sys.executable, "run_demo.py", "--real"]):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            return r.stderr[-1500:] or r.stdout[-1500:]
    st.cache_data.clear()
    return None


proc_all = load_jsonl("processed.jsonl")
if not proc_all.empty:
    proc_all["t"] = to_ny(proc_all.epoch)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### Settings")
    symbols = sorted(proc_all.symbol.unique()) if not proc_all.empty else []
    symbol = st.selectbox("Stock", symbols) if symbols else None
    method = st.selectbox("Summarisation method", list(METHODS), format_func=name,
                          help="Which method's kept points to show on the stock charts.")
    st.caption(METHODS[method][2])

    days = sorted(proc_all.t.dt.date.unique()) if not proc_all.empty else []
    day = st.selectbox("Trading day", ["All days"] + [d.strftime("%a %d %b %Y") for d in days][::-1])

    st.markdown("---")
    st.markdown("### Data")
    if not proc_all.empty:
        st.caption(f"Yahoo Finance, 1-minute prices\n\n"
                   f"**From:** {proc_all.t.min():%d %b %Y %H:%M}  \n"
                   f"**To:** {proc_all.t.max():%d %b %Y %H:%M} (New York time)")
    if st.button("🔄 Fetch latest Yahoo data", width="stretch",
                 help="Downloads the last 5 trading days and re-runs every method (~30 s)."):
        with st.spinner("Downloading prices and re-running the summarisers…"):
            err = refresh_data()
        if err:
            st.error(f"Refresh failed:\n\n{err}")
        else:
            st.success("Data updated.")
            st.rerun()
    auto = st.checkbox("Auto-refresh view (live Kafka mode)", value=False)
    every = st.slider("Refresh every (s)", 2, 30, 5) if auto else 5

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("<div class='title'>Stock Stream Summariser</div>"
            "<div class='sub'>Keeping only the stock-price moments that matter</div>",
            unsafe_allow_html=True)
st.markdown("""
<div class='intro'>
Stock prices arrive <b>every minute</b>, which is too much data to store or send on a small device.
This project keeps only about <b>1 in every 5 price points</b> and throws the rest away.
The question is <b>which points to keep</b> so that the important moments are not lost
(sudden price jumps, unusual trading activity, highs and lows).<br>
We compare a <b>smart adaptive method</b> with three simple ones. Use the tabs below:
<b>Explore a stock</b> to see what each method keeps, <b>Compare methods</b> for the scores,
and <b>Speed &amp; resources</b> for how fast it runs.
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — Explore a stock
# ══════════════════════════════════════════════════════════════════════════════
def stock_tab():
    if proc_all.empty or symbol is None:
        st.info("No data yet. Click **Fetch latest Yahoo data** in the sidebar, "
                "or run `python run_demo.py --real`.")
        return
    summ, drift = load_jsonl("summary.jsonl"), load_jsonl("drift.jsonl")

    p = proc_all[proc_all.symbol == symbol].copy()
    if day != "All days":
        p = p[p.t.dt.strftime("%a %d %b %Y") == day]
    if p.empty:
        st.info("No data for this day.")
        return

    s = summ[(summ.symbol == symbol) & (summ.method == method)] if not summ.empty else pd.DataFrame()
    kept = set(s.seq) if not s.empty else set()
    if not s.empty and "seqs" in s.columns:
        for q in s.seqs.dropna():
            kept.update(q)
    p["kept"] = p.seq.isin(kept)
    p["jump"] = (p.log_return.abs() / p.roll_std.replace(0, np.nan)) >= 3
    p["chg"] = p.log_return * 100

    n, n_kept = len(p), int(p.kept.sum())
    jumps = p[p.jump]
    caught = int(jumps.kept.sum())
    first, last = p.close.iloc[0], p.close.iloc[-1]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(f"{symbol} price (last)", f"${last:,.2f}", f"{100*(last/first-1):+.2f}% over period")
    k2.metric("Minutes of data", f"{n:,}")
    k3.metric("Points kept", f"{n_kept:,}", f"{100*n_kept/n:.0f}% of all minutes", delta_color="off")
    k4.metric("Big price jumps caught", f"{caught} of {len(jumps)}",
              f"{100*caught/len(jumps):.0f}%" if len(jumps) else None,
              delta_color="normal" if not len(jumps) or caught == len(jumps) else "inverse")

    # ── Chart 1: price ────────────────────────────────────────────────────────
    h2(f"1 · Price and the points {name(method)} kept")
    guide(f"The {symbol} share price minute by minute (grey line), and the points the "
          f"<b>{name(method)}</b> method chose to keep (coloured dots). "
          "A <b>big price jump</b> is a minute where the price moved far more than usual "
          "(3× its normal size).",
          "If the coloured line follows the grey line closely, the summary is a good copy. "
          "<span style='color:#3fb950'>Green rings</span> are big jumps that were kept; "
          "<span style='color:#ff7b72'>red crosses</span> are big jumps that were lost. "
          "Fewer red crosses = better. Drag to zoom, double-click to reset.")

    show_drift = st.checkbox("Also mark moments when the stock's behaviour changed (drift)",
                             help="Detected automatically when volatility or trading volume shifts "
                                  "to a new level. The adaptive method keeps extra points after these.")
    fig = go.Figure()
    fig.add_scatter(x=p.t, y=p.close, name="Actual price (every minute)",
                    line=dict(color="#6e7681", width=1),
                    hovertemplate="$%{y:.2f}")
    k = p[p.kept]
    fig.add_scatter(x=k.t, y=k.close, mode="lines+markers", name=f"Kept by {name(method)}",
                    line=dict(color=color(method), width=1.5),
                    marker=dict(size=5, color=color(method)), hovertemplate="$%{y:.2f}")
    hit, miss = jumps[jumps.kept], jumps[~jumps.kept]
    if not hit.empty:
        fig.add_scatter(x=hit.t, y=hit.close, mode="markers", name="Big jump — kept ✓",
                        marker=dict(size=14, symbol="circle-open", color="#3fb950", line=dict(width=2.5)),
                        customdata=hit.chg, hovertemplate="moved %{customdata:+.2f}% (kept)")
    if not miss.empty:
        fig.add_scatter(x=miss.t, y=miss.close, mode="markers", name="Big jump — lost ✗",
                        marker=dict(size=11, symbol="x", color="#ff7b72"),
                        customdata=miss.chg, hovertemplate="moved %{customdata:+.2f}% (lost)")
    if show_drift and not drift.empty:
        d = drift[(drift.symbol == symbol) & drift.epoch.between(p.epoch.min(), p.epoch.max())]
        for t in to_ny(d.epoch):
            fig.add_vline(x=t, line=dict(color="#e3b341", width=1, dash="dot"))
        fig.add_scatter(x=[None], y=[None], mode="lines", name="Behaviour change (drift)",
                        line=dict(color="#e3b341", dash="dot"))
    fig.update_layout(height=480, yaxis_title="Price (USD)", **PLOT)
    fig.update_xaxes(rangebreaks=MARKET_HOURS, **GRID)
    fig.update_yaxes(tickprefix="$", **GRID)
    st.plotly_chart(fig, width="stretch")
    if len(jumps):
        takeaway(f"In this period {symbol} had <b>{len(jumps)}</b> big price jumps. "
                 f"<b>{name(method)}</b> kept <b>{caught}</b> of them "
                 f"while storing only {100*n_kept/n:.0f}% of the data. "
                 "Try switching the method in the sidebar to see how many each one loses.")

    # ── Chart 2: volume ───────────────────────────────────────────────────────
    h2("2 · Trading activity (volume)")
    guide("How many shares were bought and sold in each minute.",
          "Tall bars = busy minutes. Bars marked in colour were kept by the selected method. "
          "Busy minutes often come with big price moves, so a good method should keep many of the tallest bars. "
          "The first and last minutes of each day are usually the busiest.")
    fig_v = go.Figure()
    fig_v.add_bar(x=p.t, y=p.volume, name="All minutes", marker_color="#30363d",
                  hovertemplate="%{y:,.0f} shares")
    fig_v.add_bar(x=k.t, y=k.volume, name=f"Kept by {name(method)}", marker_color=color(method),
                  hovertemplate="%{y:,.0f} shares (kept)")
    fig_v.update_layout(height=300, barmode="overlay", bargap=0, yaxis_title="Shares traded", **PLOT)
    fig_v.update_xaxes(rangebreaks=MARKET_HOURS, **GRID)
    fig_v.update_yaxes(**GRID)
    st.plotly_chart(fig_v, width="stretch")

    # ── Advanced ──────────────────────────────────────────────────────────────
    with st.expander("More charts for experienced users (minute-by-minute moves, volatility, RSI)"):
        st.markdown("**Minute-by-minute price change**")
        guide("The % change in price from one minute to the next. Green = up, red = down. "
              "The blue band shows the normal range of moves (±2× the recent typical size).",
              "Bars that poke outside the blue band are unusual moves. Coloured dots are the minutes the "
              "selected method kept. Ideally dots sit on the tallest bars.")
        band = p.roll_std * 2 * 100
        fig_r = go.Figure()
        fig_r.add_scatter(x=pd.concat([p.t, p.t[::-1]]), y=pd.concat([band, -band[::-1]]),
                          fill="toself", fillcolor="rgba(88,166,255,0.12)", line=dict(width=0),
                          name="Normal range", hoverinfo="skip")
        fig_r.add_bar(x=p.t, y=p.chg, name="Price change",
                      marker_color=np.where(p.chg >= 0, "#3fb950", "#f85149"),
                      hovertemplate="%{y:+.3f}%")
        fig_r.add_scatter(x=k.t, y=k.chg, mode="markers", name=f"Kept by {name(method)}",
                          marker=dict(size=5, color=color(method)), hovertemplate="%{y:+.3f}%")
        fig_r.update_layout(height=340, yaxis_title="Change (%)", **PLOT)
        fig_r.update_xaxes(rangebreaks=MARKET_HOURS, **GRID)
        fig_r.update_yaxes(ticksuffix="%", **GRID)
        st.plotly_chart(fig_r, width="stretch")

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Volatility (how jumpy the price is)**")
            guide("A smoothed measure of how big recent price moves have been.",
                  "Higher = more turbulent market. The adaptive method gives more of its storage "
                  "to stocks whose volatility is rising.")
            fig_e = go.Figure(go.Scatter(x=p.t, y=p.ewma_vol * 100, line=dict(color="#d2a8ff"),
                                         fill="tozeroy", fillcolor="rgba(210,168,255,0.08)",
                                         name="Volatility", hovertemplate="%{y:.3f}%"))
            fig_e.update_layout(height=280, yaxis_title="Typical move (%)", **PLOT)
            fig_e.update_xaxes(rangebreaks=MARKET_HOURS, **GRID)
            fig_e.update_yaxes(**GRID)
            st.plotly_chart(fig_e, width="stretch")
        with c2:
            st.markdown("**RSI (momentum)**")
            guide("A 0–100 score of whether recent moves have mostly been up or down.",
                  "Above 70 = has risen a lot quickly (\"overbought\"); below 30 = has fallen a lot "
                  "quickly (\"oversold\"); around 50 = no strong direction.")
            fig_rsi = go.Figure(go.Scatter(x=p.t, y=p.rsi, line=dict(color="#79c0ff"),
                                           name="RSI", hovertemplate="%{y:.0f}"))
            fig_rsi.add_hrect(y0=70, y1=100, fillcolor="#f85149", opacity=0.08, line_width=0)
            fig_rsi.add_hrect(y0=0, y1=30, fillcolor="#3fb950", opacity=0.08, line_width=0)
            fig_rsi.update_layout(height=280, yaxis_title="RSI", **PLOT)
            fig_rsi.update_xaxes(rangebreaks=MARKET_HOURS, **GRID)
            fig_rsi.update_yaxes(range=[0, 100], **GRID)
            st.plotly_chart(fig_rsi, width="stretch")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — Compare methods
# ══════════════════════════════════════════════════════════════════════════════
def compare_tab():
    ev = load_json("evaluation.json")
    if not ev:
        st.info("No evaluation results yet — run `python run_demo.py --real`.")
        return
    df = pd.DataFrame({m: v["_mean"] for m, v in ev.items()}).T
    order = [m for m in METHODS if m in df.index]
    df = df.loc[order]

    h2("The four methods")
    st.caption("Every method gets the same storage allowance (about 1 point in 5), so the comparison is fair.")
    for col, m in zip(st.columns(len(order)), order):
        col.markdown(f"<div class='card'><div class='n' style='color:{color(m)}'>{name(m)}</div>"
                     f"<div class='d'>{METHODS[m][2]}</div></div>", unsafe_allow_html=True)

    # ── Chart 1: important moments ───────────────────────────────────────────
    h2("1 · Did each method keep the important moments?")
    guide("For three kinds of important moments, the share that each method kept "
          "(averaged over all 5 stocks). <b>Big price jumps</b>: minutes with an unusually large price move. "
          "<b>Unusual trading</b>: minutes with far more shares traded than normal. "
          "<b>Highs &amp; lows</b>: the local peaks and dips of the price.",
          "Longer bar = more of those moments kept. 100% means nothing important was lost.")
    rows = [("spike_recall", "Big price jumps"), ("volume_anomaly_recall", "Unusual trading"),
            ("extrema_recall", "Highs & lows")]
    fig = go.Figure()
    for m in order[::-1]:
        fig.add_bar(y=[lbl for _, lbl in rows], x=[df.loc[m, c] * 100 for c, _ in rows],
                    orientation="h", name=name(m), marker_color=color(m),
                    text=[f"{df.loc[m, c]*100:.0f}%" for c, _ in rows], textposition="outside",
                    hovertemplate="%{x:.0f}%<extra>" + name(m) + "</extra>")
    fig.update_layout(height=420, barmode="group", xaxis_title="Share of moments kept (%)",
                      **{**PLOT, "hovermode": "closest",
                         "legend": dict(orientation="h", y=1.08, x=0, traceorder="reversed")})
    fig.update_xaxes(range=[0, 112], ticksuffix="%", **GRID)
    fig.update_yaxes(autorange="reversed", **GRID)
    st.plotly_chart(fig, width="stretch")

    best_jump = df.spike_recall.idxmax()
    others = df.drop(best_jump).spike_recall
    takeaway(f"<b>{name(best_jump)}</b> kept <b>{df.loc[best_jump,'spike_recall']*100:.0f}%</b> of big price "
             f"jumps, compared with {others.min()*100:.0f}–{others.max()*100:.0f}% for the other methods. "
             f"<b>{name(df.extrema_recall.idxmax())}</b> is best at highs &amp; lows, because it stores the "
             "high and low of every block by design.")

    # ── Chart 2: reconstruction error ────────────────────────────────────────
    h2("2 · How accurately can the full price line be redrawn?")
    guide("If you join the kept points with straight lines, how far is that from the real price "
          "on average? Shown in US dollars, averaged over all stocks.",
          "Shorter bar = the redrawn line is closer to the real one. "
          "Small differences (a few cents) matter little for share prices of $100+.")
    fig_e = go.Figure(go.Bar(x=[name(m) for m in order], y=df.mae,
                             marker_color=[color(m) for m in order],
                             text=[f"${v:.3f}" for v in df.mae], textposition="outside",
                             hovertemplate="$%{y:.4f}<extra></extra>"))
    fig_e.update_layout(height=340, yaxis_title="Average error (USD)",
                        **{**PLOT, "hovermode": "closest"})
    fig_e.update_yaxes(tickprefix="$", range=[0, df.mae.max() * 1.25], **GRID)
    st.plotly_chart(fig_e, width="stretch")
    takeaway("The simple methods spread their points evenly, so they redraw the smooth parts of the line "
             "slightly better. The adaptive method gives up a few cents of accuracy to "
             "keep the rare, important moments instead. That is the trade-off this project studies.")

    # ── Scorecard ────────────────────────────────────────────────────────────
    h2("3 · Scorecard")
    st.caption("Best value in each column is highlighted. ↑ = higher is better, ↓ = lower is better.")
    card = pd.DataFrame({
        "Data kept": df.retained_pct.map("{:.0f}%".format),
        "Big jumps kept ↑": df.spike_recall * 100,
        "Unusual trading kept ↑": df.volume_anomaly_recall * 100,
        "Highs & lows kept ↑": df.extrema_recall * 100,
        "Anomaly detection score ↑": df.anom_f1 * 100,
        "Avg price error ↓": df.mae,
    })
    card.index = [name(m) for m in order]
    styled = (card.style
              .format({c: "{:.0f}%" for c in card.columns if "↑" in c} | {"Avg price error ↓": "${:.3f}"})
              .highlight_max(subset=[c for c in card.columns if "↑" in c], color="#1f4d2e")
              .highlight_min(subset=["Avg price error ↓"], color="#1f4d2e"))
    st.dataframe(styled, width="stretch")
    st.caption("**Anomaly detection score** (F1, 0–100%): if you run an anomaly detector on the summary "
               "instead of the full data, how well do its alerts match the ones from the full data.")

    # ── Per stock ────────────────────────────────────────────────────────────
    with st.expander("Breakdown by stock"):
        guide("Share of big price jumps kept, for each stock and method.",
              "Read across a row to compare methods on one stock. Darker green = more jumps kept.")
        syms = [s for s in ev[order[0]] if s != "_mean"]
        z = [[ev[m][s]["spike_recall"] * 100 for s in syms] for m in order]
        fig_h = go.Figure(go.Heatmap(z=z, x=syms, y=[name(m) for m in order], colorscale="Greens",
                                     zmin=0, zmax=100, text=[[f"{v:.0f}%" for v in r] for r in z],
                                     texttemplate="%{text}", showscale=False,
                                     hovertemplate="%{y} · %{x}: %{z:.0f}%<extra></extra>"))
        fig_h.update_layout(height=280, **{**PLOT, "hovermode": "closest"})
        st.plotly_chart(fig_h, width="stretch")

        st.markdown("**All metrics (technical names)**")
        st.dataframe(df.drop(columns=[c for c in ["raw_bytes", "summary_bytes", "raw_records"]
                                      if c in df.columns]).round(4), width="stretch")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — Speed & resources
# ══════════════════════════════════════════════════════════════════════════════
def system_tab():
    bench, m = load_json("benchmark.json"), load_json("metrics.json")
    st.markdown("<div class='intro'>This tab is about <b>cost</b>: how fast each method runs and how much "
                "memory it needs. These numbers come from a benchmark run on test data, "
                "without Kafka, so they show the cost of the method itself.</div>",
                unsafe_allow_html=True)
    if not bench:
        st.info("No benchmark yet — run `python -m analytics.benchmark`.")
    else:
        a = pd.DataFrame(bench["per_algorithm"]).set_index("algorithm")
        a = a.loc[[x for x in METHODS if x in a.index]]
        c1, c2 = st.columns(2)
        with c1:
            h2("1 · Speed")
            guide("How many price updates per second each method can handle.",
                  "Taller = faster. Real data arrives at 1 update per stock per minute, "
                  "so even the slowest method is thousands of times faster than needed.")
            f = go.Figure(go.Bar(x=[name(x) for x in a.index], y=a.throughput_eps,
                                 marker_color=[color(x) for x in a.index],
                                 text=[f"{v:,.0f}" for v in a.throughput_eps], textposition="outside",
                                 hovertemplate="%{y:,.0f} updates/s<extra></extra>"))
            f.update_layout(height=340, yaxis_title="Updates per second",
                            **{**PLOT, "hovermode": "closest"})
            f.update_yaxes(range=[0, a.throughput_eps.max() * 1.2], **GRID)
            st.plotly_chart(f, width="stretch")
        with c2:
            h2("2 · Delay per update")
            guide("How long each method takes to process one price update, in microseconds "
                  "(1 µs = one millionth of a second).",
                  "<b>Typical</b> = the usual case; <b>Slowest 1%</b> = the rare slow cases. Lower is better.")
            f = go.Figure()
            for col, lbl, c in [("lat_us_p50", "Typical", "#58a6ff"), ("lat_us_p99", "Slowest 1%", "#ff7b72")]:
                f.add_bar(x=[name(x) for x in a.index], y=a[col], name=lbl, marker_color=c,
                          hovertemplate="%{y:.1f} µs<extra>" + lbl + "</extra>")
            f.update_layout(height=340, barmode="group", yaxis_title="Microseconds",
                            **{**PLOT, "hovermode": "closest"})
            f.update_yaxes(**GRID)
            st.plotly_chart(f, width="stretch")
        takeaway("The adaptive method is slower than the simple ones because it scores every update, "
                 "but it still handles thousands of updates per second, far more than a live stock feed needs.")

        sc = pd.DataFrame(bench["scale_sweep"])
        h2("3 · What happens with more stocks?")
        guide("Speed and memory use as the number of stocks tracked at once grows.",
              "A flat speed line and a gently rising memory line mean the system scales well: "
              "adding stocks does not slow it down, and memory grows only a little per stock.")
        c1, c2 = st.columns(2)
        f = go.Figure(go.Scatter(x=sc.n_symbols, y=sc.throughput_eps, mode="lines+markers",
                                 line=dict(color="#3fb950", width=2), hovertemplate="%{y:,.0f} updates/s"))
        f.update_layout(height=300, xaxis_title="Number of stocks", yaxis_title="Updates per second", **PLOT)
        f.update_yaxes(rangemode="tozero", **GRID); f.update_xaxes(**GRID)
        c1.plotly_chart(f, width="stretch")
        f = go.Figure(go.Scatter(x=sc.n_symbols, y=sc.peak_mem_mb, mode="lines+markers",
                                 line=dict(color="#d2a8ff", width=2), hovertemplate="%{y:.2f} MB"))
        f.update_layout(height=300, xaxis_title="Number of stocks", yaxis_title="Peak memory (MB)", **PLOT)
        f.update_yaxes(rangemode="tozero", **GRID); f.update_xaxes(**GRID)
        c2.plotly_chart(f, width="stretch")

    # ── Storage sharing between stocks ───────────────────────────────────────
    w = load_jsonl("windows.jsonl")
    if not w.empty and "type" in w.columns:
        win = w[w.type == "window"].copy()
        win["t"] = to_ny(win.wid * 3600)
        h2("4 · How the adaptive method shares storage between stocks")
        guide("Each hour, the adaptive method has a fixed number of points it may keep across all stocks. "
              "This shows how many it gave to each stock, hour by hour.",
              "A stock that suddenly gets more slots was having a turbulent hour (big moves or a behaviour "
              "change), so the method moved storage to it from calmer stocks.")
        piv = win.pivot_table(index="t", columns="symbol", values="budget", aggfunc="last")
        f = go.Figure()
        for sym in piv.columns:
            f.add_scatter(x=piv.index, y=piv[sym], name=sym, mode="lines+markers",
                          marker=dict(size=4), hovertemplate="%{y} slots")
        f.update_layout(height=340, yaxis_title="Points allowed this hour", **PLOT)
        f.update_xaxes(rangebreaks=MARKET_HOURS, **GRID); f.update_yaxes(**GRID)
        st.plotly_chart(f, width="stretch")

    if m:
        with st.expander("Last live Kafka run"):
            st.caption(f"Recorded {dt.datetime.fromtimestamp(m.get('updated', 0)):%d %b %Y %H:%M} "
                       "by the summariser service.")
            c = st.columns(4)
            c[0].metric("Memory used", f"{m.get('rss_mb', 0):.0f} MB")
            c[1].metric("CPU", f"{m.get('cpu_percent', 0):.0f}%")
            c[2].metric("Delay (typical / slowest 1%)",
                        f"{m.get('latency_ms_p50', 0):.2f} / {m.get('latency_ms_p99', 0):.2f} ms")
            c[3].metric("Messages waiting in Kafka", f"{m.get('consumer_lag', 0):,}")


# ── Layout ────────────────────────────────────────────────────────────────────
t1, t2, t3 = st.tabs(["📈 Explore a stock", "🏆 Compare methods", "⚙️ Speed & resources"])
with t1:
    stock_tab()
with t2:
    compare_tab()
with t3:
    system_tab()

if auto:
    import time
    time.sleep(every)
    st.rerun()
