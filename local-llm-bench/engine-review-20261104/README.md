# 추론 엔진 아이디어 검토 (2026-11-04)

MoE 전문가 오프로딩을 다루는 공개 엔진·PR(FreeToken, Colibri, ik_llama.cpp, ExLlamaV3, Splash, Sushi 등)을 훑어보고, 지금 쓰는 Strata에 바로 가져올 만한 게 있는지 따져 본 기록이다. 새 엔진을 설치하기보다 Strata에 이미 있는 두 기능부터 Windows 머신(RTX 4090 24GB, Ryzen 7950X3D, RAM 64GB, NVFP4)에서 켜 보고 쟀다.

- PCIe 자동 배분: 고정 `--pcie-frac 0.20`을 빼서 엔진이 직접 보정하게 한다
- 비동기 전문가 교체: `--adapt-async 1`

순서는 기준선 전 → PCIe 자동 → 비동기 → 기준선 후, arm마다 12회 × 384 출력 토큰이다.

| 구성 | 평균 end-to-end tok/s | 기준 평균 대비 | 정답 검사 |
|---|---:|---:|---:|
| 기준선 전 | 62.19 | — | 14/14 |
| PCIe 자동 배분 | 62.84 | +1.40% | 14/14 |
| 비동기 전문가 교체 | 72.15 | +16.42% | 14/14 |
| 기준선 후 | 61.76 | — | 14/14 |

PCIe 자동 배분은 거의 차이가 없었고 비동기 교체는 16% 넘게 빨랐다. 대신 출력 문장이 기준선과 12개 중 1개만 같아서 품질이 그대로인지는 이 실험으로 알 수 없었다. 그래서 바로 적용하지 않고 [async-quality-20261104](../async-quality-20261104/)에서 정답률을 따로 확인했다.

전체 내용과 엔진별 판단은 [engine-review.md](engine-review.md)에 있다.

## 파일

- `compare_controls.py`: 4개 arm을 순서대로 돌리는 실행기
- `comparison.json`, `verification-summary.json`: arm별 결과와 요약
- `<arm>.json`, `-requests.json`, `-quality.json`, `-startup.json`, `-config.json`, `-telemetry.jsonl/.csv`, `.log`: arm별 결과, 요청, 정답 검사, 시작 상태, 설정, telemetry, 서버 로그
- `completed.json`, `restored.json`, `restore-smoke.json`: 운영 설정 복원 확인

1MB가 넘는 원본 파일은 저장소에 넣지 않았다.
