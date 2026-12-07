# 추론 엔진 아이디어 검토 — 2026-11-04

## Windows 실측 결과

비동기 전문가 교체는 유망하지만 자동으로 적용하지는 않았다. 운영은 기존 Android 프로파일·고정 PCIe 0.20으로 되돌렸다.

| 구성 | 평균 end-to-end tok/s | 기준 평균 대비 | CPU 평균 % | GPU 평균 W | 정답 검사 |
|---|---:|---:|---:|---:|---:|
| 기준선 전 | 62.19 | — | 52.14 | 165.58 | 14/14 |
| PCIe 자동 배분 | 62.84 | +1.40% | 54.82 | 170.53 | 14/14 |
| 비동기 전문가 교체 | 72.15 | +16.42% | 59.99 | 183.85 | 14/14 |
| 기준선 후 | 61.76 | — | 54.73 | 168.30 | 14/14 |

기준 평균은 전·후 요청별 평균 속도를 다시 평균한 61.975 tok/s다. GPU 전력과 CPU 사용 증가도 같이 나타났다. 후보별 최소 가용 RAM 관측값은 auto 4.85GiB, async 4.10GiB였고 기준선 후에도 3.58GiB까지 내려갔다. 실행 순서를 고정했기 때문에 그 사이 환경 변화와 후보 효과를 완전히 떼어 보지는 못했다.

검증 조건은 4 arms × 12회 × 384 출력 토큰이고 정답 56/56, arm별 요청 수 27/27, telemetry 수집 오류 0이다. 짧은 개발 프롬프트를 썼고 262K는 설정한 용량일 뿐 실제 입력 길이가 아니다. 순서는 기준선 전 → auto → async → 기준선 후다. 무작위 교차 반복, 장문, 생성 코드 실행 검증은 하지 않았다.

출력은 같지 않았다. 기준선 전·후는 12/12 문장이 일치했는데 auto는 기준선 전과 0/12, async는 1/12만 일치했다. 출력이 왜 바뀌었는지, 품질이 떨어졌는지는 이 실험으로 판정할 수 없다. 그래서 +16.42%는 실사용 요청에서 본 속도이고, 같은 토큰을 계산할 때의 순수한 속도 향상이나 일반 품질이 유지된다는 증명으로 볼 수 없다.

`completed.json`과 `restore-smoke.json`에서 운영 복원과 `ENGINE_REVIEW_RESTORED`/stop을 확인했다. 운영 JSON과 전문가 프로파일 SHA-256 불변 검사를 통과했고 `promoted=false`다. 전체 원본은 이 폴더의 JSON/JSONL/CSV/log에 있다. 마지막 독립 검토는 review packet 안에서만 APPROVED였고 소스와 실기를 독립적으로 다시 검증한 건 아니다.

## 판단 기준

현재 Windows 운영 구성은 RTX 4090 24GB·Ryzen 7950X3D·RAM 64GB, Strata engine 0.1.56, NVFP4, Android 개발 전문가 프로파일, 262144 context, INT8 KV, resident 41GiB, PCIe share 0.20, tail skip 0이다. Mac 설정은 바꾸지 않았다.

모델 가중치·전문가 수·라우팅을 임의로 바꾸지 않는 최적화만 비교했다. 캐시에서 빠진 전문가를 생략하거나 다른 걸로 대체하는 방식은 뺐다. 실행 순서나 커널 차이로 생기는 수치 차이, 일반 품질 동등성은 따로 검증할 대상이다. 장비·모델·양자화·출력 길이가 다른 공개 tok/s는 현재 구성에서 기대할 속도가 아니다.

## Windows에 먼저 적용할 아이디어

