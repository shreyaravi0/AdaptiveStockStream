"""Generic consumer (Phase 1 step 5): prints events from any topic.
   python -m consumer.stock_consumer --topic raw-ticks --group demo [--max 20]"""
import json, signal, argparse, logging
from confluent_kafka import Consumer, KafkaError
from common.config import BOOTSTRAP, RAW_TOPIC

log = logging.getLogger("consumer")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default=RAW_TOPIC)
    ap.add_argument("--group", default="demo-consumer")
    ap.add_argument("--offset", default="earliest", choices=["earliest", "latest"])
    ap.add_argument("--max", type=int, default=0)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": a.group,
                  "auto.offset.reset": a.offset, "enable.auto.commit": True})
    c.subscribe([a.topic])
    run, n = [True], 0
    signal.signal(signal.SIGINT, lambda *_: run.__setitem__(0, False))
    signal.signal(signal.SIGTERM, lambda *_: run.__setitem__(0, False))
    try:
        while run[0]:
            msg = c.poll(1.0)
            if msg is None:
                continue                                              # empty poll
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log.error("consumer error: %s", msg.error())
                continue
            key = msg.key().decode() if msg.key() else None
            try:
                ev = json.loads(msg.value().decode())
            except ValueError:
                log.warning("bad JSON at %s[%d]@%d", msg.topic(), msg.partition(), msg.offset()); continue
            print(f"p{msg.partition()} @{msg.offset()} key={key} "
                  f"{ev.get('ts')} close={ev.get('close')} vol={ev.get('volume')}")
            n += 1
            if a.max and n >= a.max:
                break
    finally:
        c.close(); log.info("consumed %d messages", n)


if __name__ == "__main__":
    main()
