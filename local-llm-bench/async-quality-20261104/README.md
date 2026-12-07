# 비동기 전문가 교체 품질 확인 (2026-11-04)

[engine-review-20261104](../engine-review-20261104/)에서 Strata의 `--adapt-async 1`이 짧은 요청 속도를 +16.42% 올렸다. 그런데 출력 문장이 기준선과 거의 달라서, 정답률이 떨어지지 않았는지 따로 확인한 실험이다.

Windows 머신(RTX 4090, Strata, NVFP4, Android 프로파일, 262144 context)에서 기존 설정 → 비동기 설정 → 기존 설정 순서로 같은 12문제를 풀게 했다. temperature 0, thinking은 껐다.

| 검사 | 기존 전 | 비동기 | 기존 후 |
|---|---:|---:|---:|
| Python 코드 경계값·난수 실행 검사 | 136/137 | 136/137 | 136/137 |
| Android/Kotlin/Java 판단 문제 | 3/6 | 3/6 | 3/6 |
| 장문 정보 조회 | 2/2 | 2/2 | 2/2 |

세 설정이 틀린 항목까지 똑같아서 비동기 설정 때문에 더 나빠진 부분은 보지 못했다. 표본이 작아서 일반 품질이 같다는 증명은 아니다. 문제를 더 분명하게 고쳐 쓴 명확화 검사는 `clarified/`에 있다. 자세한 내용은 [quality-report.md](quality-report.md)에 있다.

보고서를 쓸 때는 운영을 기존 설정으로 되돌려 둔 상태였다. 그 뒤 사용자 승인을 받아 운영에 `--adapt-async 1`을 넣었고, thinking을 켠 상태로 정답 2문제 smoke를 통과했다(`apply_async.py`, `async-applied.json`, `async-thinking-smoke.json`). 적용 후 Mac 터널에서 thinking-on 스트리밍 속도도 쟀다. 첫 reasoning 토큰 평균 1.50초, 본문 첫 토큰 13.78초, 서버 decode 49.13 tok/s다(`final-stream-summary.json`). thinking-on에서도 +16.42%가 나오는지는 재지 않았다.

## 파일

- `quality_run.py`, `check_code.py`: 실행기와 생성 코드 채점기
- `cases.json`, `hidden-tests.json`: 문제와 모델에 보내지 않은 채점 입력
- `comparison.json`, `quality-scores.json`, `verification-summary.json`: 설정별 결과와 요약
- `baseline-*`, `async-*`: 설정별 설정·시작 상태·응답·로그
- `measure_stream.py`, `final-stream-*.json`, `first-delta-probe.json`, `omp-effort-compatibility.json`: 적용 후 스트리밍 시간과 reasoning_effort 수용 확인

1MB가 넘는 원본 파일은 저장소에 넣지 않았다.
