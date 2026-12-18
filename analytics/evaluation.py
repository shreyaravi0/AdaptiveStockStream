"""Evaluation of compression, information preservation and downstream analytics (Phase 7)."""
import json
import numpy as np

RAW_FIELDS = ("symbol", "epoch", "open", "high", "low", "close", "volume")


def _bytes(recs):
    return sum(len(json.dumps({k: r[k] for k in RAW_FIELDS})) for r in recs)


def retained_seqs(recs):
    s = set()
    for r in recs:
        s.add(r["seq"]); s.update(r.get("seqs", ()))
    return s


def reconstruct(recs, epochs):
    """Piece-wise linear reconstruction of the close series at raw timestamps."""
    pts = {r["epoch"]: r["close"] for r in recs}
    xs = np.array(sorted(pts)); ys = np.array([pts[x] for x in xs])
    return np.interp(epochs, xs, ys)


def extrema_idx(close, k=5):
    n = len(close)
    if n < 2 * k + 1:
        return np.array([], dtype=int)
    win = np.lib.stride_tricks.sliding_window_view(close, 2 * k + 1)
    mid = close[k:n - k]
    return np.where((mid == win.max(axis=1)) | (mid == win.min(axis=1)))[0] + k


def detect_anomalies(seqs, closes, z=3.5, win=30, min_hist=10):
    """Return list of (a, b] seq-intervals whose gap-normalised return is anomalous."""
    seqs, closes = np.asarray(seqs), np.asarray(closes, float)
    if len(closes) < min_hist + 2:
        return []
    r = np.diff(np.log(closes)); norm = r / np.sqrt(np.diff(seqs))
    out = []
    for j in range(min_hist, len(norm)):
        sd = norm[max(0, j - win):j].std() + 1e-12
        if abs(norm[j]) / sd >= z:
            out.append((seqs[j], seqs[j + 1]))
    return out


def ridge_ar(r, lags=5, lam=1e-8):
    X = np.column_stack([r[i:len(r) - lags + i] for i in range(lags)]); y = r[lags:]
    return np.linalg.solve(X.T @ X + lam * np.eye(lags), X.T @ y)


def _forecast_eval(raw_close, epochs, recs, split, lags=5):
    lr = np.diff(np.log(raw_close))
    tr, te = lr[:split - 1], lr[split - 1:]
    train_recs = [r for r in recs if r["seq"] < split]
    rec_close = reconstruct(train_recs, epochs[:split]) if train_recs else raw_close[:split]
    tr_s = np.diff(np.log(rec_close))
    out = {}
    for name, series in (("raw", tr), ("summary", tr_s)):
        w = ridge_ar(series, lags)
        Xt = np.column_stack([te[i:len(te) - lags + i] for i in range(lags)]); yt = te[lags:]
        pred = Xt @ w
        out[name] = (float(np.sqrt(np.mean((pred - yt) ** 2))),
                     float(np.mean(np.sign(pred) == np.sign(yt))))
    out["naive_rmse"] = float(np.sqrt(np.mean(te[lags:] ** 2)))
    return out


def evaluate_symbol(proc, recs):
    """proc: processed events of one symbol; recs: summary records of one method for the symbol."""
    close = np.array([p["close"] for p in proc]); ep = np.array([p["epoch"] for p in proc])
    n, m = len(proc), len(recs)
    rec = reconstruct(recs, ep)
    err = rec - close
    kept = retained_seqs(recs)
    ex = [proc[i]["seq"] for i in extrema_idx(close)]
    spikes = [p["seq"] for p in proc if p["log_return"] is not None and p["roll_std"] and abs(p["log_return"]) / p["roll_std"] >= 3]
    vanom = [p["seq"] for p in proc if p["vol_z"] is not None and p["vol_z"] >= 3]
    # anomaly detection: reference = detector on raw data
    truth = {b for _, b in detect_anomalies([p["seq"] for p in proc], close)}
    flagged = detect_anomalies([r["seq"] for r in sorted(recs, key=lambda r: r["seq"])],
                               [r["close"] for r in sorted(recs, key=lambda r: r["seq"])])
    prec, rcl, f1 = match_anomalies(sorted(truth), flagged)
    split = int(n * 0.7)
    fc = _forecast_eval(close, ep, recs, split)
    frac = lambda ids: (sum(i in kept for i in ids) / len(ids)) if ids else float("nan")
    return {
        "raw_records": n, "kept_records": m, "retained_pct": 100.0 * m / n, "compression_ratio": n / max(m, 1),
        "raw_bytes": _bytes(proc), "summary_bytes": _bytes(recs),
        "mae": float(np.mean(np.abs(err))), "rmse": float(np.sqrt(np.mean(err ** 2))),
        "mape_pct": float(np.mean(np.abs(err) / close) * 100),
        "extrema_recall": frac(list(ex)), "spike_recall": frac(spikes), "volume_anomaly_recall": frac(vanom),
        "anom_precision": prec, "anom_recall": rcl, "anom_f1": f1,
        "fc_rmse_raw": fc["raw"][0], "fc_rmse_summary": fc["summary"][0], "fc_rmse_naive": fc["naive_rmse"],
        "fc_dir_acc_raw": fc["raw"][1], "fc_dir_acc_summary": fc["summary"][1],
    }

def match_anomalies(truth, flagged):
    """Match detected anomaly intervals to reference intervals one-to-one."""
    matched = set()
    tp = 0

    for a, b in flagged:
        for i, t in enumerate(truth):
            if i not in matched and a < t <= b:
                matched.add(i)
                tp += 1
                break

    fp = len(flagged) - tp
    fn = len(truth) - tp

    precision = tp / len(flagged) if flagged else 0.0
    recall = tp / len(truth) if truth else float("nan")

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall > 0
        else 0.0
    )

    return precision, recall, f1



def evaluate_all(processed_by_symbol, summaries_by_method):
    """-> {method: {symbol: metrics}, ...} plus a '_mean' symbol aggregate per method."""
    res = {}
    for method, by_sym in summaries_by_method.items():
        res[method] = {s: evaluate_symbol(processed_by_symbol[s], by_sym[s]) for s in by_sym if s in processed_by_symbol}
        keys = next(iter(res[method].values())).keys()
        res[method]["_mean"] = {k: float(np.nanmean([v[k] for v in res[method].values()])) for k in keys}
    return res
