"""Online concept-drift detection (Phase 6): ADWIN + Page-Hinkley, one bank per symbol."""
import math
from collections import deque
_ADWIN_CLASS = None
_ADWIN_TRIED = False


class PageHinkley:
    """Detects an upward shift of the mean (inputs should be roughly unit-scale)."""
    def __init__(self, delta=0.1, threshold=25.0, min_n=30):
        self.delta, self.threshold, self.min_n = delta, threshold, min_n
        self.reset()

    def reset(self):
        self.n, self.mean, self.m, self.m_min = 0, 0.0, 0.0, 0.0

    def update(self, x):
        self.n += 1
        self.mean += (x - self.mean) / self.n
        self.m += x - self.mean - self.delta
        self.m_min = min(self.m_min, self.m)
        if self.n >= self.min_n and self.m - self.m_min > self.threshold:
            self.reset()
            return True
        return False



class _SimpleADWIN:
    """Fallback if River is unavailable: adaptive window with Hoeffding-style cut test."""

    def __init__(self, delta=0.002, max_len=400, step=8):
        self.delta = delta
        self.max_len = max_len
        self.step = step
        self.w = deque()

    def update(self, x):
        self.w.append(x)

        if len(self.w) > self.max_len:
            self.w.popleft()

        n = len(self.w)

        if n < self.step * 4:
            return False

        vals = list(self.w)

        prefix = [0.0]
        for value in vals:
            prefix.append(prefix[-1] + value)

        total = prefix[-1]
        value_range = max(vals) - min(vals) + 1e-12

        for cut in range(self.step * 2, n - self.step * 2 + 1, self.step):
            mean_a = prefix[cut] / cut
            mean_b = (total - prefix[cut]) / (n - cut)

            m = 1.0 / (1.0 / cut + 1.0 / (n - cut))

            eps = math.sqrt(
                math.log(4.0 * n / self.delta) / (2 * m)
            ) * value_range

            if abs(mean_a - mean_b) > eps:
                for _ in range(cut):
                    self.w.popleft()

                return True

        return False



def make_adwin(delta=0.002):
    global _ADWIN_CLASS, _ADWIN_TRIED

    if not _ADWIN_TRIED:
        try:
            from river.drift import ADWIN
            _ADWIN_CLASS = ADWIN
        except Exception:
            _ADWIN_CLASS = None

        _ADWIN_TRIED = True

    if _ADWIN_CLASS is None:
        return _SimpleADWIN(delta)

    det = _ADWIN_CLASS(delta=delta)

    class _W:
        def update(self, x):
            det.update(x)
            return bool(det.drift_detected)

    return _W()


class DriftBank:
    """Feeds financial features into ADWIN (|return| regime) and Page-Hinkley (volume surge).
    Features are normalised by slow running references so detector parameters are scale-free."""
    def __init__(self, symbol, cooldown=30, warmup=60):
        self.sym, self.cooldown, self.warmup = symbol, cooldown, warmup
        self.adwin, self.ph = make_adwin(), PageHinkley()
        self.ref_abs, self.n, self.last_fire = None, 0, -10**9

    def update(self, p):
        self.n += 1
        events = []
        r, vma = p.get("log_return"), p.get("vol_ma")
        fired = []

        if r is not None:
            a = abs(r)

            self.ref_abs = (
                a if self.ref_abs is None
                else self.ref_abs + 0.001 * (a - self.ref_abs)
            )

            x = min(a / (self.ref_abs + 1e-12), 10.0)

            if self.adwin.update(x):
                fired.append(("adwin", "abs_return", x))

        if vma:
            xv = min(p["volume"] / vma, 10.0)

            if self.ph.update(xv):
                fired.append(("page_hinkley", "volume_ratio", xv))

        if fired and self.n > self.warmup and self.n - self.last_fire >= self.cooldown:
            self.last_fire = self.n

            for det, feat, val in fired:
                events.append({
                    "symbol": self.sym,
                    "epoch": p["epoch"],
                    "ts": p["ts"],
                    "seq": p["seq"],
                    "detector": det,
                    "feature": feat,
                    "value": round(val, 4)
                })

        return events
