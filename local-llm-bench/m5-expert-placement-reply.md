# M5 Pro 64GB: Strata 전문가 배치 실험 인수인계

## 결론

Windows에서 만든 `.bin`은 모델 가중치가 아니라 **Strata 전용 전문가 상주 우선순위 파일**이다. Splash 1.5.0이나 Kapitsa 0.2.26에 그대로 넣는 방법은 확인되지 않았다. 옮길 대상은 파일 자체보다 **실제 개발 작업의 라우팅을 측정해 자주 호출되는 전문가의 SSD 접근을 줄이는 방식**이다.

- **Splash 1.5.0 + Coder IQ1_M:** Coder의 축소된 전문가 수와 IQ1_M 로딩, SSD 전문가 스트리밍은 문서상 지원된다. 기존 ARC 캐시부터 측정하는 것이 최소 경로다. 외부 순위 파일로 초기 상주 배치를 지정하려면 엔진을 고쳐야 한다.
- **Kapitsa 0.2.26 + Flash-Next Sushi EXL3 2bpw:** EXL3 모델 로딩은 지원되지만, 확인한 전문가 스트리밍 경로는 Q2_0 전용이다. `NI_EXPERT_STORE`로 Sushi EXL3 전문가 배치를 조절할 수 있다고 주장할 근거가 없다.
- 이 답변은 저장된 Windows 실측과 고정 버전 소스·문서를 조사한 결과다. M5 실측이 아니고, Mac 설정·모델·실행 상태는 바꾸지 않았다.

## 1. `.bin`이 바꾸는 것

실측 대상은 Windows Ryzen 9 7950X3D, RTX 4090 24GB, RAM 64GB, Strata engine 0.1.56의 `qwen3.8-flash-next-nvfp4-gptq`다.

파일: `results/android-dev-experts-20261104/android-dev-profile.bin`

- 형식: `STRP`, version 1, 48개 layer × 512개 expert.
- 내용: 우선순위순 `(layer, expert)` 쌍과 역방향 slot 표. 총 24,576쌍, 196,632 bytes.
- SHA-256: `a552555099dcf9a769a766bb171d57d813b7baf693fa02f417bfe6ff229ba595`.
- 전문가 행렬·router 가중치·tokenizer·양자화는 건드리지 않는다. 학습이나 fine-tuning이 아니라 호출 빈도에 따른 배치다.
- 운영에서 바뀌는 것은 JSON의 `args` 안 `--expert-profile` 경로 하나다. 운영 파일은 `C:\Users\me\Workspace\Strata\data\expert-profile-android-dev-20261104.bin`이다.

`make_profile.py`의 header, pair 목록, 역방향 표를 확인했다. 저장된 바이너리에서 전체 쌍 보존·중복 없음·역방향 표 일치·SHA-256 일치를 직접 검증했다.

**Coder에는 이 파일을 복사하면 안 된다.** Coder는 layer당 전문가가 256개인 별도 pruning 모델이다. 원본의 512개 expert ID가 Coder의 ID와 같다고 가정할 수 없다. Sushi도 같은 계열 이름이라는 것만으로는 ID·가중치 대응과 최적 순위를 보장할 수 없다.

## 2. 배치 알고리즘과 엔진 요구사항

### 이번 실험의 알고리즘

1. Android OS 10개, Kotlin 6개, Java 6개, Rust 4개, 기타 6개, 총 32개 작업을 실행했다. 요청 순서는 고정 난수로 섞었다.
2. Strata `--dump-routing`의 `(layer, k, expert IDs, routing weights)` 기록에서 `(layer, expert)` 호출 횟수를 집계했다. 이번 순위는 routing weight의 합이 아니라 **호출 횟수** 기준이다.
3. `rank_profile(base_pairs, training_counts, reorder=True)`로 호출 횟수 내림차순 정렬했다. 동률은 `(layer, expert)` 순이다. 관측된 23,609쌍 뒤에 관측되지 않은 기존 967쌍을 붙였다.
4. 전체 24,576쌍을 보존한 순위를 고정했다. 언어 비교용 probe와 성능 평가 요청은 이 순위를 만들 때 넣지 않았다.
5. 엔진은 순위와 실제 cache 용량을 보고 GPU 상주 전문가를 고른다. GPU에 없는 전문가의 RAM 상주에도 순위를 쓰고, 나머지는 파일에서 읽는다. 런타임 적응형 교체와 prefill 차용이 있으므로 실행 내내 고정된 삼분할이라고 단정하지는 않는다.

