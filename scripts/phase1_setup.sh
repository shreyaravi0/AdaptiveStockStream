#!/usr/bin/env bash
# Phase 1, steps 1-2: environment + project setup on macOS (Homebrew). Safe to re-run.
set -e
command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
brew --version | head -1
java -version 2>&1 | head -1 || brew install openjdk
python3 --version
python3 -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ required"'
brew list kafka >/dev/null 2>&1 || brew install kafka
brew services list | grep -i kafka || true
brew services start kafka || true
sleep 5
(echo > /dev/tcp/localhost/9092) 2>/dev/null && echo "Kafka broker reachable on :9092" || echo "Broker NOT reachable yet - check: brew services list"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python -c "import confluent_kafka; print('confluent-kafka', confluent_kafka.version())"
python scripts/create_topics.py --partitions 1
