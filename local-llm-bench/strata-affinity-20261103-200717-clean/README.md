# Strata CPU 배치 비교와 262K context 검증 (2026-11-03)

Windows 머신(RTX 4090 24GB, Ryzen 7950X3D, RAM 64GB)에서 Strata 0.1.56으로 `qwen3.8-flash-next-nvfp4-gptq`를 돌리며 CPU pool worker를 어느 코어에 둘지 비교했다. 7950X3D는 CCD 두 개의 L3 크기가 달라서(96MiB / 32MiB) 캐시 큰 쪽에만 몰아 주면 빨라질지, SMT 논리 코어까지 쓰면 나아질지가 궁금했다. 그다음 가장 빠른 배치로 context를 131072에서 262144로 늘려 실제 장문 입력이 들어가는지 확인했다.

폴더 이름의 `-clean`은 영상 재생 없이 다시 돌린 결과라는 뜻이다. 첫 시도 중간에 영상을 틀어서 그 결과는 부하가 섞였을 수 있는 자료로 따로 뒀고 여기에는 없다.

## 비교한 배치

토폴로지는 Windows API로 확인했다(`topology.json`). L3 96MiB CCD가 논리 CPU 0~15, 32MiB CCD가 16~31이고 SMT 짝은 (0,1), (2,3), …, (30,31)이다. host 스레드는 모두 CPU 0에 두고 `--pcie-frac 0.20`, `--pool-tasks 48`은 고정했다.

| arm | worker 위치 | worker 수 |
|---|---|---:|
| baseline | 물리 코어 2,4,…,30 (양쪽 CCD) | 15 |
| vcache | 캐시 CCD 물리 코어 2,4,…,14 | 7 |
| smt | 논리 CPU 2~31 전부 | 30 |

각 arm은 warmup 1회, 대표 작업 3종(code, design, korean) × 3회(매번 384토큰 생성), thinking 켠 정답 문제 2건(arithmetic, python_alias)으로 구성했다. temperature 0이다. 실행 순서는 baseline → vcache → smt → baseline-repeat → vcache-repeat이고 smt만 반복하지 않았다. 시작 로그에서 실제 worker 배치를, `/metrics`에서 worker 수와 context를 확인한 뒤에만 측정했다. 1초 간격으로 GPU 전력, CPU/GPU 사용률, RAM 여유를 기록했다. CPU 전력은 이 API에 없어서 수집하지 못했다.

## 결과 (128K context)

| arm | 평균 e2e tok/s | 평균 decode tok/s | CPU % | GPU W | 최소 RAM 여유 GiB | 정답 |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 36.66 | 38.66 | 54.3 | 153.2 | 6.10 | 2/2 |
| vcache | 35.64 | 37.70 | 28.9 | 151.0 | 6.38 | 2/2 |
| smt | 34.37 | 36.26 | 92.7 | 148.4 | 6.17 | 2/2 |
| baseline-repeat | 38.32 | 40.61 | 53.7 | 154.3 | 6.65 | 2/2 |
| vcache-repeat | 37.88 | 39.97 | 28.4 | 153.0 | 6.58 | 2/2 |

반복분까지 합친 평균은 baseline 37.49 tok/s(18회), vcache 36.76 tok/s(18회), smt 34.37 tok/s(9회)다. 캐시 CCD에만 두면 CPU 사용률이 절반 가까이 떨어지지만 속도는 조금 낮았다. SMT를 켜면 CPU가 90%를 넘게 돌았는데 오히려 가장 느렸다. 같은 baseline도 처음과 반복 사이에 1.7 tok/s 정도 차이가 나서 baseline과 vcache의 차이는 이 표본으로 확실하다고 하기 어렵다. 그래도 속도가 기준이라 기본 물리 코어 배치를 골랐다. 모든 arm에서 요청 수 12건이 맞았고 telemetry 수집 오류는 0이었다.

## 262K context 검증

`context_test.py baseline 41`로 baseline 배치에 context 262144, resident 41GiB를 걸고 돌렸다.

- 짧은 대표 작업 9회 평균은 e2e 33.01 tok/s, decode 34.86 tok/s다. 128K의 37.49 tok/s보다 12%쯤 낮다.
- 실제 31,586토큰과 259,593토큰 입력에서 앞·중간·뒤 레코드 값을 모두 맞혔다. 259,593토큰 prefill은 152.213초 걸렸다.
- 이어서 259,602토큰 문맥 뒤에 384토큰을 생성했다(decode 35.7 tok/s, cached 245760).
- 시작 직후 물리 RAM 여유는 8.11GiB, 커밋 여유는 66.58GiB였다. 작업 노트 기준으로 전체 306개 표본의 최소 물리 RAM 여유는 4.80GiB, 커밋 여유는 63.11GiB였다.

속도가 12% 떨어지는 걸 확인하고도 262K를 운영에 적용했다. 적용 뒤 응답과 Mac OMP 터널 응답 확인 기록이 `deployment262.json`, `tunnel262-smoke.json`에 있다.

## 파일

- `run_experiment.py`: 배치 비교 실행기. arm마다 설정을 만들고 재시작해 측정한 뒤 운영 설정으로 되돌린다. `--self-test`로 평균 계산과 배치 로그 파싱을 점검한다.
- `context_test.py`: 262K 장문 조회와 장문 뒤 생성 검사.
- `topology.json`: 코어·SMT·CCD 구성.
- `<arm>.json`: 요약, 요청별 결과, 자원 통계. `<arm>-requests.json`, `-startup.json`, `-config.json`, `-telemetry.jsonl/.csv`, `.log`는 각각 요청 원본, 시작 상태, 설정, 1초 간격 telemetry, 서버 로그다.
- `context262-baseline-ram41-*`: 262K 검증 결과. `-prompt-32000.txt`, `-prompt-260000.txt`가 실제 입력이다.
- `production-snapshot.json`, `production-before262.json`: 실험 기준이 된 운영 설정과 262K 적용 직전 128K 백업.

1MB가 넘는 원본 파일은 저장소에 넣지 않았다. 두 스크립트는 Windows 쪽 `quality_tune.py`(프롬프트·정답 문제 정의)를 import하는데 그 파일도 여기 없어서 이 폴더만으로는 다시 돌릴 수 없다. `<arm>-requests.json`에는 응답만 있고 대표 작업 프롬프트 원문은 남아 있지 않다. 장시간 부하, 다른 프로그램을 같이 돌리는 상황, 524K는 확인하지 않았다.