기존 base 목록을 먼저 붙이는 기본 동작은 쓰지 않았다. base가 이미 모든 쌍을 담고 있어서 뒤에 학습 결과를 붙여도 순위가 바뀌지 않는다.

소스 근거:
- `results/android-dev-experts-20261104/android_experiment.py:145-199`: 수집, 순위 생성, 별도 probe, 평가 순서.
- `results/android-dev-experts-20261104/make_profile.py:61-97`: 파일 형식과 정렬.
- `results/android-dev-experts-20261104/generate.cpp:7998-8045`: 순위 기반 GPU cache 채움.
- 같은 파일 `9892-9905`: RAM complement에 전체 순위를 넘긴다.

### 다른 엔진에 필요한 기능

- layer/expert ID별 호출 관측과 모델별 ID 대응 확인.
- 실제 weight를 읽는 expert-slot 간접 참조와 cache miss 시 원본 expert 로딩.
- 메모리 한도 안에서 외부 순위로 초기 상주 전문가를 선택하는 기능.
- 전문가를 누락하지 않는 교체 정책과 hit/miss·SSD 읽기량 계측.
- 변경 전후의 같은 작업·길이·온도·context·draft 설정 비교 및 복원 경로.

Mac은 통합 메모리라서 Windows의 별도 VRAM/RAM/PCIe 구조를 그대로 옮기는 작업이 아니다. 핵심은 **통합 메모리 상주 대 SSD 읽기** 비교다. 전문가가 이미 모두 상주하고 있으면 이 방법으로 없앨 expert SSD miss가 없다. PLE n-gram table이나 KV의 SSD 읽기는 별도 병목이다.

## 3. 전체 전문가 보존과 출력 동등성

**보존 확인:** 순위 파일에 원본 전문가 24,576쌍이 모두 들어 있다. 가중치를 바꾸거나 전문가를 pruning하지 않았다. `STRATA_ROUTE_TAIL_SKIP=0`을 유지했다.

**동등성은 별개다:** 가중치가 같고 전문가를 전부 보존했다고 bit-identical 출력이 증명되지는 않는다. 배치가 CPU/GPU 실행 경로나 부동소수점 계산에 영향을 줄 수 있고, 온도 0이라도 실행 경로가 다르면 같은 출력이 나온다는 보장이 없다.

저장된 속도 평가에서 기존 배치 첫 회차와 Android 배치의 출력 문자열은 같은 12개 요청 중 **3개만 완전히 일치**했다. 그런데 설정이 같은 기존 전·후 대조군도 **4/12만 일치**했다. 요청의 작업·반복 번호 대응을 확인하고 비교한 결과다. 그러니 출력 차이를 배치 변경의 효과로 단정할 수 없고, 재시작·실행 상태 같은 영향도 분리하지 못했다. 이 결과로는 출력 불변도, 배치에 의한 출력 변화도 증명되지 않는다. 이번 실험에서 통과한 것은 각 설정의 제한된 정답 검사 14/14다. 생성 코드를 빌드·실행해 본 검증은 아니다.

언어 영향은 따로 24개 probe로 측정했다. 같은 영어 지시로 LRU와 frame parser 작업을 Kotlin·Java·Rust·Python·TypeScript·C++로 각각 2회 실행했다.

- 같은 작업·같은 언어 반복의 호출빈도 cosine 평균: 0.9907.
- 같은 작업·다른 언어: 0.9003.
- 같은 언어·다른 작업: 0.7004.
- 같은 작업에서 Kotlin/Java: 0.9682.

이 표본에서는 언어도 라우팅에 영향을 주지만 작업 종류 차이가 더 컸다. 언어별 전용 전문가가 따로 고정돼 있다는 뜻은 아니다. trace에는 prompt 처리와 speculative 검증 호출이 섞여 있을 수 있으니 최종 출력 토큰만의 라우팅 분포로 읽으면 안 된다.

