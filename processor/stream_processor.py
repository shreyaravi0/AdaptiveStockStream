"""Stream processor: raw-ticks -> validate -> features -> processed-ticks (Phase 3)."""
import json, time, signal, logging, argparse
from common.config import BOOTSTRAP, RAW_TOPIC, PROCESSED_TOPIC
from processor.features import SymbolFeatures

log = logging.getLogger("processor")
REQUIRED = ("symbol", "epoch", "open", "high", "low", "close", "volume")


class EventProcessor:
    """Validation + per-symbol incremental features. Pure logic (no Kafka) so it is testable."""
    def __init__(self):
        self.state, self.last_epoch, self.seq = {}, {}, {}
        self.stats = {"ok": 0, "invalid": 0, "duplicate": 0, "out_of_order": 0}

    def validate(self, ev):
        if not all(k in ev and ev[k] is not None for k in REQUIRED):
            return "invalid"
        if min(ev["open"], ev["high"], ev["low"], ev["close"]) <= 0 or ev["high"] < ev["low"] or ev["volume"] < 0:
            return "invalid"
        last = self.last_epoch.get(ev["symbol"])
        if last is not None:
            if ev["epoch"] == last:
                return "duplicate"
            if ev["epoch"] < last:
                return "out_of_order"
        return None

    def handle(self, ev):
        """Return processed event dict or None if the event was rejected."""
        try:
            problem = self.validate(ev)
        except Exception:
            problem = "invalid"
        if problem:
            self.stats[problem] += 1
            return None
        s = ev["symbol"]
        st = self.state.setdefault(s, SymbolFeatures())
        out = dict(ev)
        out["seq"] = self.seq.get(s, 0)
        out.update(st.update(ev))
        self.seq[s] = out["seq"] + 1
        self.last_epoch[s] = ev["epoch"]
        self.stats["ok"] += 1
        return out


def main():
    from confluent_kafka import Consumer, Producer, KafkaError
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="stream-processor")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    cons = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": a.group, "auto.offset.reset": "earliest"})
    prod = Producer({"bootstrap.servers": BOOTSTRAP, "linger.ms": 20, "compression.type": "lz4"})
    cons.subscribe([RAW_TOPIC])
    proc, run, n, t0 = EventProcessor(), [True], 0, time.time()
    signal.signal(signal.SIGINT, lambda *_: run.__setitem__(0, False))
    signal.signal(signal.SIGTERM, lambda *_: run.__setitem__(0, False))
    try:
        while run[0]:
            msg = cons.poll(1.0)
            if msg is None:
                prod.poll(0); continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("consumer error: %s", msg.error())
                continue
            try:
                raw = json.loads(msg.value())
            except (ValueError, TypeError):
                proc.stats["invalid"] += 1; continue
            out = proc.handle(raw)
            if out is None:
                continue
            out["processed_at"] = time.time()
            prod.produce(PROCESSED_TOPIC, key=msg.key(), value=json.dumps(out))
            prod.poll(0); n += 1
            if n % 1000 == 0:
                log.info("processed=%d rate=%.0f/s stats=%s", n, n / (time.time() - t0), proc.stats)
    finally:
        prod.flush(10); cons.close()
        log.info("final stats %s", proc.stats)


if __name__ == "__main__":
    main()
