# 코딩 전문가 배치 비교 (2026-11-03 밤)

RTX 4090 24GB Windows 머신(Strata 엔진 0.1.56)에서 돌린 비교다. 운영 모델 `qwen3.8-flash-next-nvfp4-gptq`(NVFP4)의 전문가 상주 순서를 코딩 요청으로 다시 학습하면 얼마나 빨라지는지 봤다. 같은 자리에서 `ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF`의 IQ1_M도 함께 쟀다. 모델 가중치는 건드리지 않았다. 바뀐 것은 `--expert-profile`로 넘기는 상주 순서 파일뿐이다.

원래는 2026-11-04 00:05 KST 예약 실행이었는데 시작 시각을 2026-11-03 23:11로 당겨서 돌렸다. preflight는 23:12:35, Coder 다운로드 검증은 23:44:16, 비교 완료는 23:47:10이다(`preflight.json`, `download-complete.json`, `completed.json`).

## 어떻게 했나

`coding_experiment.py --experiment` 한 번으로 아래 순서를 돌렸다. arm마다 별도 config JSON을 만들어 엔진을 재시작했고 운영 `strata-nvfp4.json`은 바꾸지 않았다.

1. `nvfp4-stock`: 운영 그대로(`data/expert-profile.bin`)
2. `nvfp4-training`: `expert_profile_save`를 켜고 코딩 프롬프트 6종을 2바퀴, 총 12회 384토큰으로 요청해 프로파일을 저장
3. `nvfp4-coding-profile`: 저장한 프로파일을 `coding-profile-frozen.bin`으로 복사해 고정한 뒤 측정
4. `nvfp4-stock-repeat`: 운영 그대로 다시 측정
5. 운영 복원 후 `coder-iq1_m` 측정, 다시 운영 복원

평가 arm마다 워밍업 1회 뒤 긴 코드 생성 프롬프트 3종(Python, Kotlin, TypeScript)을 3번씩 384토큰으로 요청했다. 이어서 `quality_tune.py`의 thinking 정답 문제 8개를 돌렸다. 측정 루틴과 telemetry 수집은 `run_experiment.py`의 함수를 가져다 썼다. 외부 요청이 섞이면 중단하게 해 뒀고 실제로 섞인 arm은 없었다.

## 결과

| arm | 평균 e2e tok/s | 평균 decode tok/s | 평균 prompt ms | 정답 | 최소 RAM 여유 GiB | 평균 디스크 읽기 MB/s | 평균 GPU 전력 W |
|---|---|---|---|---|---|---|---|
| nvfp4-stock | 44.55 | 46.74 | 392.2 | 8/8 | 6.42 | 966.2 | 149.9 |
| nvfp4-coding-profile | 69.84 | 73.42 | 254.4 | 8/8 | 7.27 | 204.4 | 172.7 |
| nvfp4-stock-repeat | 45.01 | 47.21 | 380.3 | 8/8 | 7.48 | 958.4 | 149.2 |
| coder-iq1_m | 118.15 | 125.33 | 170.1 | 8/8 | 33.09 | 4.1 | 217.8 |

기본 프로파일 18회 평균 44.78 tok/s와 비교하면 코딩 재배치는 55.97% 빨랐다. 각 arm의 속도 요청 9회는 모두 384토큰을 채웠고 telemetry 오류는 0이었다. 학습 요청 12회도 전부 384토큰이었다(`training-requests.json`).

디스크 읽기가 966MB/s에서 204MB/s로 줄어든 것을 보면 코딩 요청에 자주 불리는 전문가가 RAM/VRAM에 먼저 올라간 효과로 읽힌다. 다만 이건 telemetry를 보고 한 해석이고 적중률을 따로 재지는 않았다. Coder IQ1_M은 디스크를 거의 읽지 않았고 RAM도 33GiB 넘게 남았다. 모델 전체가 메모리에 들어간 것으로 보이지만 확인한 사실은 아니다.

## 주의할 점

- 정답 8문제는 짧은 smoke다. 생성한 코드는 실행하지 않았고 일반 품질이나 장문 품질이 같다는 근거도 아니다.
- 출력 원문 일치는 기본↔재배치 2/9, 기본↔기본 반복 6/9였다(`../nvfp4-tuning-notes.md`). 재배치 후 출력이 완전히 같다고 주장할 수 없다.
- Coder는 다른 모델을 IQ1_M으로 강하게 줄인 것이라 NVFP4와 속도만 놓고 우열을 가르면 안 된다. 품질 차이는 이 8문제 말고는 보지 않았다.
- 운영 자동 승격은 없었다. 비교가 끝난 뒤 `strata-nvfp4.json`으로 복원했고 `final-smoke.json`에서 `NIGHT_RESTORED_OK`를 받았다. 이 코딩 프로파일은 다음 실험(`../android-dev-experts-20261104/`)에서 `mixed-coding` arm으로 다시 쓰였다.

## 파일 안내

- `coding_experiment.py`: 다운로드, preflight, 비교 실행, self-test를 모두 담은 runner. `runner-before-rate-limit.py`는 다운로드 속도 제한을 넣기 전 사본이다.
- `run_experiment.py`, `quality_tune.py`: 앞선 실험에서 쓰던 측정 헬퍼와 정답 문제. runner가 import한다.
- `register_tasks.ps1`: Windows 작업 스케줄러 등록 스크립트(보존용).
- `preflight.json`, `production-snapshot.json`, `topology.json`: 실행 전 운영 상태, 운영 config 사본, CPU 코어 구성.
- `download.log`, `download-complete.json`, `download-process.json`: Coder IQ1_M 두 파일(합계 58,408,584,928 bytes) 다운로드 기록과 SHA-256.
- `<arm>.json`, `-config.json`, `-startup.json`, `-requests.json`, `-telemetry.csv/.jsonl`, `.log`: arm별 결과, 사용한 config, 기동 metrics, 요청 원본, 자원 telemetry, 엔진 로그.
- `comparison.json`: 4개 arm 결과 모음. `completed.json`: 완료 시각과 운영 SHA-256.
- `nvfp4-restored.json`, `final-restored.json`, `final-smoke.json`: 복원 확인.
- `experiment.log`: 실행 순서와 arm별 요약 한 줄씩.

학습된 프로파일(`coding-profile.bin`, `coding-profile-frozen.bin`) 같은 `*.bin`과 1MB 넘는 원본 파일은 저장소에서 뺐다.