## 4. Windows 실측 조건과 결과

조건: context 262,144, resident budget 41GiB, VRAM reserve 2,048MiB, MTP spec 6/min-p 0.7, parallel 1, tail skip 0. 같은 NVFP4 모델을 유지하고 프로파일만 바꿔 비교했다.

순서: 기존 전 → 이전 혼합코딩 → Android 개발배치 → 기존 후. 설정마다 warmup 1회, 별도 개발 6종 × 2회, 정답 검사 14회. 속도 요청은 temperature 0, thinking off, 모두 384토큰/length 종료다. 정답 검사는 thinking on으로 돌렸다. 설정마다 요청 수 27개가 일치하고 telemetry 오류가 0인 것을 확인했다.

End-to-end는 **완료 토큰 수 ÷ Windows localhost HTTP 요청 소요시간**이다. 아래 값은 요청별 속도의 산술평균이다. decode는 서버 timing 값이라 end-to-end와 다르다. 디스크·GPU 전력·CPU는 속도 구간에서 1초 간격으로 뽑은 시스템 표본이고, expert 파일만의 I/O를 잰 것은 아니다.

| 배치 | End-to-end tok/s | Decode tok/s | 디스크 읽기 MB/s* | GPU W | CPU % | 최소 RAM 여유 GiB |
|---|---:|---:|---:|---:|---:|---:|
| 기존 전 | 40.01 | 44.27 | 1027.14 | 143.83 | 50.64 | 5.29 |
| 이전 혼합코딩 | 60.84 | 67.26 | 267.14 | 165.26 | 50.85 | 5.38 |
| Android 개발배치 | 63.25 | 69.60 | 184.30 | 170.51 | 51.07 | 5.55 |
| 기존 후 | 40.39 | 44.81 | 981.60 | 143.78 | 50.73 | 5.56 |

\* telemetry의 `disk_read_mb` 필드 이름을 그대로 썼다. CPU 전력 센서가 없어 값은 null이다.

기존 전후 24개 요청 합산 평균 40.20094 tok/s 대비 **57.327% 개선**, 이전 혼합코딩 대비 **3.959% 개선**이다. SSD 읽기가 줄면서 속도가 올랐지만 전체 개선분을 특정 원인 하나의 효과로 분리한 실험은 아니다. GPU 평균 전력은 늘었고, 총 시스템 에너지 효율이 나아졌는지는 검증하지 않았다.

이번에 재개하면서 저장된 결과의 48개 속도 요청 길이, 정답 56/56, 요청 수, telemetry 오류, 프로파일 구조·해시를 assert로 확인했다. 이미 끝난 추론 실험은 다시 돌리지 않았다. 이전 운영 smoke는 Android/언어 6/6, Mac 터널 `ANDROID_DEV_TUNNEL_OK`/stop 성공으로 저장돼 있다.

자료: `results/android-dev-experts-20261104/`의 `comparison.json`, `*-requests.json`, `*-quality.json`, `*-telemetry.csv`, `routing-requests.json`, `language-analysis.json`, `profile.json`, `promoted.json`, `tunnel-smoke.json`.

## 5. Splash·Kapitsa 적용 범위

| 항목 | Splash 1.5.0 + Coder IQ1_M | Kapitsa 0.2.26 + Sushi EXL3 2bpw |
|---|---|---|
| 해당 모델/양자화 로딩 | Coder 256 expert와 IQ1_M 지원이 문서에 명시됨 | EXL3/MCG 지원, Sushi 2bpw 측정이 문서에 명시됨 |
| 전문가 SSD 스트리밍 | `--expert-memory`와 `ExpertStore` 지원 | 확인한 경로는 Q2_0에만 활성화됨. EXL3는 해당하지 않음 |
| 기본 배치 정책 | ARC 교체, decode 재사용 우선, 다음 layer prefetch | Q2_0 store는 ARC·prefetch. Sushi EXL3에 이를 적용한다고 볼 수 없음 |
| Strata `.bin` 직접 사용 | 공개 옵션과 확인한 store interface에 importer 없음 | 공개 옵션과 확인한 store interface에 importer 없음 |
| 이번 방법을 적용하려면 | Coder 자체 호출을 재측정하고 외부 순위 기반 cache 초기화 기능 구현 필요 | 먼저 EXL3용 streaming/slot 경로 구현 필요. 이미 전부 상주하면 이 최적화의 직접 대상이 아님 |

