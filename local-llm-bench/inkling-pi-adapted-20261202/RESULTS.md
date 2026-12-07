# M5 Pro · Inkling 2 Mini pi-adapted vs 순정 (pi / OMP)

**결론: pi-adapted는 OMP에서도 정확도 손실 없이 돌아가고, 순정보다 빠르며 출력이 짧다.** 코딩 숨은 테스트는 adapted가 pi·OMP 모두 60/60, 순정은 OMP에서 한 번 59/60이었다. 줄어든 폭은 pi(시간 −42%, 출력 토큰 −38%)가 OMP(−19%, −28%)보다 크다. 모델 카드의 "출력 토큰 약 40% 감소"와 같은 방향이다.

| 하네스 · 모델 (과제 3개 × 3회) | 코딩 정답 (20점 × 3) | 주간보고 8항목 | 총 시간 | 출력 토큰 합 | 도구 호출 합 |
|---|---:|---:|---:|---:|---:|
| pi · 순정 Q8_0 | 60/60 | 24/24 | 699.6초 | 46,703 | 43 |
| pi · **pi-adapted** Q8_0 | 60/60 | 24/24 | **406.4초** | **28,752** | 38 |
| OMP · 순정 Q8_0 | 59/60 | 24/24 | 687.8초 | 31,106 | 38 |
| OMP · **pi-adapted** Q8_0 | 60/60 | 23/24 | **554.1초** | **22,398** | 38 |

## Q4 비교: 운영 중인 UD-Q4_K_M vs pi-adapted UD-Q4_K_M

