#!/bin/bash
# M5 Pro에서 실행. 운영 :8000 리스너는 종료하지 않고 메모리만 해제한 뒤, 같은 Splash 엔진으로 :18196에 1개 모델을 띄움.
# usage: serve.sh adapted|base   (stdin에 'done' 입력 시 종료)
set -eu
cd "$(dirname "$0")"
app=/Applications/Splash.app/Contents/Resources/splash
port=18196
case $1 in
  adapted) target="$HOME/Models/Inkling-2-Mini-pi-adapted-Q8_0"; name=local/Inkling-2-Mini-pi-adapted-Q8_0;;
  base) target="$HOME/Models/Inkling-2-Mini-Q8_0"; name=local/Inkling-2-Mini-Q8_0;;
  adaptedQ4) target="$HOME/Models/Inkling-2-Mini-pi-adapted-UD-Q4_K_M"; name=local/Inkling-2-Mini-pi-adapted-UD-Q4_K_M;;  # metazero, unsloth UD 레시피 + LoRA attention Q8_0
  baseQ4) target="$HOME/Models/Inkling-2-Mini-UD-Q4_K_M"; name=local/Inkling-2-Mini-UD-Q4_K_M;;  # 운영 중인 unsloth UD-Q4_K_M
esac
if lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null; then echo 'bench port busy'; exit 1; fi
prod=$(lsof -tiTCP:8000 -sTCP:LISTEN || true)
if [[ -n "$prod" ]]; then
  key=$(ps eww -p "$prod" | tr ' ' '\n' | sed -n 's/^SPLASH_API_KEY=//p')
  auth="Authorization: Bearer $key"
  curl -fsS -H "$auth" http://127.0.0.1:8000/status | /usr/bin/python3 -c 'import sys,json; assert json.load(sys.stdin)["active_requests"]==[], "production requests active"'
  curl -fsS -H "$auth" -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8000/v1/memory/release >/dev/null
fi
drafts=("$HOME/.cache/huggingface/hub/models--incoai--Inkling-2-Mini-DFlash2/snapshots/"*); [[ ${#drafts[@]} == 1 && -f ${drafts[0]}/model.safetensors ]]
mkdir -p "$1-runtime/prepared" "$1-runtime/runtime"
PYTHONPATH="$app" "$app/python/bin/python3" -P -c 'import sys;from pathlib import Path;from install import launcher,paths;p=Path(sys.argv[1]);paths.MODELS=p/"prepared";launcher.RUNTIME_DIR=p/"runtime";sys.exit(launcher.main(sys.argv[2:]))' "$PWD/$1-runtime" serve --model "$name" --model-dir "$target" --draft-model "${drafts[0]}" --offline --language-only --host 127.0.0.1 --port "$port" --max-context 131072 --max-cache-disk 0 --no-webui >"$1-server.log" 2>&1 & pid=$!
trap 'kill -TERM $pid 2>/dev/null; wait $pid || true' EXIT
for i in {1..300}; do kill -0 "$pid" || { tail -30 "$1-server.log"; exit 1; }; curl -fsS --max-time 2 "http://127.0.0.1:$port/ready" >/dev/null 2>&1 && break; sleep 1; done
curl -fsS "http://127.0.0.1:$port/v1/models" >"$1-models.json"
echo "BENCH_READY $name"
read -r line; [[ $line == done ]]
curl -fsS "http://127.0.0.1:$port/status" >"$1-status.json" || true
