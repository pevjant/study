# Android·다언어 개발 전문가 배치 (2026-11-04)

RTX 4090 24GB Windows 머신(Strata 엔진 0.1.56, NVFP4 `qwen3.8-flash-next-nvfp4-gptq`, context 262144, resident 41GiB)에서 했다. 바로 전 실험(`../coding-experts-20261104/`)의 코딩 배치가 효과가 있어서 이번에는 Android OS 구조, Kotlin, Java를 앞에 두고 Rust 등 다른 언어도 섞어 전문가 상주 순서를 다시 학습했다. 언어를 바꾸면 불리는 전문가가 얼마나 달라지는지도 같이 봤다. 모델 가중치는 그대로이고 바뀐 것은 `--expert-profile` 파일뿐이다.

실험은 2026-11-04 06:27:19 KST에 끝났고 바로 원래 운영으로 복원됐다(`completed.json`, `restore-smoke.json`).

## 어떻게 했나

`android_experiment.py --run`으로 돌렸다.

1. `development-routing`: `--dump-routing`을 켠 상태에서 개발 작업 32개를 학습 요청으로 보냈다. 구성은 Android OS 10, Kotlin 6, Java 6, Rust 4, 그 밖에 C++·Go·SQL·Swift·TypeScript·Python 각 1개다(`profile.json`, `corpus.json`).
2. 같은 trace에 언어 probe 24개를 이어 보냈다. LRU와 프레임 파서 두 작업을 Kotlin·Java·Rust·Python·TypeScript·C++로 각각 2번씩 요청했고 순서는 고정 난수로 섞었다. probe는 프로파일 학습에서 뺐다.
3. `make_profile.py`의 `rank_profile(..., reorder=True)`로 학습 요청의 호출 빈도만 반영해 새 프로파일을 만들었다. 24,576개 (layer, expert) 쌍은 하나도 빠지지 않았다.
4. 추적을 끄고 `stock-before` → `mixed-coding`(전 실험의 코딩 프로파일) → `android-development` → `stock-after` 순서로 속도와 정답을 쟀다.

arm마다 워밍업 1회, 개발 프롬프트 6종×2회(384토큰) 속도 측정, 정답 검사 14개(기존 8개 + Android/언어 6개)로 총 27요청이다. TypeScript 학습 요청 하나는 197토큰에서 정상 종료했고 나머지 학습 31개와 probe 24개는 모두 384토큰이었다.

## 결과

| arm | 평균 e2e tok/s | 평균 decode tok/s | 평균 prompt ms | 정답 | 최소 RAM 여유 GiB | 평균 디스크 읽기 MB/s |
|---|---|---|---|---|---|---|
| stock-before | 40.013 | 44.27 | 914.5 | 14/14 | 5.30 | 1027.1 |
| mixed-coding | 60.838 | 67.26 | 593.5 | 14/14 | 5.38 | 267.1 |
| android-development | 63.247 | 69.60 | 539.6 | 14/14 | 5.55 | 184.3 |
| stock-after | 40.389 | 44.81 | 921.6 | 14/14 | 5.56 | 981.6 |

새 개발 배치는 기본 프로파일 전후 합산보다 57.327%, 코딩 배치보다 3.959% 빨랐다. 코딩 배치에서 이미 대부분 얻었고 Android 쪽으로 더 맞춘 몫은 몇 퍼센트 수준이었다. 새 배치의 평균 CPU는 51.07%, GPU 전력은 170.51W였다.

언어 분석 결과는 `language-analysis.json`에 있다. 호출 빈도 cosine은 같은 작업·같은 언어 반복이 평균 0.9907, 같은 작업에서 언어만 바꾸면 0.9003이었다. 상위 2000개 전문가 쌍 겹침은 각각 91.09%와 76.15%다. 같은 언어에서 작업만 바꾸면 cosine이 0.7004까지 내려갔다. 표본이 작긴 하지만 언어보다 작업 종류가 전문가 호출을 더 크게 바꿨다. Kotlin과 Java는 0.9682로 많이 겹쳤다. trace에는 프롬프트 처리와 speculative 검증 경로가 섞여 있어서 최종 출력 토큰만의 분포는 아니다.

## 운영 반영

자동 승격은 하지 않았고(`completed.json`의 `promoted: false`) 결과를 본 뒤 `promote_profile.py`로 따로 적용했다. 프로파일을 `C:\Users\me\Workspace\Strata\data\expert-profile-android-dev-20261104.bin`에 두고 운영 config에서 `args[--expert-profile]` 하나만 바꿨다. 재시작 후 Android/언어 6문항이 모두 통과했고 `ANDROID_DEV_PROFILE_OK`를 받았다(`promoted.json`, `production-quality.json`). Mac 터널에서는 `ANDROID_DEV_TUNNEL_OK`(`tunnel-smoke.json`), 나중에 다시 확인할 때는 `ANDROID_PLACEMENT_ACTIVE`(`deployment-recheck.json`)가 왔다.

## 한계

- 출력 문자열 일치는 stock-before/android 3/12, stock-after/android 2/12였다. 같은 설정인 stock-before/stock-after도 4/12라서 출력 차이를 배치 변경 탓으로 돌릴 수 없다(`../nvfp4-tuning-notes.md`).
- 생성 코드는 실행하지 않았다. 장문, 이미지, 일반 품질은 검증하지 않았다.
- 학습 비중은 요청 수 기준이다. 실제 전문가 호출 수 비중과는 다르다.

## 파일 안내

- `android_experiment.py`: 학습, probe, 비교, 복원까지 하는 runner. `make_profile.py`, `promote_profile.py`는 프로파일 생성과 운영 적용 스크립트다.
- `corpus.json`: 학습 작업, 언어 probe, 속도·정답 프롬프트 전체.
- `preflight.json`, `production-before.json`: 시작 전 운영 상태와 운영 config 사본.
- `development-routing*`, `routing-complete.json`: 학습 단계 config·로그와 trace 요약(56요청, 119,843,328 bytes, SHA-256).
- `profile.json`: 새 프로파일의 SHA-256, 학습 요청 구성, 생성 방법.
- `<arm>.json`, `-config.json`, `-startup.json`, `-requests.json`, `-quality.json`, `-telemetry.csv/.jsonl`, `.log`: arm별 결과와 원본.
- `comparison.json`, `language-analysis.json`: 4개 arm 모음과 언어 분석.
- `restored.json`, `restore-smoke.json`: 실험 직후 복원 확인. `experiment.log`: 진행 기록(`experiment.stderr.log`는 비어 있다).

`routing-requests.json`(45MB), `training-trace.bin`, 프로파일 `*.bin`처럼 1MB를 넘는 원본은 저장소에서 뺐다.
