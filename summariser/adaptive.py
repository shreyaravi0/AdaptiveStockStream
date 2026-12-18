"""Adaptive, information-preserving summarisation under a fixed memory budget (Phase 5 + 6).

Design
------
* Time-aligned windows (window_seconds). Per symbol & window we may retain at most B events.
* Importance score = w_r*|return|/prior-sigma + w_v*relative volatility + w_a*volume anomaly
  + w_c*local curvature (how far a point sticks out from its neighbours -> local extrema)
  (+ a transition bonus right after a detected drift).
* Window boundary events (open, close) and the window's max / min close are *pinned*
  (they are always kept); remaining slots are filled with the highest-scoring events
  using a bounded min-heap (replacement policy: lowest score is evicted).
* BudgetAllocator splits a global budget across symbols every window by relative volatility
  (water-filling with per-symbol floor and cap). 15 % of the global budget is a reserve
  that can be granted to symbols mid-window when drift is detected.
* After drift: temporary budget boost, decaying linearly over `recovery_windows` windows.
"""
import heapq


class BudgetAllocator:
    def __init__(self, symbols, total_budget, reserve_frac=0.15, min_budget=4, floor_frac=0.5, max_mult=2.0):
        self.symbols = list(symbols)
        self.total = int(total_budget)
        self.reserve_total = int(self.total * reserve_frac)
        self.base_total = self.total - self.reserve_total
        self.min_budget, self.floor_frac, self.max_mult = min_budget, floor_frac, max_mult
        self.weights = {s: 1.0 for s in self.symbols}
        self.wins = {}      # wid -> {"alloc": {sym:int}, "reserve": int, "extra": {sym:int}}

    def _compute(self):
        n = len(self.symbols)
        eq = self.base_total / n
        lo = min(max(self.min_budget, int(self.floor_frac * eq)), self.base_total // n)
        hi = max(lo, int(self.max_mult * eq))
        w = [max(self.weights[s], 1e-6) for s in self.symbols]
        alloc, rem, active = [float(lo)] * n, float(self.base_total - lo * n), set(range(n))
        while active and rem > 1e-9:                         # water-filling with cap `hi`
            wsum = sum(w[i] for i in active)
            over = [i for i in active if alloc[i] + rem * w[i] / wsum > hi]
            if not over:
                for i in active:
                    alloc[i] += rem * w[i] / wsum
                break
            for i in over:
                rem -= hi - alloc[i]; alloc[i] = float(hi); active.discard(i)
        ints = [int(a) for a in alloc]
        left = self.base_total - sum(ints)
        for i in sorted(range(n), key=lambda i: alloc[i] - ints[i], reverse=True):
            if left <= 0:
                break
            if ints[i] < hi:
                ints[i] += 1; left -= 1
        return dict(zip(self.symbols, ints))

    def begin_window(self, wid):
        if wid not in self.wins:
            self.wins[wid] = {"alloc": self._compute(), "reserve": self.reserve_total, "extra": {}}
            for old in sorted(self.wins)[:-4]:
                del self.wins[old]
        return self.wins[wid]

    def budget(self, wid, sym):
        w = self.begin_window(wid)
        if sym not in w["alloc"]:                              # unseen symbol: small grant from reserve
            self.symbols.append(sym); self.weights[sym] = 1.0
            g = min(self.min_budget, w["reserve"]); w["reserve"] -= g; w["alloc"][sym] = g
        return w["alloc"][sym]

    def request_extra(self, wid, sym, n):
        w = self.begin_window(wid)
        used = w["extra"].get(sym, 0)
        g = max(0, min(n, w["reserve"], self.reserve_total // 2 - used))   # no symbol takes > half the reserve
        w["reserve"] -= g; w["extra"][sym] = used + g
        return g

    def committed(self, wid):
        w = self.wins.get(wid)
        return 0 if not w else sum(w["alloc"].values()) + sum(w["extra"].values())


class _Window:
    def __init__(self, wid, cap):
        self.wid, self.cap, self.heap, self.n, self.extra = wid, cap, [], 0, 0
        self.first = self.last = self.mx = self.mn = None

    def add(self, ev, score, bonus_prev=0.0):
        self.n += 1
        it = (score, ev["seq"], ev)
        replaced = {}
        if self.first is None:
            self.first = it
        if self.last is not None:        # previous event now has a known neighbour on both sides
            old = self.last
            replaced[old[1]] = (old[0] + bonus_prev, old[1], old[2])
        self.last = it
        c = ev["close"]
        if self.mx is None or c >= self.mx[2]["close"]:
            if self.mx is not None: replaced.setdefault(self.mx[1], self.mx)
            self.mx = it
        if self.mn is None or c <= self.mn[2]["close"]:
            if self.mn is not None: replaced.setdefault(self.mn[1], self.mn)
            self.mn = it
        pinned = {x[1] for x in (self.first, self.last, self.mx, self.mn)}
        for old in replaced.values():          # demoted pins compete for a regular slot
            if old[1] in pinned:
                continue
            if len(self.heap) < self.cap:
                heapq.heappush(self.heap, old)
            elif old[0] > self.heap[0][0]:
                heapq.heapreplace(self.heap, old)

    def result(self):
        pins, seen = [], set()
        for role, it in (("window_open", self.first), ("window_close", self.last),
                         ("window_max", self.mx), ("window_min", self.mn)):
            if it is not None and it[1] not in seen:
                seen.add(it[1]); pins.append((role, it))
        pins = pins[: self.cap]
        rest = sorted(self.heap, key=lambda x: -x[0])[: max(self.cap - len(pins), 0)]
        out = pins + [("importance", it) for it in rest]
        out.sort(key=lambda p: p[1][2]["epoch"])
        return out


class AdaptiveSummariser:
    def __init__(self, symbol, alloc, window_seconds, w_ret=0.35, w_vol=0.10, w_anom=0.25, w_curv=0.30,
                 recovery_windows=3, drift_boost=1.5, transition_events=10, transition_bonus=0.3, log=None):
        self.sym, self.alloc, self.ws = symbol, alloc, window_seconds
        self.w_ret, self.w_vol, self.w_anom, self.w_curv = w_ret, w_vol, w_anom, w_curv
        self.c1 = self.c2 = None   # last two closes (for local-extremum curvature)
        self.recovery_windows, self.drift_boost = recovery_windows, drift_boost
        self.transition_events, self.transition_bonus = transition_events, transition_bonus
        self.win, self.log = None, log if log is not None else []
        self.prev_sigma, self.ref_sigma, self.vol_ratio, self.n = None, None, 1.0, 0
        self.recovery_left = self.transition_left = 0
        self.last_wid = None

    # ---- scoring ---------------------------------------------------------------------
    def _score(self, ev):
        r, sg, vz = ev.get("log_return"), ev.get("ewma_vol"), ev.get("vol_z")
        self.n += 1
        ret_t = 0.0
        if r is not None and self.prev_sigma:
            ret_t = min(abs(r) / (self.prev_sigma + 1e-12), 5.0) / 5.0
        if sg is not None:
            self.ref_sigma = sg if self.ref_sigma is None else self.ref_sigma + 0.005 * (sg - self.ref_sigma)
            if self.n > 50 and self.ref_sigma > 0:
                self.vol_ratio = min(max(sg / self.ref_sigma, 0.25), 4.0)
            self.prev_sigma = sg
        s = (self.w_ret * ret_t + self.w_vol * min(self.vol_ratio, 3.0) / 3.0
             + self.w_anom * min(max(vz or 0.0, 0.0), 5.0) / 5.0)
        if self.transition_left > 0:
            s += self.transition_bonus; self.transition_left -= 1
        return s

    def weight(self):
        boost = (self.drift_boost - 1.0) * self.recovery_left / max(self.recovery_windows, 1)
        return self.vol_ratio * (1.0 + boost)

    # ---- streaming API ---------------------------------------------------------------
    def process(self, ev):
        wid = ev["epoch"] // self.ws
        out = []
        if self.win is not None and wid != self.win.wid:
            out = self._close()
        self.alloc.weights[self.sym] = self.weight()
        if self.win is None:
            self.win = _Window(wid, self.alloc.budget(wid, self.sym))
        bonus = 0.0
        if self.c1 is not None and self.c2 is not None and ev.get("ewma_vol"):
            # how far the previous point sticks out from the line between its neighbours (in sigma units)
            dev = abs(self.c1 - (self.c2 + ev["close"]) / 2) / (self.c1 * ev["ewma_vol"] + 1e-12)
            bonus = self.w_curv * min(dev, 5.0) / 5.0
        self.c2, self.c1 = self.c1, ev["close"]
        self.win.add(ev, self._score(ev), bonus)
        return out

    def on_drift(self, ev):
        """Temporarily raise retention: draw extra slots from the reserve pool and boost next windows."""
        self.recovery_left, self.transition_left = self.recovery_windows, self.transition_events
        if self.win is not None:
            want = max(1, round(self.win.cap * (self.drift_boost - 1.0)))
            g = self.alloc.request_extra(self.win.wid, self.sym, want)
            self.win.cap += g; self.win.extra += g
        self.log.append({"type": "drift_response", "symbol": self.sym, "epoch": ev["epoch"],
                         "extra_slots": self.win.extra if self.win else 0})

    def flush(self):
        return self._close() if self.win is not None else []

    def _close(self):
        w, self.win = self.win, None
        res = w.result()
        if self.recovery_left > 0:
            self.recovery_left -= 1
        self.log.append({"type": "window", "symbol": self.sym, "wid": w.wid, "raw_count": w.n,
                         "budget": w.cap, "extra": w.extra, "retained": len(res),
                         "utilisation": round(len(res) / max(w.cap, 1), 3), "boosted": self.recovery_left > 0})
        recs = []
        for reason, (score, _, ev) in res:
            recs.append(dict(ev, method="adaptive", wid=w.wid, score=round(score, 4), reason=reason))
        return recs


class AdaptiveManager:
    """One summariser per symbol sharing a global budget allocator."""
    def __init__(self, symbols, window_seconds, budget_per_symbol, **kw):
        self.alloc = BudgetAllocator(symbols, budget_per_symbol * len(symbols))
        self.log, self.kw, self.ws, self.s = [], kw, window_seconds, {}

    def _get(self, sym):
        if sym not in self.s:
            self.s[sym] = AdaptiveSummariser(sym, self.alloc, self.ws, log=self.log, **self.kw)
        return self.s[sym]

    def process(self, ev):
        return self._get(ev["symbol"]).process(ev)

    def on_drift(self, ev):
        self._get(ev["symbol"]).on_drift(ev)

    def flush(self):
        out = []
        for s in self.s.values():
            out += s.flush()
        return out
