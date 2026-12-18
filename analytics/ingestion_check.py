"""Ingestion validation (Phase 2 step 13 / Phase 1 step 6): counts, duplicates, ordering,
key->partition consistency, throughput, latency and consumer lag.
   python -m analytics.ingestion_check [--topic raw-ticks]"""
import json, time, argparse, uuid
import numpy as np
from confluent_kafka import Consumer, TopicPartition
from common.config import BOOTSTRAP, RAW_TOPIC, OUT_DIR


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--topic", default=RAW_TOPIC)
    ap.add_argument("--idle", type=float, default=5.0)
    a = ap.parse_args()
    c = Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": f"check-{uuid.uuid4().hex[:8]}",
                  "auto.offset.reset": "earliest", "enable.auto.commit": False})
    c.subscribe([a.topic])
    seen, part_of, last_ep, lat = {}, {}, {}, []
    dups = disorder = n = 0
    t0, idle_since = time.time(), time.time()
    sym_count = {}
    while time.time() - idle_since < a.idle:
        m = c.poll(1.0)
        if m is None or m.error():
            continue
        idle_since = time.time()
        ev = json.loads(m.value()); n += 1
        k = m.key().decode()
        sym_count[k] = sym_count.get(k, 0) + 1
        part_of.setdefault(k, set()).add(m.partition())
        if (k, ev["epoch"]) in seen:
            dups += 1
        seen[(k, ev["epoch"])] = 1
        if k in last_ep and ev["epoch"] < last_ep[k]:
            disorder += 1
        last_ep[k] = ev["epoch"]
        if "produced_at" in ev:
            lat.append((time.time() - ev["produced_at"]) * 1000)
    elapsed = max(time.time() - t0 - a.idle, 1e-9)
    lag = 0
    for p in c.assignment():
        lo, hi = c.get_watermark_offsets(p, timeout=5); lag += hi - max(c.position([p])[0].offset, lo)
    c.close()
    try:
        sent = json.load(open(OUT_DIR / "producer_stats.json"))
    except FileNotFoundError:
        sent = None
    print(f"consumed={n} per_symbol={sym_count}")
    if sent:
        print(f"produced={sent['delivered']} (failed={sent['failed']}) -> missing={sent['delivered'] - n}")
    print(f"duplicates={dups} out_of_order={disorder} throughput={n / elapsed:.0f} ev/s")
    print("key->partition (must be exactly 1 partition per key):", {k: sorted(v) for k, v in part_of.items()})
    print("keys on >1 partition:", [k for k, v in part_of.items() if len(v) > 1] or "none")
    if lat:
        print(f"latency ms p50={np.percentile(lat, 50):.0f} p95={np.percentile(lat, 95):.0f} (includes replay backlog)")
    print("consumer lag (this check group):", lag)


if __name__ == "__main__":
    main()
