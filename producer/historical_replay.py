"""Historical stream replay (Phase 2 step 11): replays stored data in global time order."""
import time
from common.config import SYMBOLS
from common.data import load_events
from common.synthetic import interleave


def replay(symbols=SYMBOLS, speed=60.0, fixed_interval=None, limit=None, events=None):
    """Yield events chronologically.
    speed: replay speed multiplier vs real time (60 => one market minute per second; 0 => as fast as possible)
    fixed_interval: if set, sleep this many seconds between events instead (overrides speed)."""
    by_sym = events or load_events(symbols)
    stream = interleave({s: v for s, v in by_sym.items() if s in symbols})
    prev = None
    for i, ev in enumerate(stream):
        if limit and i >= limit:
            return
        if fixed_interval:
            time.sleep(fixed_interval)
        elif speed and prev is not None:
            gap = ev["epoch"] - prev
            if 0 < gap < 3600:                 # do not sleep through overnight / weekend gaps
                time.sleep(gap / speed)
        prev = ev["epoch"]
        yield ev
