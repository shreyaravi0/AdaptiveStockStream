"""Create / inspect / grow Kafka topics.
   python scripts/create_topics.py --partitions 1     # initial single partition (Phase 1)
   python scripts/create_topics.py --partitions 5     # Phase 2 step 12: increase raw-ticks partitions
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import argparse
from confluent_kafka.admin import AdminClient, NewTopic, NewPartitions
from common.config import BOOTSTRAP, RAW_TOPIC, PROCESSED_TOPIC, SUMMARY_TOPIC, DRIFT_TOPIC

ap = argparse.ArgumentParser()
ap.add_argument("--partitions", type=int, default=1)
ap.add_argument("--inspect", action="store_true")
a = ap.parse_args()
adm = AdminClient({"bootstrap.servers": BOOTSTRAP})
md = adm.list_topics(timeout=10)
topics = [RAW_TOPIC, PROCESSED_TOPIC, SUMMARY_TOPIC, DRIFT_TOPIC]

if not a.inspect:
    new = [NewTopic(t, num_partitions=a.partitions, replication_factor=1) for t in topics if t not in md.topics]
    for t, f in (adm.create_topics(new).items() if new else []):
        f.result(); print("created", t)
    for t in topics:                                             # grow partitions (Kafka can only increase)
        cur = len(md.topics[t].partitions) if t in md.topics else a.partitions
        if t in md.topics and a.partitions > cur:
            adm.create_partitions([NewPartitions(t, a.partitions)])[t].result(); print(f"{t}: {cur} -> {a.partitions} partitions")
    md = adm.list_topics(timeout=10)

for t in topics:
    if t in md.topics:
        parts = md.topics[t].partitions
        print(f"{t}: {len(parts)} partitions, replicas={[len(p.replicas) for p in parts.values()]}")
