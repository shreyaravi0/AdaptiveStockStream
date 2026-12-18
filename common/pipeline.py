"""Offline end-to-end pipeline (no Kafka): raw events -> processor -> summarisers. Phase 10 integration."""
from processor.stream_processor import EventProcessor
from summariser.summary_service import SummaryEngine, ALL_METHODS


class Pipeline:
    def __init__(self, **engine_kw):
        self.proc = EventProcessor()
        self.engine = SummaryEngine(**engine_kw)
        self.processed, self.summaries, self.drifts = [], [], []

    def feed(self, raw):
        p = self.proc.handle(raw)
        if p is None:
            return None
        recs, drifts = self.engine.handle(p)
        self.processed.append(p); self.summaries += recs; self.drifts += drifts
        return p

    def finish(self):
        self.summaries += self.engine.flush()
        return self

    def run(self, events):
        for e in events:
            self.feed(e)
        return self.finish()

    # grouped views used by evaluation / dashboard
    def processed_by_symbol(self):
        out = {}
        for p in self.processed:
            out.setdefault(p["symbol"], []).append(p)
        return out

    def summaries_by_method(self):
        out = {}
        for r in self.summaries:
            out.setdefault(r["method"], {}).setdefault(r["symbol"], []).append(r)
        return out
