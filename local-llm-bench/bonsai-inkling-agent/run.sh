#!/bin/bash
# Run on the M5 Pro from a fresh results directory. Production listener is never stopped.
set -eu
cd "$(dirname "$0")"
root=$PWD
app=/Applications/Splash.app/Contents/Resources/splash
port=18196
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null; then echo 'bench port busy'; exit 1; fi
prod=$(lsof -tiTCP:8000 -sTCP:LISTEN || true)
if [[ -n "$prod" ]]; then
  key=$(ps eww -p "$prod" | tr ' ' '\n' | sed -n 's/^SPLASH_API_KEY=//p')
  auth="Authorization: Bearer $key"
  curl -fsS -H "$auth" http://127.0.0.1:8000/status | /usr/bin/python3 -c 'import sys,json; assert json.load(sys.stdin)["active_requests"]==[], "production requests active"'
  curl -fsS -H "$auth" -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8000/v1/memory/release | /usr/bin/python3 -c 'import sys,json; assert json.load(sys.stdin)["released"]'
fi
for id in bonsai inkling; do
  [[ -z "${ONLY_MODEL:-}" || "$ONLY_MODEL" == "$id" ]] || continue
  case $id in
    bonsai) target="$HOME/Models/Ternary-Bonsai-2.5-27B/gguf"; draft=Qwen3.8-27B; name=prism-ml/Ternary-Bonsai-2.5-27B-GGUF:PQ2_0;;
    inkling) target="$HOME/Models/Inkling-2-Mini-UD-Q4_K_M"; draft=Inkling-2-Mini; name=local/Inkling-2-Mini-UD-Q4_K_M;;
  esac
  drafts=("$HOME/.cache/huggingface/hub/models--incoai--$draft-DFlash2/snapshots/"*); [[ ${#drafts[@]} == 1 && -f ${drafts[0]}/model.safetensors ]]
  mkdir -p "$id" "$id-runtime/prepared" "$id-runtime/runtime"
  PYTHONPATH="$app" "$app/python/bin/python3" -P -c 'import sys;from pathlib import Path;from install import launcher,paths;p=Path(sys.argv[1]);paths.MODELS=p/"prepared";launcher.RUNTIME_DIR=p/"runtime";sys.exit(launcher.main(sys.argv[2:]))' "$root/$id-runtime" serve --model "$name" --model-dir "$target" --draft-model "${drafts[0]}" --offline --language-only --host 127.0.0.1 --port "$port" --max-context "${BENCH_MAX_CONTEXT:-262144}" --max-cache-disk 0 --no-webui >"$id-server.log" 2>&1 & pid=$!
  stop() { kill -TERM "$pid" 2>/dev/null || true; wait "$pid" || true; }; trap stop EXIT
  for i in {1..180}; do kill -0 "$pid" || { tail -30 "$id-server.log"; exit 1; }; curl -fsS --max-time 2 "http://127.0.0.1:$port/ready" >/dev/null 2>&1 && break; sleep 1; done
  curl -fsS "http://127.0.0.1:$port/v1/models" >"$id/models.json"
  for suite in "${@:-astra.py}"; do /usr/bin/python3 "$suite" "$id"; done
  curl -fsS "http://127.0.0.1:$port/status" >"$id/status.json"; stop; trap - EXIT
done
