# 로컬 LLM 벤치마크 기록

집에 있는 두 대의 머신에서 로컬 모델을 돌리며 남긴 실험 기록이다.

- RTX 4090 24GB, Ryzen 9 7950X3D, RAM 64GB (Windows, Strata 엔진)
- MacBook M5 Pro 64GB (macOS)

폴더 하나가 실험 하나다. 폴더마다 `README.md`나 `RESULTS.md`에 무엇을 왜 쟀는지와 결과를 적었고, 나머지는 측정 스크립트와 원본 데이터다.

## RTX 4090 · Strata NVFP4 튜닝 (2026-11)

- [작업 로그](nvfp4-tuning-notes.md) - 튜닝 전체 과정을 시간순으로 적은 로그. 아래 실험들의 배경이다.
- [Strata CPU 배치 비교와 262K context 검증](strata-affinity-20261103-200717-clean/)
- [코딩 전문가 배치 비교](coding-experts-20261104/)
- [Android·다언어 개발 전문가 배치](android-dev-experts-20261104/)
- [비동기 전문가 교체 품질 확인](async-quality-20261104/)
- [추론 엔진 아이디어 검토](engine-review-20261104/)
- [Swift IQ3_S 전환 smoke](iq3-switch-20261104/)

## M5 Pro · 에이전트 하네스별 모델 비교 (2026-11 ~ 12)

- [Flash Next·Phai·ToolSpace·Inkling 다섯 구성 비교](m5-q8-model-comparison-20261120/) - 사내 과제는 점수만 공개
- [Bonsai 2.5 27B와 Inkling 2 Mini 도구 사용 비교](bonsai-inkling-agent/)
- [Inkling 2 Mini pi-adapted와 순정 비교 (pi / OMP)](inkling-pi-adapted-20261202/)
- [Qwen4-35B-A3B와 Inkling 2 Mini 비교 (pi / OMP)](qwen4-35b-a3b-20261204/)
- [M5 Pro 전문가 배치 답변](m5-expert-placement-reply.md)

## 저장소에 넣지 않은 것

- 1MB가 넘는 원본 파일(요청 덤프, 에이전트 이벤트 로그 일부, `.bin` 프로파일)은 용량 때문에 뺐다. 결과 문서에서 이런 파일을 가리키는 링크는 열리지 않을 수 있다.
- 주간보고 과제의 입력 데이터와 실행 기록도 뺐다. 결과 문서에는 개인 주간보고 점수만 남아 있다.
- 호스트 이름, IP, 사용자 경로는 `m5pro.example.ts.net`, `/Users/me` 같은 자리표시자로 바꿨다.
