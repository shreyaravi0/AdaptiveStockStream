"""Synthetic market data with volatility regimes, volume spikes and injected jumps.
Used for offline testing when Kafka / Yahoo Finance are not available."""
from datetime import datetime, timezone
import numpy as np

BASE = {"AAPL": 190, "MSFT": 410, "JPM": 190, "XOM": 110, "TSLA": 240}


def generate(symbols=tuple(BASE), n=1950, seed=7, bar=60, start="2025-01-06T14:30:00+00:00"):
    rng = np.random.default_rng(seed)
    t0 = int(datetime.fromisoformat(start).timestamp())
    out, anomalies = {}, {}
    for k, s in enumerate(symbols):
        price = BASE.get(s, 100.0 + 10 * k)
        base_vol = 0.0003 * (1 + 0.4 * (k % 3))
        turbulent, evs, anom = False, [], set()
        for i in range(n):
            if rng.random() < (0.02 if turbulent else 0.004):
                turbulent = not turbulent
            sig = base_vol * (4.0 if turbulent else 1.0)
            r = rng.normal(0, sig)
            vmult = 1.0
            if rng.random() < 0.004:                      # injected jump + volume spike
                r += rng.choice([-1, 1]) * sig * rng.uniform(7, 10)
                vmult = rng.uniform(4, 8)
                anom.add(i)
            o = price
            c = o * np.exp(r)
            hi = max(o, c) * (1 + abs(rng.normal(0, sig / 3)))
            lo = min(o, c) * (1 - abs(rng.normal(0, sig / 3)))
            vol = int(rng.lognormal(10.5, 0.35) * vmult * (1.8 if turbulent else 1.0))
            day, minute = divmod(i, 390)                   # 390 one-minute bars / session
            epoch = t0 + day * 86400 + minute * bar
            evs.append({"symbol": s, "ts": datetime.fromtimestamp(epoch, timezone.utc).isoformat(),
                        "epoch": epoch, "open": round(o, 4), "high": round(hi, 4),
                        "low": round(lo, 4), "close": round(c, 4), "volume": vol})
            price = c
        out[s], anomalies[s] = evs, anom
    return out, anomalies


def interleave(events_by_symbol):
    """Merge per-symbol lists into one globally time-ordered stream."""
    allv = [e for v in events_by_symbol.values() for e in v]
    allv.sort(key=lambda e: (e["epoch"], e["symbol"]))
    return allv