**Q4에서도 정답 손실은 없다. 다만 토큰 생성 속도가 adapted 쪽이 약 13~19% 느려서, 작업당 시간 이득은 pi −33%, OMP −3%로 줄어든다.** adapted Q4는 [metazero/Inkling-2-Mini-pi-adapted-GGUF](https://huggingface.co/metazero/Inkling-2-Mini-pi-adapted-GGUF)의 `UD-Q4_K_M` 파일이다(unsloth UD-Q4_K_M 레시피 + LoRA attention 96개 텐서 Q8_0, 16.61 GB, SHA-256 일치). 비교 대상은 운영 중인 unsloth `UD-Q4_K_M` 파일이고 두 파일의 크기는 같다. 같은 조건으로 각각 3회 돌렸다. [runs/20261202-072234](runs/20261202-072234/)

| 하네스 · 모델 (과제 3개 × 3회) | 코딩 정답 | 주간보고 8항목 | 총 시간 | 출력 토큰 합 | 도구 호출 합 |
|---|---:|---:|---:|---:|---:|
| pi · 순정 UD-Q4_K_M | 60/60 | 24/24 | 530.6초 | 45,483 | 47 |
| pi · **pi-adapted** UD-Q4_K_M | 60/60 | 24/24 | **358.1초** | **32,766** | 48 |
| OMP · 순정 UD-Q4_K_M | 60/60 | 24/24 | 412.6초 | 33,314 | 42 |
| OMP · **pi-adapted** UD-Q4_K_M | 60/60 | 24/24 | 401.6초 | **23,278** | 37 |

| 생성 속도 (Splash + DFlash2, 실사용 요청 서버 로그) | 요청 수 | 가중 평균 | 중앙값 | 출력 ≥500토큰 가중 평균 | tok/cycle 중앙값 |
|---|---:|---:|---:|---:|---:|
| 순정 UD-Q4_K_M | 104 | **88.2 tok/s** | 102.0 | 88.3 | 5.0 |
| pi-adapted UD-Q4_K_M | 172 | **71.6 tok/s** | 69.3 | 77.1 | 5.5 |
| 순정 Q8_0 | 172 | 52.2 tok/s | 50.4 | 54.5 | 5.3 |
| pi-adapted Q8_0 | 169 | 51.2 tok/s | 48.7 | 55.6 | 5.5 |

- **Q4에서 adapted가 느린 원인은 아직 모른다.** 드래프트 채택(tok/cycle)은 adapted가 더 높으니 드래프터 문제는 아니다. 두 파일 크기도 같아서 메모리 대역폭만으로는 설명이 안 된다. 단일 요청 속도는 따로 재지 않았고, 위 수치는 실사용 요청을 섞어 집계한 값이다.
- **보고서 키워드 검사**: 2건이 키워드 검사에 걸렸지만 원문을 읽어 보니 통과였다. "두 지침안"이 "두 안"에, "아직 측정되지 않았다"가 "미측정"에 걸린 경우다.

## 과제별 평균 (3회)

| 과제 | pi 순정 | pi adapted | OMP 순정 | OMP adapted |
|---|---:|---:|---:|---:|
| 주간 집계 버그 수정 (초) | 47.3 | 28.0 | 64.3 | 53.9 |
| 스케줄러 신규 구현 (초) | 142.2 | 78.4 | 130.9 | 97.1 |
| 개인 주간보고 + audit.json (초) | 43.7 | 29.2 | 34.1 | 33.7 |
| 구현 과제 출력 토큰 | 9,405 | 5,605 | 5,782 | 3,814 |

## 감점·오류 내역

- **OMP 순정 구현 1회 9/10**: `simultaneous_finish` 실패. 동시에 끝난 작업을 모두 반영하기 전에 `e`를 배정했다 (`e:(2,3)`, 정답 `(4,5)`). [score.json](runs/20261202-063508/omp-base-r2-build/score.json)
- **OMP adapted 보고서 1회 7/8**: 다음주 항목에 "운영 영향 측정 필요, 미정"을 넣어 보류사항을 계획처럼 적었다(5번 기준 위반, 경계 사례).
- 도구 오류는 모두 `bash` 비정상 종료(작성 중 공개 예제 실패 등)였고 셀당 0~2회다. 최종 결과에는 영향이 없다.
- 12개 셀 모두 rc 0, 입력 파일 보존, audit.json `91·17·28 / 165분` 일치.

## OMP에서 "손실 없음"의 근거와 한계

- 정답률: adapted의 pi와 OMP 결과가 같다(코딩 60/60, audit 3/3). 보고서 8항목은 OMP에서 1회만 경계 감점이 있었다.
- 속도: OMP가 pi보다 느리다. 첫 요청 입력이 OMP 약 9.4K 토큰, pi 약 1.9K 토큰(시스템 프롬프트·도구 정의 차이)이라 프리필이 더 크다. 이 차이는 순정에서도 마찬가지다.
- 어댑터는 pi 기본 도구(read/bash/edit/write) 기준으로 학습됐다. OMP 도구(read/write/edit/bash/grep/glob)에서도 효율 이득은 유지됐지만 폭은 작다.
- 표본은 셀당 3회, 과제 3개(Python 소형 2개 + 합성 보고 1개)다. Terminal-Bench 같은 장시간 과제나 대형 저장소는 검증하지 않았다. 시간은 같은 셀 안에서도 최대 2배까지 벌어진다(예: OMP adapted 구현 51~163초).

## 조건

- **모델**: [harness-hub/Inkling-2-Mini-pi-adapted-GGUF](https://huggingface.co/harness-hub/Inkling-2-Mini-pi-adapted-GGUF) `Q8_0`(어댑터 병합본) vs [ggml-org/Inkling-2-Mini-GGUF](https://huggingface.co/ggml-org/Inkling-2-Mini-GGUF) `Q8_0`. 두 파일 모두 HF SHA-256 일치를 확인했다. 같은 양자화끼리 비교했다(운영 중인 UD-Q4_K_M과는 비교하지 않음).
- **서버**: M5 Pro, Splash 앱 엔진(`/Applications/Splash.app` 런처 CLI) + Inkling DFlash2 드래프터, 컨텍스트 131,072, 127.0.0.1:18196 → SSH 터널. Splash GUI 조작(CUA)은 M5 Pro에 Orca Computer Use용 손쉬운 사용·화면 녹화 권한이 없어서 쓰지 않았다. 엔진은 GUI와 같은 바이너리다. [serve.sh](serve.sh)
- **하네스**: pi 1.7.0 `-p --mode json --thinking high` (확장·스킬·컨텍스트 파일·MCP 끔), OMP 19.4.0 `-p --mode json --thinking=high` (격리 프로필). 두 하네스 모두 `openai-completions`, 턴 출력 상한 32,768 (어댑터 카드 평가 조건). [run.py](run.py)
- **과제·채점**: 기존 [omp-coding 벤치](../bonsai-inkling-agent/omp-coding/RESULTS.md)의 `cases.py`·`grade.py`·`rubric.md`를 그대로 썼다. 보고서 1~4·6·7번은 키워드 검사, 5번은 직접 판독, 8번은 audit.json 자동 검사다.
- **순서**: 1차 adapted→순정 1회, 2차 순정→adapted 2회(순서 효과 상쇄). 원본: [runs/20261202-054807](runs/20261202-054807/) · [runs/20261202-063508](runs/20261202-063508/) · 각 폴더 `summary.json`, 셀별 `events.jsonl`·`score.json`·`workspace/`. 1MB가 넘는 `events.jsonl`은 저장소에 올리지 않아서 일부 셀에는 없다. 개인 주간보고 셀은 입력 데이터를 공개하지 않아 폴더째 뺐고, 시간·토큰·audit 결과는 `summary.json`에 남아 있다.
- **이전 시험과의 차이**: 이전 omp-coding 시험은 `--thinking=off`, UD-Q4_K_M, 출력 상한 8,192 조건이었다. 이번에는 어댑터 학습 조건인 reasoning `high`에 맞췄으므로 이전 시간과 직접 비교하지 않는다.
