# M5 Pro · Qwen4-35B-A3B UD-Q4_K_M vs Inkling-2-Mini (pi / OMP)

**결론: Qwen4-35B-A3B UD-Q4_K_M은 생성 속도가 Inkling Q4 대비 1.5~1.9배 빠르고(가중 평균 136.2 tok/s), OMP에서는 코딩 60/60·주간보고 24/24 만점이다.** 다만 OMP에서는 추론 토큰을 Inkling pi-adapted Q4 대비 약 2.1배 많이 써서 OMP 총 시간(408.8초)은 Inkling pi-adapted Q4(401.6초)와 거의 같았다. `pi`에서는 196.5초로 Inkling pi-adapted Q4(358.1초) 대비 −45% 단축됐지만, `r3-build` 1회에서 추론 토큰 0으로 답하는 바람에 7/10으로 감점됐다(57/60).

## 3과제 × 3회 비교 (Q4 기준, Inkling은 2026-12-02 동일 과제 실측)

| 하네스 · 모델 (과제 3개 × 3회) | 코딩 정답 (20점 × 3) | 주간보고 8항목 | 총 시간 | 출력 토큰 합 | 도구 호출 합 |
|---|---:|---:|---:|---:|---:|
| pi · **Qwen4-35B-A3B** UD-Q4_K_M | 57/60 | 24/24 | **196.5초** | **25,062** | 56 |
| pi · Inkling pi-adapted UD-Q4_K_M | 60/60 | 24/24 | 358.1초 | 32,766 | 48 |
| pi · Inkling 순정 UD-Q4_K_M | 60/60 | 24/24 | 530.6초 | 45,483 | 47 |
| OMP · **Qwen4-35B-A3B** UD-Q4_K_M | **60/60** | **24/24** | 408.8초 | 48,469 | 39 |
| OMP · Inkling pi-adapted UD-Q4_K_M | 60/60 | 24/24 | **401.6초** | **23,278** | 37 |
| OMP · Inkling 순정 UD-Q4_K_M | 60/60 | 24/24 | 412.6초 | 33,314 | 42 |

## 생성 속도 (Splash + DFlash2, 실사용 벤치 요청 서버 로그)

| 모델 | 요청 수 | 가중 평균 | 중앙값 | 출력 ≥500토큰 가중 평균 | tok/cycle 중앙값 |
|---|---:|---:|---:|---:|---:|
| **Qwen4-35B-A3B UD-Q4_K_M** (Splash 1.7.6 + RadixArk DFlash2) | 104 | **136.2 tok/s** | **131.0** | **138.6** (n=39) | 3.6 |
| Inkling 순정 UD-Q4_K_M (Splash 1.7.5 + incoai DFlash2) | 104 | 88.2 tok/s | 102.0 | 88.3 | 5.0 |
| Inkling pi-adapted UD-Q4_K_M (Splash 1.7.5 + incoai DFlash2) | 172 | 71.6 tok/s | 69.3 | 77.1 | 5.5 |

- Qwen4-35B-A3B 요청별 범위는 최소 78.6 tok/s, 최대 293.7 tok/s, 총 서버 출력 73,565토큰, 최대 입력 23,966토큰이다.
- 스모크 단문(`17 * 23`): `391` (`stop`), TTFT 0.1s, 274.4 tok/s, 8.0 tok/cycle.

## Qwen4-35B-A3B 과제별 평균 (3회)

| 과제 | pi 시간 (초) | pi 출력 (추론) | OMP 시간 (초) | OMP 출력 (추론) |
|---|---:|---:|---:|---:|
| 주간 집계 버그 수정 (`repair`) | 21.6 | 2,981 (1,209) | 31.7 | 3,917 (2,633) |
| 스케줄러 신규 구현 (`build`) | 35.3 | 4,482 (1,311) | 86.6 | 10,175 (8,487) |
| 개인 주간보고 + `audit.json` (`personal`) | 8.6 | 891 (400) | 18.0 | 2,064 (1,544) |

## 감점·특이사항

- **`pi-qwen4Q4-r3-build` 7/10**: `reasoning_tokens: 0` (12.89초)으로 추론 없이 구현해서 `simultaneous_finish`, `serial_tie`, `backfill` 3개가 실패했다. [score.json](runs/20261204-194930/pi-qwen4Q4-r3-build/score.json)
- **OMP 9개 셀 전부 통과**: 코딩 6회 모두 10/10, 주간보고 3회 모두 8/8(보류사항을 다음주 계획으로 잘못 적은 사례 없음), `audit.json` 3/3 일치(`91·17·28 / 165분`), 입력 파일 불변.
- **도구 오류**: pi 7회(`bash`), OMP 2회(`bash`) — 전부 공개 예제를 확인하다 비정상 종료한 것이고 최종 `rc: 0`이다.

## 조건

- **모델**: `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` (`00001-of-00002` SHA-256 `e726deb2…45f7d76`, `00002-of-00002` SHA-256 `419b9385…808dc4b4`, `mmproj-BF16.gguf` SHA-256 `db3ccef7…15a70e`) + `RadixArk/Qwen4-35B-A3B-Dflash2` (`model.safetensors` SHA-256 `50dd263e…ad3dc9d`). 전부 HF OID와 일치하는 것을 확인했다.
- **서버**: M5 Pro 64GB, Splash 1.7.6 앱 GUI 로드 (`:8000`, `local/Qwen4-35B-A3B-UD-Q4_K_M`, 컨텍스트 262,144, KV/캐시 상태 int8, text only) → SSH 터널(`127.0.0.1:18198`).
- **하네스**: pi 1.7.0 (`--thinking high`), OMP 19.4.3 (`--thinking=high`), `openai-completions`, 컨텍스트 131,072 / 출력 상한 32,768. [run.py](run.py) · [runs/20261204-194930](runs/20261204-194930/). 개인 주간보고 셀은 입력 데이터를 공개하지 않아 폴더째 뺐고, 시간·토큰·audit 결과는 `summary.json`에 남아 있다.
- **주의**: Inkling 비교 수치는 2026-12-02(`Splash 1.7.5`, `OMP 19.4.0`, 컨텍스트 131,072 서버 설정) 기록을 가져왔다. 이번 실행은 Splash 1.7.6 앱 운영 설정(컨텍스트 262,144, `OMP 19.4.3`)에서 했다.
