import math, random
import numpy as np
import pytest
from common import synthetic
from common.pipeline import Pipeline
from processor.stream_processor import EventProcessor
from processor.features import SymbolFeatures
from summariser.baselines import UniformSampler, ReservoirSampler, OHLCAggregator
from summariser.adaptive import BudgetAllocator
from summariser.drift import PageHinkley, DriftBank
from analytics.evaluation import match_anomalies


def ev(sym="AAPL", epoch=0, c=100.0, v=1000, **kw):
    d = dict(symbol=sym, ts="t", epoch=epoch, open=c, high=c * 1.001, low=c * 0.999, close=c, volume=v)
    d.update(kw); return d


# ---------------- processor / features ----------------
def test_validation_rejects_bad_events():
    p = EventProcessor()
    assert p.handle(ev(epoch=1)) is not None
    assert p.handle(ev(epoch=1)) is None            # duplicate
    assert p.handle(ev(epoch=0)) is None            # out of order
    assert p.handle(ev(epoch=2, c=-1)) is None      # invalid price
    assert p.handle({"symbol": "X"}) is None        # missing fields
    assert p.stats == {"ok": 1, "invalid": 2, "duplicate": 1, "out_of_order": 1}


def test_features_warmup_and_values():
    f = SymbolFeatures()
    first = f.update(ev(c=100))
    assert first["log_return"] is None and first["sma_long"] is None and first["rsi"] is None
    second = f.update(ev(c=101))
    assert second["simple_return"] == pytest.approx(0.01)
    assert second["log_return"] == pytest.approx(math.log(1.01))
    for i in range(60):
        out = f.update(ev(c=100 + i))
    assert out["sma_long"] is not None and out["rsi"] > 90  # (almost) only gains
    closes = [100 + i for i in range(10, 60)]
    assert out["sma_long"] == pytest.approx(np.mean(closes))


def test_volume_zscore_flags_spike():
    f = SymbolFeatures()
    rng = random.Random(1)
    for i in range(30):
        f.update(ev(c=100, v=1000 + rng.randint(-20, 20)))
    assert f.update(ev(c=100, v=5000))["vol_z"] > 10


# ---------------- baselines ----------------
def test_uniform_every_nth():
    u = UniformSampler(5)
    kept = sum(len(u.process(ev(epoch=i))) for i in range(100))
    assert kept == 20


