# Sanitized example launch script for Windows RTX 4090 24GB (Strata v0.2.27)
# Replace <STRATA_BIN> and <MODEL_DIR> with local paths before running.

$env:STRATA_KV_PREFETCH = "1"
$env:STRATA_PREFILL_WARM = "1"

$StrataBin = "<STRATA_BIN>\strata-server.exe"
$ModelPath = "<MODEL_DIR>\Qwen4-35B-A3B-Q4_K_M-LPF-Q6K-head.gguf"
$DraftPath = "<MODEL_DIR>\Qwen4-35B-A3B-Dflash2"

& $StrataBin `
  --host 127.0.0.1 `
  --port 8080 `
  --model $ModelPath `
  --draft $DraftPath `
  --expert-cache 8400 `
  --kv-resident 20480 `
  --max-context 524288 `
  --prefill auto:16384 `
  --conversation-cache-mib 8192 `
  --prompt-cache 4 `
  --prompt-cache-tail
