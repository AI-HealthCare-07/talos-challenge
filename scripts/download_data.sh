#!/usr/bin/env bash
# CDC Diabetes Health Indicators (BRFSS 2015) 내려받기 + 해시 확인
set -euo pipefail
mkdir -p data
OUT=data/diabetes_binary_health_indicators_BRFSS2015.csv
URL="https://huggingface.co/datasets/jason1966/alexteboul_diabetes-health-indicators-dataset/resolve/main/diabetes_binary_health_indicators_BRFSS2015.csv"
curl -fsSL -o "$OUT" "$URL"
echo "19f367e3e3350768f0c144c5d73ee5b355f67a57eaaa86ca7bd8aec594d8b1d0  $OUT" | sha256sum -c -