def test_reservoir_fixed_size_and_resets_per_window():
    r = ReservoirSampler(window_seconds=100, capacity=10, seed=1)
    out = []
    for i in range(300):
        e = dict(ev(epoch=i), seq=i); out += r.process(e)
    out += r.flush()
    assert len(out) == 30 and all(len(x) for x in [out])
    assert len({o["epoch"] // 100 for o in out}) == 3


def test_ohlc_bar_values():
    o = OHLCAggregator(10)
    out = []
    for i in range(20):
        out += o.process(dict(ev(epoch=i, c=100 + i), seq=i, high=100 + i + 0.5, low=100 + i - 0.5))
    out += o.flush()
    b = out[0]
    assert (b["open"], b["close"], b["high"], b["low"], b["n"]) == (100, 109, 109.5, 99.5, 10)
    assert b["volume"] == 10000 and len(out) == 2


# ---------------- adaptive ----------------
def test_allocator_respects_global_budget_and_caps():
    a = BudgetAllocator(["A", "B", "C", "D", "E"], 60)
    a.weights.update(A=10.0, B=1.0, C=0.2, D=0.2, E=0.2)
    alloc = a.begin_window(0)["alloc"]
    assert sum(alloc.values()) <= a.base_total
    assert alloc["A"] > alloc["B"] > alloc["C"]
    assert max(alloc.values()) <= int(2.0 * a.base_total / 5)
    assert min(alloc.values()) >= 5
    g1 = a.request_extra(0, "A", 100); g2 = a.request_extra(0, "B", 100); g3 = a.request_extra(0, "C", 100)
    assert g1 + g2 + g3 <= a.reserve_total and g1 <= a.reserve_total // 2
    assert a.committed(0) <= a.total


def test_adaptive_budget_boundaries_and_order():
    base, _ = synthetic.generate(n=800)
    pipe = Pipeline(symbols=list(base), window_seconds=3600, budget=12).run(synthetic.interleave(base))
    ad = pipe.summaries_by_method()["adaptive"]
    for sym, recs in ad.items():
        epochs = [r["epoch"] for r in recs]
        assert epochs == sorted(epochs)                          # chronological output
        by_win = {}
        for r in recs:
            by_win.setdefault(r["wid"], []).append(r)
        for wid, rs in by_win.items():
            logged = [l for l in pipe.engine.adaptive.log if l["type"] == "window" and l["symbol"] == sym and l["wid"] == wid][0]
            assert len(rs) <= logged["budget"]                    # per-window budget (incl. drift extra) never exceeded
            reasons = {r["reason"] for r in rs}
            assert {"window_open", "window_close"} <= reasons     # boundaries preserved
    # global budget enforced per window
    wins = [l for l in pipe.engine.adaptive.log if l["type"] == "window"]
    per_wid = {}
    for l in wins:
        per_wid[l["wid"]] = per_wid.get(l["wid"], 0) + l["retained"]
    assert all(v <= 60 for v in per_wid.values())


def test_adaptive_keeps_injected_spike():
    base, anom = synthetic.generate(symbols=("AAPL",), n=1000, seed=3)
    pipe = Pipeline(symbols=["AAPL"], window_seconds=3600, budget=12).run(base["AAPL"])
    kept = {r["seq"] for r in pipe.summaries_by_method()["adaptive"]["AAPL"]}
    assert len(anom["AAPL"] & kept) / len(anom["AAPL"]) > 0.7
    uni = {r["seq"] for r in pipe.summaries_by_method()["uniform"]["AAPL"]}
    assert len(anom["AAPL"] & kept) > len(anom["AAPL"] & uni)


# ---------------- drift ----------------
def test_page_hinkley_detects_mean_shift():
    rng = np.random.default_rng(0)
    ph = PageHinkley()
    xs = list(rng.normal(1, .5, 300)) + list(rng.normal(3, .5, 100))
    hits = [i for i, x in enumerate(xs) if ph.update(x)]
    assert hits and hits[0] >= 300 and hits[0] < 340
    ph2 = PageHinkley()
    assert not any(ph2.update(x) for x in rng.normal(1, .5, 1000))


def test_driftbank_fires_on_volatility_regime_change():
    rng = np.random.default_rng(1)
    bank, price, fired = DriftBank("X"), 100.0, []
    f = SymbolFeatures()
    for i in range(1200):
        sig = 0.0003 if i < 700 else 0.0015
        price *= math.exp(rng.normal(0, sig))
        p = dict(ev(epoch=i, c=price, v=1000), seq=i, ts="t")
        p.update(f.update(p))
        fired += [(i, d["detector"]) for d in bank.update(p)]
    assert any(700 <= i < 800 for i, _ in fired)
    assert not any(i < 400 for i, _ in fired)


def test_drift_triggers_budget_boost():
    base, _ = synthetic.generate(symbols=("AAPL",), n=1500, seed=11)
    pipe = Pipeline(symbols=["AAPL"], window_seconds=3600, budget=12).run(base["AAPL"])
    resp = [l for l in pipe.engine.adaptive.log if l["type"] == "drift_response"]
    assert len(pipe.drifts) > 0 and len(resp) > 0


def test_pipeline_end_to_end_all_methods():
    base, _ = synthetic.generate(n=500)
    pipe = Pipeline(symbols=list(base)).run(synthetic.interleave(base))
    assert set(pipe.summaries_by_method()) == {"uniform", "reservoir", "ohlc", "adaptive"}
    assert len(pipe.processed) == 2500


# ---------------- evaluation ----------------

def test_anomaly_matching_one_to_one():
    truth = [10, 20]
    flagged = [(5, 12), (15, 22)]

    precision, recall, f1 = match_anomalies(truth, flagged)

    assert precision == pytest.approx(1.0)
    assert recall == pytest.approx(1.0)
    assert f1 == pytest.approx(1.0)


def test_anomaly_matching_duplicate_detections():
    truth = [10]
    flagged = [(5, 12), (8, 15)]

    precision, recall, f1 = match_anomalies(truth, flagged)

    assert precision == pytest.approx(0.5)
    assert recall == pytest.approx(1.0)
    assert f1 == pytest.approx(2 / 3)


def test_anomaly_matching_false_positives():
    truth = [10]
    flagged = [(20, 25)]

    precision, recall, f1 = match_anomalies(truth, flagged)

    assert precision == 0.0
    assert recall == 0.0
    assert f1 == 0.0


def test_anomaly_matching_false_negatives():
    truth = [10, 20]
    flagged = [(5, 12)]

    precision, recall, f1 = match_anomalies(truth, flagged)

    assert precision == pytest.approx(1.0)
    assert recall == pytest.approx(0.5)
    assert f1 == pytest.approx(2 / 3)


def test_anomaly_matching_empty_inputs():
    precision, recall, f1 = match_anomalies([], [])

    assert precision == 0.0
    assert math.isnan(recall)
    assert f1 == 0.0