### Splash 근거

`docs/models.md`는 Coder의 512→256 expert 모델을 명시적으로 허용하고 IQ1_M을 지원 형식으로 열거한다. `--expert-memory`는 cache **크기**이지 외부 ranking 파일 옵션이 아니다.

`runtime/model/ExpertStore.hpp`의 `ExpertStoreOptions`는 `memoryBytes`, `readers`, `bufferBytes`이고 외부 expert rank 입력이 없다. 실제 캐시는 ARC로 슬롯을 교체하고, stream 여부와 관계없이 slot table을 거쳐 같은 expert kernel을 실행한다. `/status.streamed_experts`로 hit rate, read bytes, host-step 시간을 볼 수 있다. 배치 실험의 기반으로는 적합한 설계지만 **이번 Strata 프로파일을 적용한 상태와 같지는 않다**.

### Kapitsa 근거

`src/model/qwen4_exp.cpp:278-284`의 조건은 다음과 같다.

```cpp
q20_pack_ = q20_experts_in(root);
stream_ = q20_pack_ && !(es && (!strcmp(es, "off") || !strcmp(es, "0")));
```

`init_store()`는 `stream_`일 때만 호출된다. 그러니 EXL3 로딩 지원과 `NI_EXPERT_STORE` 기반 스트리밍 지원을 혼동하면 안 된다. PLE table 스트리밍도 expert 스트리밍과는 다르다.

Kapitsa 문서는 Sushi 2bpw의 모델 weights를 MTP 포함 약 36.7GB, 별도 n-gram table을 약 32GB로 설명한다. 이 파일 크기를 전부 동시에 상주하는 RAM으로 더하면 안 된다. M5 Pro 64GB에서 실제 context·KV·다른 앱까지 포함해 들어가는지는 `kapitsa doctor`와 실측으로 확인해야 한다. M5 Max 수치를 M5 Pro 속도로 인용하지 않는다.

### 다음 M5 실험의 최소 경로

1. 현재 모델의 expert 상주 여부와 expert read bytes부터 확인한다. 전부 상주한다면 순위 이식은 하지 않는다.
2. Splash Coder가 streaming 중이면 기존 ARC의 cold/warm 개발 작업을 같은 context·출력 길이로 비교한다. Windows의 57%를 기대치로 삼지 않는다.
3. 유의미한 expert SSD miss가 남을 때만 Coder 자체 trace 수집과 외부 ranking 초기화 설계로 넘어간다. Coder pruning 이전 expert ID는 재사용하지 않는다.

### 고정 버전 출처

- [Splash 1.5.0 모델 형식·Coder 지원](https://github.com/incoai/splash/blob/1.5.0/docs/models.md#gguf-targets)
- [Splash 1.5.0 streamed experts·상태 지표](https://github.com/incoai/splash/blob/1.5.0/docs/server.md#streamed-experts)
- [Splash 1.5.0 ExpertStore interface](https://github.com/incoai/splash/blob/1.5.0/runtime/model/ExpertStore.hpp)
- [Kapitsa 0.2.26 Sushi·메모리·expert store 문서](https://github.com/nace-ai/kapitsa/blob/v0.2.26/docs/usage.md)
- [Kapitsa 0.2.26 stream 조건과 EXL3 경로](https://github.com/nace-ai/kapitsa/blob/v0.2.26/src/model/qwen4_exp.cpp#L278-L284)
- [Kapitsa 0.2.26 Q2_0 ExpertStore](https://github.com/nace-ai/kapitsa/blob/v0.2.26/src/model/expert_store.h)

미검증: M5 실행 성능, 모델 간 expert-ID 대응, 외부 ranking 구현, 장문·영상·일반 품질과 생성 코드 실행. 이번 조사에서 Windows/Mac 운영 설정은 더 바꾸지 않았다.
