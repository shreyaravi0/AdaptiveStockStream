#!/usr/bin/env bash
# Phase 10 step 39: end-to-end run on a local Kafka (see README for the manual step-by-step).
set -e
source .venv/bin/activate 2>/dev/null || true
python scripts/create_topics.py --partitions 5
python -m common.download --period 5d --interval 1m
python -m processor.stream_processor & P1=$!
python -m summariser.summary_service & P2=$!
sleep 3
python -m producer.stock_producer --mode replay --speed 0
sleep 10
python -m analytics.ingestion_check
kill $P1 $P2 || true
python -m pytest -q tests
echo "Now run: streamlit run dashboard/app.py   (tick 'Auto-refresh' for live view)"
