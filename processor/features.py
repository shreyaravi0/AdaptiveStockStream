"""Incremental (O(1) per event) financial feature extraction (Phase 3)."""
import math
from collections import deque


class _Roll:
    """Rolling window with running sum / sum-of-squares."""
    def __init__(self, n):
        self.n, self.q, self.s, self.ss = n, deque(), 0.0, 0.0

    def push(self, x):
        self.q.append(x); self.s += x; self.ss += x * x
        if len(self.q) > self.n:
            y = self.q.popleft(); self.s -= y; self.ss -= y * y

    @property
    def full(self):
        return len(self.q) == self.n

    @property
    def mean(self):
        return self.s / len(self.q) if self.q else None

    @property
    def std(self):
        m = len(self.q)
        if m < 2:
            return None
        return math.sqrt(max(self.ss / m - (self.s / m) ** 2, 0.0) * m / (m - 1))


class SymbolFeatures:
    """Per-symbol feature state. Returns None for features lacking enough history."""
    def __init__(self, roll=20, short=10, long=50, rsi_n=14, lam=0.94, vol_win=20):
        self.prev = None
        self.close_roll, self.ret_roll = _Roll(roll), _Roll(roll)
        self.sma_s, self.sma_l = _Roll(short), _Roll(long)
        self.vol_roll = _Roll(vol_win)
        self.lam, self.rsi_n = lam, rsi_n
        self.ewma_var = None
        self.nchg, self.gs, self.ls, self.ag, self.al = 0, 0.0, 0.0, None, None

    def update(self, ev):
        c, v = ev["close"], ev["volume"]
        sret = lret = None
        if self.prev is not None:
            sret = c / self.prev - 1.0
            lret = math.log(c / self.prev)
            self.ret_roll.push(lret)
            r2 = lret * lret
            self.ewma_var = r2 if self.ewma_var is None else self.lam * self.ewma_var + (1 - self.lam) * r2
            self._rsi(c - self.prev)
        # volume z-score uses statistics BEFORE the current volume (so a spike is not diluted)
        vol_ma = self.vol_roll.mean if self.vol_roll.full else None
        vsd = self.vol_roll.std if self.vol_roll.full else None
        vol_z = (v - vol_ma) / vsd if vol_ma is not None and vsd else None
        self.vol_roll.push(v)
        self.close_roll.push(c); self.sma_s.push(c); self.sma_l.push(c)
        self.prev = c
        rsi = None
        if self.ag is not None:
            rsi = 50.0 if self.ag == self.al == 0 else (100.0 if self.al == 0 else 100 - 100 / (1 + self.ag / self.al))
        return {
            "simple_return": sret, "log_return": lret,
            "roll_mean": self.close_roll.mean if self.close_roll.full else None,
            "roll_std": self.ret_roll.std if self.ret_roll.full else None,
            "ewma_vol": math.sqrt(self.ewma_var) if self.ewma_var is not None else None,
            "vol_ma": vol_ma, "vol_z": vol_z, "rsi": rsi,
            "sma_short": self.sma_s.mean if self.sma_s.full else None,
            "sma_long": self.sma_l.mean if self.sma_l.full else None,
        }

    def _rsi(self, d):
        g, l = max(d, 0.0), max(-d, 0.0)
        self.nchg += 1
        if self.nchg <= self.rsi_n:
            self.gs += g; self.ls += l
            if self.nchg == self.rsi_n:
                self.ag, self.al = self.gs / self.rsi_n, self.ls / self.rsi_n
        else:
            self.ag = (self.ag * (self.rsi_n - 1) + g) / self.rsi_n
            self.al = (self.al * (self.rsi_n - 1) + l) / self.rsi_n