| 출처 | 확인한 구현 | 현재 구성 판단 |
|---|---|---|
| [FreeToken](https://github.com/FlashML-org/FreeToken/tree/main/python/freetoken/moe) | CPU GEMV와 PCIe gather의 대역폭을 따로, 또 동시에 측정해서 CPU/GPU miss 분배를 정한다 | 자원 경합까지 같이 재는 방식이 쓸 만하다. Strata에 이미 있는 PCIe 자동 보정부터 비교했다. FreeToken 자체는 옮겨 오거나 설치하지 않았다 |
| [Colibri](https://github.com/JustVugg/colibri/blob/main/docs/qwen36-cuda-tier.md) | 이전 사용 기록으로 VRAM을 예열하고 자주 쓰는 전문가를 승격한다 | 현재 Android 프로파일과 적응형 교체에 비슷한 기능이 있다. 공개된 Qwen3.6/다른 GPU 결과를 NVFP4 4090 속도로 환산하지 않는다 |
| [Strata](https://github.com/niko1221/Strata) | 프로파일 초기 배치, RAM↔VRAM 적응형 교체, PCIe 자동 배분, MTP가 이미 있다 | 새 엔진을 만드는 대신 고정 PCIe share 제거와 `--adapt-async 1`을 따로 비교했다. 로컬 소스가 더 최신일 수 있어서 실제 0.1.56 로그로 기능이 켜졌는지 확인했다 |
| [ik_llama.cpp PR 2644](https://github.com/ikawrakow/ik_llama.cpp/pull/2644) | `--moe-cache-mib`로 CPU 상주 전문가의 GPU 동적 캐시 크기를 지정한다 | 이미 머지된 기능이다. 현재 Strata와 개념이 겹친다. PR의 3090·Threadripper·IQ4_XS·32K 결과는 현재 NVFP4와 바로 비교할 수 없다 |
| [ExLlamaV3](https://github.com/turboderp-org/exllamav3) | CPU expert offload, Flash-Next 구조, Windows 비동기 n-gram 디스크 읽기를 지원한다 | 전송과 계산을 겹치는 방식은 참고할 만하다. EXL3는 가중치 포맷이 달라서 GGUF/NVFP4에 그대로 옮길 수 있는 최적화가 아니다 |
| [QuestWend](https://github.com/kishida/questwend/blob/main/tests/qwen4/README.md) | SSD expert cache와 PLE disk/ram 경로를 비교했다 | 필요한 PLE 행만 읽고 RAM은 전문가에 남겨 두는 원칙이 쓸 만하다. `--ngram off`와 `--resident-decode`는 출력이 달라져서 뺐다. 작은 모델에서 확인한 걸 실제 모델 전체의 수치 동등성으로 넓히지 않는다 |
| [Lean-QwenFlash](https://github.com/MaxDevv/lean-qwenflash) | NVMe 직접 읽기, 제한된 GPU 캐시, 모든 전문가 계산을 GPU에서 한다 | RAM/VRAM이 아주 작은 환경을 위한 해법이다. 4090에 RAM 8GB·VRAM 16GB 제한을 건 실험이고 262K 출력은 약 20 tok/s다. RAM 64GB인 현재 구성보다 빠르다는 뜻이 아니다 |
| [moe-on-a-desk Windows](https://github.com/hokar3361/moe-on-a-desk/tree/main/windows) | llama.cpp 기반 Metal/CUDA 커널·실행 그래프·MTP 관련 최적화 묶음 | 현재 Strata에 통째로 패치할 수는 없다. 같은 경로의 중복 계산과 동기화를 없애는 아이디어만 후보다. Windows 비교는 IQ3_XXS·RAM 128GB이고 MTP draft도 Q8e4로 바뀌어서 이득이 전부 커널 하나를 바꾼 덕은 아니다 |
| [Condor](https://github.com/surya-koritala/condor/blob/main/docs/HOW_IT_WORKS.md) | 사용 빈도에 따라 비트를 배분하고 전문가를 생략하는 Hummingbird 엔진 | 양자화 변경과 전문가 생략이 들어가서 품질을 지킨다는 현재 제약에 맞지 않아 뺐다. 엔진 라이선스 BUSL-1.1은 앱 소스의 Apache-2.0과 달라서 상용 생산 사용 조건을 따로 확인해야 한다 |

### 실제 Strata 제어 활성화 증거

- `pcie-auto.log`: 26.8 GB/s 링크 측정 → 초기 share 0.20 → CPU pool 58 us/miss 측정 후 share가 0.25로 바뀌었다. 옵션이 받아들여진 것만이 아니라 자동 조정이 실제로 일어났다.
- `adapt-async.log`: `adaptive tier asynchronous (--adapt-async 1)`와 실제 교체 round가 찍혔다. 원래 있던 adaptive-overlap 기능과는 다른 것이다. 이 실행에서는 `adaptive overlap: off: not with --adapt-async`였다.
- 두 후보 모두 기존 모델·프로파일을 그대로 둔 임시 설정으로 돌렸다. 운영 JSON은 건드리지 않았다. 최종 수치는 `comparison.json`, 복원 여부는 `completed.json`·`restore-smoke.json`으로 판단했다.

## M5 Pro 64GB 후보

| 엔진 | 참고할 기능 | 공개 측정의 한계 |
|---|---|---|
| [Splash 1.5.0](https://github.com/incoai/splash/tree/1.5.0) | ARC 기반 expert streaming, SSD read-ahead, DFlash2 verify-row 비용 최적화 | README의 95 tok/s는 M5 Pro 20-core GPU·64GB·Flash-Next Q2_0·짧은 코딩 입력 조건이다. 긴 실제 대화에서 60~70 tok/s가 나온다는 보장은 없다 |
| [Kapitsa 0.2.26](https://github.com/nace-ai/kapitsa/tree/v0.2.26) | 자체 엔진과 Splash 기반 KFlash 경로를 나눠서 봐야 한다 | [61.3 tok/s 측정](https://github.com/nace-ai/kapitsa/blob/v0.2.26/bench/results/2026-10-30-m5-pro-flash-next-kflash/README.md)은 Splash 기반 경로 결과다. 같은 실험의 plain Splash와 구간이 겹쳐서 문서에서도 tie로 판정했다. Sushi EXL3의 자동 expert streaming 지원으로 넓혀 읽으면 안 된다 |
| [Sushi](https://github.com/beamivalice/sushi) | 낮은 비트 전용 pack, MTP/DFlash2, 메모리 예산에 맞춘 streaming | [STQ 2.75bpw](https://huggingface.co/beemster/Qwen3.8-Flash-Next-Sushi-STQ-2.75bpw)는 64GB 후보지만 OS와 KV 몫의 여유가 필요하다. [벤치](https://github.com/beamivalice/sushi/blob/main/benchmarks.md)의 주 장비는 M5 Max 128GB라서 작은 Mac용 계획치를 실측으로 치지 않는다. expert-pick tolerance 같은 손실 허용 옵션 결과는 exact 경로와 따로 본다 |
| [Lily](https://github.com/fabiogreter/lily-qwen3.8-flash-next/blob/main/docs/low-ram-experts.md) | 사용 빈도 기반 expert residency, 페이지 캐시 제어, Metal 경로 | 64GB 조건 일부는 M5 Max 128GB에서 RAM balloon으로 흉내 낸 것이다. RAM 용량을 흉내 내도 M5 Pro의 대역폭·GPU까지 재현되지는 않는다. 8K prefill chunk에서 MTP 수락률이 떨어진 기록도 있다 |
| [Slipstream](https://github.com/pnanj/slipstream) | M5 Pro에서 장문 맥락 지속 처리량을 실제로 측정했다 | Swift 변형이고 KV 구조가 달라서 같은 모델 비교가 아니다. 문서의 96K~130K 결과는 약 32.9 tok/s라 장문 60~70 tok/s의 근거가 되지 못한다 |

Mac에서는 다른 엔진을 설치해 보는 것보다 현재 모델·포맷·실제 context·SSD miss 여부를 확인하는 게 먼저다. Strata의 STRP `.bin`은 다른 엔진으로 바로 옮길 수 없다. 전문가 수와 ID 체계가 같은지도 먼저 봐야 한다.

## 품질·측정 경계

속도는 같은 요청·같은 출력 길이·같은 가중치 조건에서 비교하는 걸 우선한다. MTP 수락률, 출력 문장, 캐시 상태가 달라지면 처리 경로도 달라진다. 정답 검사를 통과했다고 코드 실행 정확성이나 일반 품질 동등성이 증명되지는 않는다. 전문가 생략, 다른 expert로 대체, PLE 제거, 양자화 변경은 별도 품질 실험 없이 채택하지 않는다.

이번 검토에서는 대체 엔진 설치, 모델 재다운로드, Mac 설정 변경을 하지 않았다. Windows 후보를 운영에 올릴지는 이번 비교와 따로 정한다.
