#!/usr/bin/env bash
# Sanitized example launch script for Apple M5 Pro 64GB (Splash 1.7.6)
# Replace MODEL_PATH and DRAFT_PATH with local paths before running.

set -euo pipefail

MODEL_PATH="/path/to/models/Qwen4-35B-A3B-Q4_K_M-LPF-Q6K-head.gguf"
DRAFT_PATH="/path/to/models/Qwen4-35B-A3B-Dflash2"

exec splash serve \
  --host 127.0.0.1 \
  --port 8080 \
  --model "${MODEL_PATH}" \
  --draft "${DRAFT_PATH}" \
  --weights auto \
  --kv-format int8 \
  --state-format bf16 \
  --activations bf16 \
  --ple-memory off \
  --expert-memory off \
  --max-context 262144 \
  --max-cache-disk 0 \
  --max-concurrent-requests 6
