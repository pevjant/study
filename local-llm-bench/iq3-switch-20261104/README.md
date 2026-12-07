# Swift IQ3_S 전환 smoke (2026-11-04)

RTX 4090 24GB Windows 머신의 Strata 운영 모델을 NVFP4에서 `Swift-Qwen3.8-Flash-Next-GSQ-RCO-abliterated-IQ3_S`로 바꾸고 제대로 뜨는지 확인한 기록이다. 벤치마크라기보다 전환 직후의 짧은 smoke 몇 개다. 모델 ID는 `qwen3.8-flash-next-iq3_s-abliterated`다.

## 어떻게 바꿨나

처음에는 예전 IQ3 설정을 재사용했다. 그런데 엔진이 0.1.55로 떠서 그 시도는 버렸다. 두 번째는 운영 `strata-nvfp4.json`을 그대로 복제해 `strata-iq3_s-latest.json`을 만들고 가중치·토크나이저·MTP 경로만 IQ3로 바꿨다. NVFP4 전용 옵션인 `--native-dense-gguf`와 `--embd-gguf`는 뺐다. 나머지는 운영과 같다.

- 엔진 `engine-0.1.56`, context 262144, KV int8
- 전문가 프로파일 `expert-profile-android-dev-20261104.bin`(NVFP4에서 학습한 것)
- `--resident-budget-gib 41`, `--vram-reserve-mib 2048`, `--pool-tasks 48`, `--pcie-frac 0.20`, `--spec 6`, `--spec-min-p 0.7`, `--adapt-async 1`

전문가 프로파일은 48레이어×512전문가=24,576쌍이고 IQ3 팩도 레이어당 512전문가라 번호 공간은 같다. 그래서 재사용 자체는 된다. 하지만 abliterated 변형의 라우팅 빈도가 NVFP4와 같다는 보장은 없어서 이 배치가 IQ3에 최적이라고 볼 근거는 없다. `--spec 6`으로 줬는데 telemetry는 `spec 12`·`mtp_max 6`으로 보고했다. 0.1.56의 보고 방식 차이로 보이지만 확인하지 못했다.

## 결과

Mac에서 MagicDNS의 `/v1/chat/completions`로 보낸 단일 요청들이다.

| 파일 | 입력 | 출력 토큰 | prefill tok/s | decode tok/s | draft 채택 | 벽시계 |
|---|---|---|---|---|---|---|
| `smoke.json`(구설정) | 17×23 계산, 54토큰 | 63 | 46.5 | 60.4 | 48/48 | 2.35초 |
| `smoke-latest.json` | 17×23 계산, 54토큰 | 63 | 68.3 | 72.2 | 52/57 | 1.73초 |
| `smoke-real-text.json` | 실제 소스 200KB, 48,654토큰 | 256 | 1241.5 | 88.1 | 181/237 | 42.3초 |

두 계산 smoke는 모두 `391`을 정답으로 내고 stop으로 끝났다. 실제 소스 요청은 출력 256토큰을 reasoning에서 다 써 버려 `finish_reason=length`, 본문은 null이었다. 그래서 장문 답의 품질은 이 파일로 판단할 수 없다.

같은 때 반복 합성 입력 45,839토큰으로도 쟀는데 prefill 2,917 tok/s, decode 85.7 tok/s가 나왔다. 응답 파일은 이 폴더에 없고 수치는 `../nvfp4-tuning-notes.md`에만 남아 있다. 반복 입력은 라우팅이 몰리는 최선 조건이라 실제 소스보다 prefill이 약 2.35배 높게 나온다.

## 정리

IQ3_S는 최신 설정으로 로드되고 짧은 요청과 48,654토큰 입력을 처리했다. 여기까지가 확인한 범위다. 모두 단일 요청이라 운영 평균이 아니다. NVFP4와 비교해 어느 쪽이 빠른지, 장문·도구 호출·이미지 품질이 어떤지는 재지 않았다. IQ3의 전문가 I/O나 RAM 병목도 보지 않았다.

재시작할 때는 `restart_strata.ps1`에 `-Cfg ...\strata-iq3_s-latest.json`을 꼭 넘겨야 한다. 스크립트 기본값이 NVFP4라서 빠뜨리면 NVFP4로 돌아간다. 2026-11-10에는 허용 호스트가 없는 다른 IQ3 config(`strata-iq3_s.json`)로 기동돼 MagicDNS에서 403이 난 적이 있다. 그 경위도 노트에 있다.

## 파일 안내

- `strata-iq3_s-latest.json`: 실제로 쓴 엔진 config.
- `smoke.json`: 구설정(엔진 0.1.55) 시절 계산 smoke.
- `smoke-latest.json`: 최신 설정 계산 smoke.
- `smoke-real-text.json`: 실제 소스 48,654토큰 입력 응답. 본문 없이 reasoning만 들어 있다.
