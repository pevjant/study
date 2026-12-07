# 비동기 전문가 교체 품질 확인

## 결론

이 작은 표본에서는 `--adapt-async 1` 때문에 정답률이 더 떨어지는 현상을 보지 못했다. 기존 설정과 비동기 설정이 틀린 항목이 똑같다. 그렇다고 일반 품질이 같다거나 실제 Android 개발에서 정확하다는 게 증명된 건 아니다. 운영은 기존 설정으로 되돌렸고 상시 적용하지 않았다.

## 본 비교

기존 설정 → 비동기 임시 설정 → 기존 설정 순서로 같은 12문제를 각각 풀게 했다. temperature 0, thinking=false다. NVFP4·Android 프로파일·262144 context·INT8 KV·resident 41GiB·PCIe 0.20·tail skip 0은 그대로 뒀다. 출력 예산은 코드 4096, 나머지 512토큰이고 모든 응답이 stop으로 정상 종료했다. 채점할 때는 모델이 실제로 생성한 코드만 읽어서 제한된 Python 부분집합에서 실행했다.

| 검사 | 기존 전 | 비동기 | 기존 후 |
|---|---:|---:|---:|
| Python 코드 경계값·난수 실행 검사 | 136/137 | 136/137 | 136/137 |
| Android/Kotlin/Java 판단 문제 | 3/6 | 3/6 | 3/6 |
| 장문 정보 조회 | 2/2 | 2/2 | 2/2 |

코드 문제는 4종이다. 구간 병합, LRU, 중복 간선·사이클이 있는 최소 사전순 위상정렬, lower_bound. 4개 중 3개는 완전히 통과했고, 실패는 모든 설정에서 똑같이 나온 구간 병합 경계값 1개다. 구간 병합은 입력을 건드리지 않는지도 봤다. 정답 오라클로 위상정렬은 작은 그래프의 순열 전수 검사, lower_bound는 bisect, LRU는 OrderedDict를 썼다. 난수 seed는 고정했고 hidden-tests는 모델에 보내지 않았다.

장문 입력은 실제로 36,934토큰과 147,526토큰이다. 입력마다 4개 위치에 넣은 난수 값을 전부 찾아냈다. 합성 정보 조회 검사일 뿐이라 실제 장문 코드 추론이나 262K context를 꽉 채운 검사는 아니다.

## 공통 오류와 명확화 검사

- 원래 구간 문제에서 `[1,1]`, `[2,2]`를 `[1,2]`로 합쳤다. 정수점 집합으로 읽었을 가능성을 지우려고 실수 구간이고 양의 간격은 보존한다는 조건과 예제를 추가했더니 세 설정 모두 34/34를 통과했다. 예제를 준 뒤에 한 후속 검사라서 원래 점수를 덮어쓰지 않았다.
- 원래 cold Flow 문제에서는 counter 1이라고 답했다. 동시 실행으로 읽힐 여지를 없애고 같은 coroutine에서 두 번 순차 수집한다고 써 주자 세 설정 모두 counter 2라고 답했다. 다만 후속 응답에 전부 JSON 코드펜스가 붙어서 순수 JSON으로 답하라는 형식 지시는 못 지켰다. 의미 채점할 때만 펜스를 떼어냈다.
- `repeatOnLifecycle(STARTED)` 문제의 정답은 시작 2회·취소 2회인데 모두 시작 3회·취소 2회라고 답했다. RESUMED는 이미 STARTED 이상이라 따로 재시작하는 조건이 아니다.
- `remember(key)`가 초기 A 뒤에 A,B,B,A로 재구성되는 문제는 초기화 3회가 정답인데 모두 2회라고 답했다. A로 돌아갈 때도 직전 B와 key가 달라서 다시 계산한다.

마지막 두 항목은 [repeatOnLifecycle 공식 API](https://developer.android.com/reference/androidx/lifecycle/RepeatOnLifecycleKt)와 [remember key 변경 규칙](https://developer.android.com/develop/ui/compose/state#retrigger-remember-calculations-when-keys-change)에 맞춰 봤다. Flow가 수집마다 따로 실행된다는 점은 [Kotlin 공식 문서](https://kotlinlang.org/docs/coroutines-flow.html#cold-flows)로 확인했다. 이 예제를 Android 기기나 Compose 런타임에서 돌려 본 건 아니다.

## 증거와 복원

- 본 실험 36응답, 명확화 6응답이고 설정별 요청 수가 본 실험 12/명확화 2로 맞아서 외부 요청이 섞이지 않았다.
- 코드 실행 검사 411개 중 408개를 통과했고 명확화 코드 검사 102개는 모두 통과했다. 같은 생성물을 여러 입력으로 돌린 검사라서 독립된 문제 513개로 보면 안 된다.
- 원본 응답과 실패 입력은 `comparison.json`, `quality-scores.json`, `hidden-tests.json`, `clarified/quality-scores.json`에 남겨 뒀다.
- 두 실행의 `completed.json`에서 운영 JSON SHA-256 `c0d608dd08c3082f188a172fdc79be12a46549224caa8b4adad7884af4f4ffe6`, 프로파일 SHA-256 `a552555099dcf9a769a766bb171d57d813b7baf693fa02f417bfe6ff229ba595`가 같다. `promoted=false`다.
- 마지막 `clarified/restore-smoke.json`은 `ASYNC_QUALITY_RESTORED`/stop이다.
- checker는 검사 전에 소스를 읽어서 import/IO/reflection이 있으면 거부한다. CPU 3초, 외부 프로세스 벽시계 8초로 제한했다. macOS가 RLIMIT_DATA 설정을 거부해서 메모리 상한은 걸지 못했다. 이번 코드는 작은 입력 크기에 비례하는 만큼만 할당한다.

## 적용 판단과 미검증

이번 비교로 내린 판정은 추가 회귀를 못 봤다는 것까지다. 품질 검사를 전부 통과했다는 뜻은 아니다. 앞 실험에서 짧은 요청 속도가 +16.42% 나온 것과 같이 보면 비동기 설정은 조건부 적용 후보다. 지금은 사용자가 요청한 품질 확인만 했고 상시 적용은 하지 않았다.

thinking 활성화, 실제 Kotlin/Java 컴파일, Android 앱·도구 호출·기기 실행, 장문 코드 수정, 262K 전체 입력, 장시간 안정성, 통계적 동등성은 검증하지 않았다. 새 독립 리뷰 에이전트도 쓰지 않았다.
