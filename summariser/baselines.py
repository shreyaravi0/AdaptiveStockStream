"""Baseline summarisers (Phase 4): uniform sampling, reservoir sampling, OHLC aggregation.
All are streaming (event-at-a-time) and per-symbol; `process` returns finished records,
`flush` returns whatever is still buffered (incomplete window)."""
import math, random


class UniformSampler:
    """Keep every n-th observation."""
    def __init__(self, every_n):
        self.n, self.i = max(1, int(every_n)), 0

    def process(self, ev):
        keep = self.i % self.n == 0
        self.i += 1
        return [dict(ev, method="uniform")] if keep else []

    def flush(self):
        return []


class ReservoirSampler:
    """Algorithm R, fixed-size uniform random sample per window."""
    def __init__(self, window_seconds, capacity, seed=0):
        self.ws, self.k, self.rng = window_seconds, capacity, random.Random(seed)
        self.wid, self.res, self.seen = None, [], 0

    def process(self, ev):
        wid = ev["epoch"] // self.ws
        out = self.flush() if self.wid is not None and wid != self.wid else []
        self.wid = wid
        self.seen += 1
        if len(self.res) < self.k:
            self.res.append(ev)
        else:
            j = self.rng.randrange(self.seen)
            if j < self.k:
                self.res[j] = ev
        return out

    def flush(self):
        out = [dict(e, method="reservoir") for e in sorted(self.res, key=lambda e: e["epoch"])]
        self.res, self.seen = [], 0
        return out


class OHLCAggregator:
    """Time-bucket aggregation: one OHLCV bar per `bar_seconds`."""
    def __init__(self, bar_seconds):
        self.bs, self.bid, self.bar = max(1, int(bar_seconds)), None, None

    def process(self, ev):
        bid = ev["epoch"] // self.bs
        out = self.flush() if self.bid is not None and bid != self.bid else []
        self.bid = bid
        b = self.bar
        if b is None:
            self.bar = {"symbol": ev["symbol"], "open": ev["open"], "high": ev["high"], "low": ev["low"],
                        "close": ev["close"], "volume": ev["volume"], "epoch": ev["epoch"], "ts": ev["ts"],
                        "seq": ev["seq"], "n": 1, "method": "ohlc",
                        "_o": ev["seq"], "_h": ev["seq"], "_l": ev["seq"]}
        else:
            if ev["high"] > b["high"]:
                b["high"], b["_h"] = ev["high"], ev["seq"]
            if ev["low"] < b["low"]:
                b["low"], b["_l"] = ev["low"], ev["seq"]
            b.update(close=ev["close"], epoch=ev["epoch"], ts=ev["ts"], seq=ev["seq"], n=b["n"] + 1)
            b["volume"] += ev["volume"]
        return out

    def flush(self):
        b, self.bar = self.bar, None
        if b is None:
            return []
        b["seqs"] = sorted({b.pop("_o"), b.pop("_h"), b.pop("_l"), b["seq"]})  # observations the bar "represents"
        b["partial"] = False
        return [b]

    def flush_partial(self):
        out = self.flush()
        for b in out:
            b["partial"] = True
        return out
