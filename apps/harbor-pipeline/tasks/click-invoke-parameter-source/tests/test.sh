#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
python /tests/grade.py \
  --repo /app \
  --tests-dir /tests \
  --reward-file /logs/verifier/reward.txt
exit 0
