# RTX 4090 NVFP4 추론 튜닝 작업 로그

## 목표와 범위

Windows Ryzen 9 7950X3D, RTX 4090 24GB, RAM 64GB에서 Qwen3.8-Flash-Next NVFP4 GPTQ 추론을 최적화한다. 가중치 재학습은 범위에 포함하지 않는다. 사용자가 품질 차이를 우려했으므로 계산을 생략해 얻는 속도 개선과 자원 배치 개선을 구분한다.

## 현재 근거

- Strata 0.2.10 소스, 실행 엔진 0.1.56.
- 운영 설정: `C:\Users\me\Workspace\Strata\strata-nvfp4.json`.
- 시작 스크립트: `C:\Users\me\restart_strata.ps1`. Python 서버를 직접 시작하며 tail skip 7 강제 wrapper는 제거했다.
- `serve/server.py:4054-4067`의 공식 env 전달 경로를 사용한다. 운영 JSON에 `STRATA_ROUTE_TAIL_SKIP=0`을 명시했다.
- `docs/NVFP4.md:245-262`의 RTX 3060·0.1.44 시기 teacher-forced 4,995 위치 측정에서 Q8_0 대비 토큰 일치율은 기본 NVFP4 91.79%, tail skip 7은 88.59%이다. 사용자 작업 정답률이나 현재 GPU의 측정값은 아니다.
- 최종 설정: context 262144, maxTokens 8192, resident RAM 41GiB, VRAM reserve 2048MiB, MTP spec 6/min-p 0.7, 자동 prefill, parallel 1. 기본 물리 코어 worker 2,4,…,30(15개), host 0, pool tasks 48, PCIe share 0.20이다. 운영 서버와 Mac OMP를 모두 262K로 맞췄다.

## 진행 상태

- tail7/safe40 비교 완료: 짧은 정답 문제는 7/8 대 6/8, end-to-end 중앙값은 40.61 대 29.49 tok/s이다. 이 작은 표본으로 품질 우열을 판단하지 않는다. 둘 다 계산 문제를 틀렸고 safe40은 Python alias 문제도 틀렸다.
- 긴 입력 5,324-token 레코드 검색은 둘 다 정확했다. 최초 채점기가 checksum 문자열을 숫자와 다르다고 판정했으나 질문에 숫자 타입을 요구하지 않았으므로 정정했다. 원문 출력은 보존하며 문자열/숫자를 모두 인정하는 채점 경계 검사를 통과했다.
- 품질 확인: 정답이 있는 8문제와 긴 입력의 레코드 검색 1문제. temperature 0, thinking off. 결과는 일반 품질 동등성을 증명하지 않는다.
- 성능 확인: 한국어 설명, Python 코드, 영문 설계 각 384-token을 2회 생성. 워밍업 제외, 로컬 HTTP 벽시계와 엔진 decode를 별도로 측정한다.
- 요청 수 변화로 외부 요청 혼입을 확인한다. RAM 여유, 시스템 CPU 사용률, GPU 사용률도 샘플링한다.
- tail skip 0에서 CPU workers 8, PCIe share 0.4 및 0.1, prefill 2048, RAM 32/40/41/42/44GiB를 비교했다. RAM 41GiB는 36.84 tok/s·최소 RAM 여유 4.23GiB였다. pool tasks 192는 37.46 tok/s이나 decode 개선이 없어 기본값을 유지했다.
- 원본 설정과 각 결과는 `C:\Users\me\nvfp4-quality-results`에 보존한다.
- 자원 후보 4종에서 뚜렷한 속도 개선은 없었다. RAM 42GiB도 실제 약 36.3GiB로 제한되었다. 로그에 Windows 커밋 한도 제한이 명시되었고 추론 중 여유는 0.25~0.96GiB까지 내려갔다.
- prefill 2048은 5,324-token 입력 처리를 약 7초에서 15.8초로 늦췄다. RAM 32GiB는 25.24 tok/s, 최소 RAM 여유 9.88GiB·커밋 여유 3.30GiB였다.
- 사용자가 페이지파일 최소 96GiB·최대 128GiB 설정과 이후 즉시 재부팅을 각각 승인했다. `pagefile-before.json`에 원래 시스템 관리 설정을 보존했다.
- 사용자 로그인 및 Tailscale 연결 확인 후 SSH가 복구되었다. 실제 페이지파일 98,304MiB, 설정 최소 98,304MiB·최대 131,072MiB, 전체 커밋 한도 약 159GiB를 확인했다. 이전 연결 장애는 해소되었다.
- 재부팅 후 RAM 40GiB 요청은 실제 37.23GiB 상주·29.97 tok/s였고, 42GiB는 실제 42GiB·38.04 tok/s, 44GiB는 실제 44GiB·40.94 tok/s였다. 최소 물리 RAM 여유가 각각 3.70/3.30/1.31GiB여서 44GiB는 제외했다. 커밋 여유는 모두 64GiB 이상이었다.
- 운영 설정을 RAM 41GiB·tail skip 0으로 반영하고 재시작했다. 최종 반복 벤치는 end-to-end 36.99 tok/s, decode 38.75 tok/s, thinking off 정답 7/8이었다. 계산 문제의 오답은 여전히 남아 있으며 일반 품질 동등성을 주장하지 않는다.
- thinking on은 같은 8문제를 모두 맞혔고 전부 정상 종료했다. 15,884-token 입력의 레코드 검색도 정확했다. 추가 검증 중 최소 물리 RAM 여유 3.71GiB, 커밋 여유 66.77GiB였다.
- Mac OMP 터널 `127.0.0.1:18080/v1`에서 기본 thinking 경로로 `QUALITY_NVFP4_OK`를 정확히 생성했다(37 tokens, stop, 3.36초). 벤치 16건과 추가 검증 9건의 요청 증가량이 일치했다.

## 보존 위치와 남은 범위

- 결과: `C:\Users\me\nvfp4-quality-results\production.json`, `production-validation.json`. 각 후보의 JSON·로그 및 원본 설정도 같은 폴더에 있다.
- 이전 운영 상태 복구에는 `production-before.json`, `restart-before.ps1`, `tail-wrapper-before.cmd` 세 파일을 각각 원래 위치로 복원한 뒤 `restart_strata.ps1`을 실행한다. 이전 상태는 품질 위험이 있는 tail skip 7이므로 속도 때문에 무심코 되돌리지 않는다.
- CPU 배치 비교·262K 실제 입력 검증·운영 반영·Mac 터널 생성 확인까지 완료했다. 이미지, 장시간 부하, 다른 대형 프로그램 동시 사용, 524K 및 코딩 전용 전문가 프로파일은 미검증이다. 최소 RAM 여유는 당시 관측값이지 보장치가 아니다.

## 후속 요청: CPU 배치·262K·모니터 지표 저장

- 사용자가 현재 배치 → 캐시 CCD 전용 → SMT 추가 → 최적 배치의 262K 순서 시험을 승인했다. CPU 사용률 80~90%도 허용하지만 최종 선택 기준은 실제 tok/s와 메모리 안정성이다.
- Windows 토폴로지 API로 확인: L3 96MiB CCD는 논리 CPU 0~15, L3 32MiB CCD는 16~31이다. 물리 코어별 SMT 짝은 (0,1), (2,3), …, (30,31)이다.
- 비교는 host CPU 0 유지, 기본 worker 2,4,…,30 / 캐시 CCD worker 2,4,…,14 / SMT worker 2~31이다. PCIe share 0.20, pool tasks 48을 동일하게 고정한다. 각 시작 로그의 실제 배치와 `/metrics`의 worker 수·context를 검증한다.
- `/metrics.hardware`가 모니터 페이지의 원천이며 GPU 전력 W, CPU/GPU 사용률, RAM/VRAM, 디스크·PCIe 처리량, token 속도를 제공한다. CPU 전력은 이 API에 없다. 1초 간격 JSONL/CSV 및 요청별 타이밍·응답·설정·시작 로그를 저장한다.
- 초기 결과 폴더: `C:\Users\me\strata-affinity-20261103-200717`. 사용자가 중간 영상 재생을 알렸으므로 해당 결과는 공유 부하가 섞였을 수 있는 자료로 분리한다. 무재생 최종 비교는 `C:\Users\me\strata-affinity-20261103-200717-clean`에 저장한다. 로컬 준비 폴더는 `/var/folders/75/5zpgwry5449dsx8gzvt6c67c0000gn/T/strata-affinity-8kl0mjmn`이다.
- 영상 종료 후 무재생 조건에서 `run_experiment.py baseline vcache smt baseline-repeat vcache-repeat` 완료. 각 arm은 warmup 1회, 대표 작업 3종×3회, thinking 정답 2건이다. 각 arm의 요청 수 12건과 정답 2건 통과를 확인했고 기존 운영 설정으로 복원됐다.
- 초기 `baseline.json` 결과가 같은 이름의 입력 백업과 충돌했다. 다음 프로세스의 변경 보호 검사에서 재시작 전 중단됐으며 운영 JSON은 이전 검증본과 동일했다. 입력은 `production-snapshot.json`으로 분리했다. 평균 계산·축약 로그 거부 self-check 통과.
- 무재생 합산 평균 end-to-end: 기본 물리 코어 37.49 tok/s·CPU 54.0%·GPU 153.7W(18회), 캐시 CCD 36.76 tok/s·CPU 28.6%·GPU 152.0W(18회), SMT 34.37 tok/s·CPU 92.7%·GPU 148.4W(9회). 속도 우선으로 기본 물리 코어 배치를 선택한다. CPU 전력은 수집할 수 없다.
- `context_test.py baseline 41` 완료: context 262144, 실제 31,586/259,593-token 입력의 앞·중간·뒤 조회 모두 정답. 259,593-token prefill 152.213초. 후속 259,602-token 문맥에서 384-token 생성 완료(decode 35.7 tok/s, cached 245760). 요청 수 13건 일치.
- 262K 설정의 짧은 대표 작업 9회 평균 end-to-end 33.01 tok/s·decode 34.86 tok/s. 128K의 37.49 tok/s보다 약 12% 낮았다. VRAM 전문가 슬롯은 해당 시작에서 4442→3698이었다. 전체 306개 telemetry 표본에서 오류 0, 최소 물리 RAM 여유 4.80GiB·커밋 여유 63.11GiB였다.
- 사용자가 속도 차이를 확인하고 262K 운영 적용을 선택했다. 운영 JSON을 원본 확인·백업 후 교체했고 실제 context 262144·INT8 KV·arena 41982MiB·기본 물리 코어 worker 15개를 검증했다. 운영 응답 `CONTEXT_262K_OK`와 thinking 계산 정답 `37680`을 확인했다. 최초 원격 명령은 shell quoting 오류로 본문 실행 전에 중단됐고 `shlex.quote`를 적용한 뒤 성공했다.
- 무재생 시험의 원문 JSON·JSONL·CSV·로그·입력·설정은 로컬 `results/strata-affinity-20261103-200717-clean/`에 복사 완료했다.
- Mac OMP `work/models.yml`의 표시명·contextWindow를 262K/262144로 변경했고 maxTokens 8192는 유지했다. `omp models`의 262K/8.2K 표시와 실제 터널 응답 `DEPLOYED_262K_OK`, `finish_reason=stop`을 확인했다. 운영 증거 `deployment262.json`, 터널 증거 `tunnel262-smoke.json`, 직전 128K 백업 `production-before262.json`도 로컬 결과 폴더에 있다.

### 524K 가능성 질문

- 사용자가 5090의 INT8 KV 기반 확장 사례를 언급했다. 현 장비는 4090 24GB이며 운영 설정은 이미 INT8이다. `--kv int8`만으로 추가 절감되는 상황은 아니다.
- 문서의 KV streaming은 RAM에 전체 KV를 두고 일부만 VRAM에 둔다. 문서 수치 13.7KB/token 기준 524,288토큰의 호스트 KV는 약 7GB이다. 기존 최소 RAM 여유 3.7GiB와 별개로 전문가 resident 예산을 재조정해야 할 수 있다.
- 최신 0.2.10 릴리스 및 최근 30개 릴리스 조사에서 사용자가 언급한 정확한 “5090 256K→524K” 문구는 찾지 못했다. 해당 사례의 모델·조건을 확인한 것으로 취급하지 않는다. 공식 DETAILS에는 별도 524288 설정 사례와 262K 초과 YaRN 장문 시험이 있다.
- 262K 실제 입력 검증은 통과했다. 524K 실제 입력·속도·정확도는 미검증이다.

### 개발 중심 전문가 배치

- 개발에 덜 쓰는 전문가를 상주 메모리에서 내려 SSD에 유지하는 방식과, 전문가 자체를 제거하는 모델 변경을 구분해 설명했다. 사용 빈도 기반 배치 학습은 지원되지만 전문가가 분야별로 완전히 분리된 것은 아니다.
- `expert_profile_save`는 학습된 배치를 보존하는 기존 기능이다. 배치 순서만 바꿔서는 RAM이 비지 않으며 KV 공간을 확보하려면 resident 예산도 줄여야 한다. 코딩 전용 프로파일의 성능·정확도는 시험하지 않았고 이번 비교에 새 변수를 섞지 않았다.

### 자정 이후 코딩 전문가 비교 예약

- 사용자 요청: Coder 다운로드는 즉시 시작하되 현재 NVFP4 운영을 유지한다. 실험은 다음 자정 이후에 시작하고 다운로드가 늦어도 NVFP4 코딩 배치를 먼저 시험한다.
- Windows 작업 `Strata-Coder-Download-20261104`가 Running 상태이며 curl에서 첫 shard 2.42GiB 전송을 확인했다. 전체 파일은 58,408,584,928 bytes이다. 설치된 Strata와 같은 HF revision `5348543e0147355ac9cbcb031184a3546350988e`를 고정하고 각 shard의 크기와 SHA-256을 검사한다. 최신 revision은 첫 shard 해시가 달라 사용하지 않았다.
- Windows 작업 `Strata-Coding-Compare-20261104`는 2026-11-04 00:05 KST 일회 실행으로 등록됐다. Interactive 로그온이므로 Windows 로그인 상태를 유지해야 한다. 화면 잠금은 가능하다. WakeToRun은 켰지만 종료·로그아웃 상태의 실행은 보장하지 않는다.
- 비교 순서: NVFP4 기본 프로파일 → 별도 코딩 학습 최소 12회 → 고정한 학습 프로파일 → 기본 프로파일 재측정 → 운영 복원 → Coder 준비 완료 시 비교 → 운영 복원. 프로파일 저장 간격은 정수 1분이다. 파일이 없으면 최대 180초와 진행 중 요청의 제한 시간까지 추가 학습하며 저장·형식 검증에 실패하면 중단하고 복원을 시도한다. NVFP4 측정 중에는 이 작업이 시작한 다운로드 프로세스만 일시 정지하고 finally에서 재개한다.
- 각 평가 arm은 코딩 생성 3종×3회, thinking 정답 검사 8개를 사용한다. CPU/GPU 사용률, GPU 전력, RAM/VRAM, PCIe/디스크, 응답·토큰 수·실제 시간·로그를 JSON/JSONL/CSV로 저장한다. CPU 전력은 지원되지 않는다. 정답 검사는 제한된 smoke이며 생성 코드 자체의 실행·품질을 증명하지 않는다.
- 운영 JSON과 OMP 설정은 변경하지 않는다. arm별 JSON만 별도 생성한다. 재시작 전 idle과 운영 설정 불변을 검사하고 외부 요청 수가 섞이면 비교를 중단한다. 정상 종료와 처리 가능한 예외에서는 원래 운영 JSON으로 복원을 시도한다. 자동 승격은 없다.
- 실행 시작 허용 범위는 00:05~08:00 KST이다. Coder 다운로드가 07:00까지 끝나지 않으면 NVFP4 결과를 보존하고 Coder 시험은 실패 사유를 기록한다. 작업 스케줄러의 강제 종료가 finally를 건너뛰지 않도록 비교 작업의 ExecutionTimeLimit은 `PT0S`로 설정했다. 전원 종료·수동 강제 종료·지속적인 외부 요청에서는 복원을 보장할 수 없다.
- 로컬 준비·증거: `results/coding-experts-20261104/`. 실제 Windows 실행·결과: `C:\Users\me\coding-experts-20261104`. 주요 파일은 `coding_experiment.py`, `production-snapshot.json`, `scheduled-tasks.json`, `preflight.json`, `download.log`, `experiment.log`, `comparison.json`, `completed.json` 또는 `experiment-failed.json`이다.
- 검증 완료: 로컬·Windows self-check(시간 경계, 설정 격리, 프로파일 잘림 거부), Windows read-only preflight(운영 불변·262K 모델 loaded·필수 경로), 작업 등록·실제 다운로드 시작·정확한 다음 실행 시각·강제 제한 해제 readback. 다운로드 완료·SHA-256·학습 프로파일 저장·실제 arm 전환·복원·성능·품질 결과는 예약 실행 전이므로 아직 미검증이다.
- 등록 후 메타데이터 내보내기에서 즉시 실행 다운로드 작업의 NextRunTime=null을 처리하지 못했다. 두 작업은 이미 생성돼 있었으며 재등록 없이 null 처리만 고치고 메타데이터를 다시 저장했다.
- 최종 runner 전송에서 SCP가 30초 제한을 넘겼다. 전송을 한 번 재시도해 성공했고 배포된 Windows runner의 self-check가 다시 통과했다. 스케줄러 등록 스크립트는 보존용이며 같은 이름의 작업이 존재하면 재실행을 거부한다.
- 이후 사용자는 즉시 배치 시작 요청을 “다운로드만 체크”로 제한했다. 로컬 START 변경은 원복했고 원격 비교 작업은 시작하지 않았다. 기존 00:05 예약은 유지했다.
- 다운로드는 첫 shard 완료, 두 번째 약 3.46GiB 기록에서 중단돼 있었다. 작업 종료 코드 `0xC000013A`를 확인했지만 종료 주체는 확인하지 못했다. 사용자의 “재개해” 승인 후 기존 다운로드 작업만 재시작했다. 첫 파일 재검증 이후 curl의 `Resuming transfer from byte position 3751310716` 로그를 확인했다. 전체 다운로드 완료는 아직 미검증이다.
- 이후 사용자가 다운로드 정지를 요청했다. `Stop-ScheduledTask -TaskName Strata-Coder-Download-20261104` 실행 후 작업이 Ready(State 3)이고 curl 프로세스가 없음을 확인했다. 받은 파일은 삭제하지 않았다. 비교 예약과 운영 설정은 변경하지 않았다. 다운로드는 사용자 재승인 없이 재개하지 않는다.
- 게임 중 핑 급등으로 사용자가 속도 제한 재개를 승인했다. `coding_experiment.py`의 기존 curl 명령에 `--limit-rate 2M`만 추가했다. 원격 원본과 변경 전 로컬 내용이 같음을 확인하고 `runner-before-rate-limit.py`로 보존한 뒤 배포했다. 기존 다운로드 작업을 재시작했고 Windows self-check 통과, 실제 curl 명령의 `--limit-rate 2M --continue-at -`, 초기 수신 4MiB·평균 1.32MiB/s·최근 1.54MiB/s를 확인했다. 게임 핑 개선 및 전체 다운로드 완료는 아직 확인하지 않았다. 운영 설정과 00:05 비교 예약은 그대로다.
- 사용자가 다시 즉시 진행을 승인했고 속도 제한 해제를 요청했다. START를 `2026-11-03T23:11:00+09:00`으로 바꾸고 curl의 `--limit-rate 2M`을 제거해 원격에 배포했다. Windows self-check·운영 preflight 통과 후 기존 다운로드/비교 작업을 시작했다. 비교 작업의 자정 trigger만 비활성화해 중복 실행을 막았다.
- `nvfp4-stock-config.json`으로 엔진을 시작한 로그를 확인했다. 다운로드는 첫 shard 재검증 중 동결됐고 자식 curl은 없었다. psutil의 Windows process status는 running으로 표시됐으나 실제 Windows thread의 WaitReason=Suspended를 확인했다. 측정 중 다운로드 간섭을 줄이라는 사용자 요청을 반영한 상태다.
- 비교는 `2026-11-03T23:47:10+09:00`에 끝났다. venv launcher와 실제 Python 자식 프로세스를 중복 worker로 오인한 관찰 명령만 수정했으며 실제 시험은 한 번 실행됐다. Coder 다운로드는 23:44:16에 두 파일의 크기·SHA-256 검증을 마쳤다.
- 각 arm 코딩 3종×3회(384토큰), thinking 정답 8개를 검증했다. end-to-end 산술평균은 기본 NVFP4 44.55 tok/s, 코딩 프로파일 69.84 tok/s, 기본 재측정 45.01 tok/s, Coder IQ1_M 118.15 tok/s다. 기본 18회 평균 44.78 대비 재배치는 55.97% 빨랐다. 각 arm 18요청 일치, 9회 모두 384토큰, 정답 8/8, telemetry 오류 0을 확인했다.
- NVFP4 재배치 때 최소 RAM 여유 7.27GiB·평균 CPU 51.6%·GPU 172.7W·디스크 읽기 204.4MB/s였다. Coder는 최소 RAM 33.09GiB·평균 CPU 52.0%·GPU 217.8W·디스크 읽기 4.1MB/s였다. 기본 NVFP4 디스크 읽기는 966.2/958.4MB/s였다.
- 기존↔재배치 출력 원문 일치는 2/9, 기존↔기존 반복은 6/9였다. 제한된 정답 smoke 통과는 생성 코드 실행·일반 품질 동등성·장문 품질 검증이 아니다.
- 원래 `strata-nvfp4.json`으로 복원했다. completed의 운영 SHA-256은 production-snapshot과 일치했고 final-restored의 모델은 `qwen3.8-flash-next-nvfp4-gptq`, final-smoke는 `NIGHT_RESTORED_OK`/stop이었다. 운영 프로파일·OMP 모델은 자동 교체하지 않았다. 자정 trigger는 비활성화된 상태다.
- 원격 JSON·JSONL·CSV·로그·학습 프로파일을 로컬 `results/coding-experts-20261104/`에 보존했다. 다음 결정은 NVFP4 코딩 프로파일의 운영 채택 또는 Coder 전환 여부이며 별도 승인이 필요하다.

### Android OS·다언어 개발 배치 추가 요청

- 사용자 승인: Android OS 구조, Kotlin, Java를 우선하고 Rust 등 여러 개발 언어를 포함한 전문가 배치를 추가로 진행한다. 언어 선택이 전문가 호출에 주는 영향도 분석한다.
- 현재 운영은 engine 0.1.56·NVFP4·262K·resident 41GiB·tail skip 0이며 idle이다. 이전 다운로드/비교 작업은 Ready 상태다. 운영 JSON을 `results/android-dev-experts-20261104/production-before.json`에 확보했다.
- 기존 `tools/make_profile.py`의 `rank_profile(..., reorder=True)`를 재사용한다. 단순 base append는 기존 프로파일이 모든 전문가를 포함해 순서가 바뀌지 않으므로 사용하지 않는다. 전체 24,576개 (layer, expert) 쌍을 보존하고 가중치는 변경하지 않는다.
- 학습은 Android OS 10·Kotlin 6·Java 6·Rust 4·기타 6, 총 32개 개발 작업이다. `--dump-routing`으로 실제 호출을 수집하고 학습 요청만 후보 프로파일에 반영한다.
- 언어 분석은 같은 LRU/프레임파서 작업을 Kotlin·Java·Rust·Python·TypeScript·C++에 각각 2회 요청한다. 순서는 고정 난수로 섞는다. 이 24개 요청은 학습에서 제외한다. 추적에는 프롬프트와 speculative 검증 호출도 포함될 수 있어 최종 출력 토큰만의 분포라고 주장하지 않는다.
- 속도 비교는 추적을 끈 기존→이전 혼합 코딩→새 개발 배치→기존 재측정 순서다. 별도 개발 6종×2회 384토큰과 기존 8개+추가 Android/언어 6개 정답 검사를 사용한다. 운영 JSON은 시험 중 유지하고 finally에서 복원한다. 평가 후 검증된 프로파일만 안정적인 data 경로에 배치해 적용한다.
- 준비 파일은 `results/android-dev-experts-20261104/corpus.json`, `android_experiment.py`이다. 아직 실행 결과나 운영 승격을 완료로 취급하지 않는다.
- 로컬·Windows self-check에서 잘린 trace 거부, 라우팅 빈도 집계, 전체 전문가 보존을 확인했다. 별도 Windows 폴더 `C:\Users\me\android-dev-experts-20261104`에 배포하고 `android_experiment.py --run`을 독립 프로세스로 시작했다. `bg_23`은 그 프로세스 종료를 Wait-Process로 기다리는 SSH 관찰 작업이며 3500초 관찰 제한은 실험 프로세스를 종료하지 않는다. 결과는 `completed.json` 또는 `failed.json`, `comparison.json`, `routing-requests.json`에 남는다.
- 실험은 06:27:19 KST에 완료됐고 원래 운영으로 복원됐다. 학습 32회와 언어 probe 24회, 각 비교 arm 27회(워밍업 1+속도 12+정답 14)를 확인했다. 학습 중 TypeScript 응답 1개는 197토큰으로 정상 조기 종료했고 나머지 학습 31개 및 probe 24개는 384토큰이었다. 학습 비중은 요청 수 기준이며 호출 수 비중과 동일하지 않다.
- 평균 end-to-end 속도는 기존 전 40.013·후 40.389, 이전 혼합 코딩 60.838, 새 개발 배치 63.247 tok/s였다. 새 배치는 기존 전후 합산 대비 +57.327%, 혼합 코딩 대비 +3.959%였다. 각 arm 속도 12개 모두 384토큰, 정답 14/14, telemetry 오류 0이다. 새 배치 최소 RAM 여유 5.550GiB, 평균 CPU 51.07%·GPU 170.51W·디스크 읽기 184.30MB/s였다.
- 같은 작업·언어 반복의 호출 빈도 cosine은 평균 0.9907, 같은 작업에서 언어가 다른 경우 0.9003이었다. 상위 2000개 전문가 쌍의 겹침은 각각 91.09%·76.15%였다. 같은 언어에서 LRU와 프레임파서 작업을 바꾸면 평균 cosine 0.7004였다. 이번 소규모 표본에서는 언어도 영향을 주지만 작업 종류의 차이가 더 컸다. Kotlin/Java는 0.9682로 많이 겹쳤다.
- 모든 결과 파일은 로컬에 복사됐다. scp `*`에 `__pycache__` 디렉터리가 포함돼 종료 코드 1이었지만 필요한 JSON·trace·프로파일은 전송됐고 trace와 프로파일 SHA-256 일치도 검증했다. 분석은 `language-analysis.json`에 저장했다.
- 새 프로파일은 24,576개 전문가 쌍을 모두 보존한다. `promote_profile.py`를 실행해 안정적 경로 `C:\Users\me\Workspace\Strata\data\expert-profile-android-dev-20261104.bin`에 배치하고 `--expert-profile` 경로만 바꾸는 중이다. 원래 JSON은 같은 data 폴더의 `strata-nvfp4-before-android-dev-20261104.json`으로 보존한다. `bg_25`의 운영 6문항+정확 응답 smoke 결과는 아직 대기 중이다.
- 운영 적용 완료: data 폴더의 `expert-profile-android-dev-20261104.bin`을 사용하며 변경 필드는 `args[--expert-profile]` 하나다. 운영 재시작 후 Android/언어 6문항 모두 통과했고 `ANDROID_DEV_PROFILE_OK`/stop 응답을 확인했다. `promoted.json`에 이전 경로·backup·profile/production SHA-256을 보존했다.
- Mac 실제 OMP 경로의 모델 목록은 262K/8.2K를 유지하고 터널에서 `ANDROID_DEV_TUNNEL_OK`/stop 응답을 확인했다. `tunnel-smoke.json`에 보존했다. 모델 가중치와 나머지 운영 설정 및 Coder 모델은 변경하지 않았다. 생성 코드는 실행하지 않았고 새 배치의 장문·영상·일반 품질은 미검증이다.
- 복원은 현재 운영 JSON의 `--expert-profile` 값만 기존 `C:\Users\me\Workspace\Strata\data\expert-profile.bin`으로 되돌린 뒤 `restart_strata.ps1`을 실행한다. 안정적 data 경로의 이전 JSON은 보존돼 있지만 이후 다른 설정 변경이 생기면 전체 JSON을 덮어쓰지 않는다.

### M5 Pro 64GB 호환성 인수인계

- 요청받은 답변을 `m5-expert-placement-reply.md`에 썼다. Strata 프로파일 형식, 호출 빈도 순위, 전체 전문가 보존과 출력 동등성의 차이, Windows 실측, Splash 1.5.0·Kapitsa 0.2.26 적용 범위와 고정 버전 출처를 담았다.
- 로컬 바이너리의 196,632 bytes·24,576쌍·역방향 slot 표·SHA-256을 assert로 검증했다. 저장된 속도 48회는 모두 384토큰이었고 정답 56/56, 각 arm 요청 27개, telemetry 오류 0도 확인했다. 기존 전과 Android 배치의 속도 평가 출력 문자열은 12개 중 3개만 일치하므로 bit-identical 출력이라고 주장하지 않는다.
- 출력 동일성 대조군도 추가로 확인했다. 설정이 같은 stock-before/stock-after도 12개 중 4개만 문자열이 일치했다. stock-before/Android는 3/12, stock-after/Android는 2/12다. 그래서 출력 차이를 배치 변경에 귀속하지 않았고 재시작·실행 상태의 영향을 분리하지 못한 한계를 답변 문서에 반영했다.
- Splash는 Coder의 256 expert와 IQ1_M 및 ARC 기반 expert streaming을 지원한다. 확인한 공개 옵션·ExpertStore interface에는 Strata 순위 importer가 없다. Coder 자체의 ID와 라우팅으로 재측정하고 외부 순위 초기화 기능을 추가해야 같은 방식의 실험이 가능하다.
- Kapitsa의 Sushi EXL3 로딩 지원과 expert streaming은 별개다. v0.2.26의 `qwen4_exp.cpp`는 `q20_pack_`일 때만 store streaming을 켜므로 `NI_EXPERT_STORE`를 Sushi EXL3 배치 옵션으로 제안하지 않았다.
- 이번 작업은 저장된 실측과 고정 버전 소스·문서 조사였다. Mac/Windows 운영 변경이나 M5 실험은 하지 않았다. 다음 M5 작업에서는 expert가 전부 상주하는지 먼저 확인하고 SSD miss가 있는 경로에서만 배치 실험을 설계한다.

### Windows 재배치 적용 재확인

- 사용자가 적용을 요청한 뒤 원격 운영 JSON과 실행 중인 `strata.exe` 명령행이 모두 Android 개발 프로파일을 쓰는 것을 확인했다. 원격 프로파일 SHA-256도 저장된 후보와 일치했다. 이미 적용된 상태라 설정 덮어쓰기나 재시작은 하지 않았다.
- 실제 Mac 터널에서 `ANDROID_PLACEMENT_ACTIVE`/stop 응답을 0.8초 만에 받았다. 모델은 NVFP4, context 262144다. 응답 증거는 `results/android-dev-experts-20261104/deployment-recheck.json`에 저장했다.
- 설명: 모델 가중치·전문가 수·레이어 계산 순서는 그대로이고 별도 프로파일로 전문가 가중치를 GPU/RAM에 우선 상주시키는 방식이다. 로딩 우선순위는 달라지지만 레이어 실행 순서를 바꾸거나 모델 파일을 재작성하지는 않았다.

### 5개 엔진 검토와 추가 제어 비교

- 사용자 요청: FreeToken·Colibri·Strata·Splash·Kapitsa 공개 구현에서 현재 구성에 적용할 개선점을 검토한다. 모델·양자화·전문가 삭제 없이 현재 Android 개발 배치를 기준으로 비교한다.
- 현재 운영 확인: Strata engine 0.1.56, NVFP4, context 262144, INT8 KV, resident 41GiB, worker 15, PCIe share 0.20, tail skip 0, Android 프로파일. 원격 metrics는 idle·queued 0을 보고했다.
- FreeToken은 CPU GEMV와 PCIe gather를 동시에 측정한 대역폭으로 miss 분배 비율을 계산한다. Strata에도 PCIe 자동 보정과 적응형 교체가 있어 새 엔진 이식보다 기존 제어를 먼저 비교했다. 로컬 generate.cpp에는 운영 엔진보다 최신 기능도 있으므로 소스에 있다는 이유만으로 0.1.56의 동작을 주장하지 않는다.
- `results/engine-review-20261104/compare_controls.py`를 같은 이름의 Windows 폴더에 배포했다. 로컬·원격 self-check 후 baseline-before, pcie-auto(고정 --pcie-frac 제거), adapt-async(--adapt-async 1), baseline-after를 차례로 실행했다. 기존 6개 작업을 384 tokens씩 2회 돌리고 정답 검사 14개와 CPU/GPU/RAM/SSD/PCIe telemetry를 사용했다.
- 비교는 2026-11-04 07:19:25 KST에 끝났다. 기준선 전 62.19, PCIe 자동 62.84, 비동기 교체 72.15, 기준선 후 61.76 tok/s(요청별 end-to-end 평균)다. 전후 기준 평균 대비 auto는 +1.40%, async는 +16.42%였다. 48회 모두 384 출력 토큰, 정답 56/56, 각 arm 요청 27/27, telemetry 오류 0. 운영 JSON·프로파일 해시 불변과 `ENGINE_REVIEW_RESTORED`/stop 응답을 확인했다. 기존 운영으로 복원했고 자동 승격은 하지 않았다.
- Mac은 설정 변경이나 실험을 하지 않았다. Splash 1.5.0 README의 95 tok/s는 M5 Pro 20-core GPU·64GB·Flash-Next Q2_0·짧은 코딩 입력 조건이다. Kapitsa README의 61.3 tok/s는 Splash 기반 경로의 값이라 자체 엔진 수치가 아니다.
- CPU 평균은 기준선 전 52.14%에서 async 59.99%로, GPU 평균 전력은 165.58W에서 183.85W로 늘었다. 최소 가용 RAM은 async 4.10GiB, 기준선 후 3.58GiB였다. 실행 순서를 고정하고 짧은 입력으로 한 번 비교한 결과라 장문 성능·통계적 유의성·일반 품질 동등성은 보장하지 않는다.
- 기준선 전후 출력은 12/12 동일했지만 auto는 기준선 전과 0/12, async는 1/12만 동일했다. 가중치와 전문가 파일을 보존해도 계산 경로가 바뀌면 출력 동등성은 보장되지 않는다. 원인과 퇴행 여부는 판정하지 않았고 코드 실행 검증도 하지 않았다.
- auto 로그에서 PCIe 링크 26.8GB/s와 CPU miss 비용 기반 share 0.20→0.25 조정을 확인했다. async 로그에서는 비동기 교체 round가 실행된 것을 봤다. 별도 adaptive-overlap은 async와 다른 기능이며 이번 실행에서는 꺼져 있었다.
- 추가 9개 엔진을 포함한 총 14개 검토 결과와 링크는 [엔진 검토 보고서](engine-review-20261104/engine-review.md)에 정리했다. ik_llama·Colibri 캐시는 현 Strata와 겹치는 개념이다. QuestWend resident masking·PLE off와 Condor expert skipping은 품질 보존 조건에서 제외했다. EXL3·Sushi·Swift 변형은 동일 가중치 비교가 아니다. Mac 설정 변경·엔진 설치·모델 다운로드는 하지 않았다.
- 결과 원본은 `results/engine-review-20261104/`의 comparison/completed/restored/restore-smoke JSON과 arm별 로그·응답·telemetry다. `.superlite/review-packet.md` 기반 final-reviewer 판정은 APPROVED였지만 소스·실기 독립 검증은 아니다.
- 다음 판단: 현 운영을 유지한다. async 승격이 필요하면 긴 실제 입력과 생성 코드 실행 품질부터 확인한다. 이번 짧은 비교의 속도만 보고 운영 JSON을 바꾸지 않는다.

### 비동기 설정 추가 품질 검증

- 사용자 승인: 상시 적용 전에 품질을 확인한다. 운영 JSON은 바꾸지 않고 기존→비동기→기존 설정으로 시험한 뒤 복원한다.
- `results/async-quality-20261104/quality_run.py`와 cases.json을 Windows `C:\Users\me\async-quality-20261104`에서 끝까지 실행했다. 모델·프로파일 해시 불변, 외부 요청 혼입 없음, 모든 응답 stop을 확인했다. 운영 복원 응답은 `ASYNC_QUALITY_RESTORED`였다.
- 생성 코드 4종(구간 병합·LRU·위상정렬·lower_bound), Android/Kotlin/Java 판단 6종, 2048/8192개 난수 레코드에서 정보 조회 2종을 설정별로 실행했다. 장문의 실제 토큰 수는 응답 usage로 확인했다. 262K 전체 입력 시험이라고 주장하지는 않는다.
- 로컬 hidden-tests.json에 코드 경계값·난수 테스트 137개를 따로 만들었다. 생성 코드는 먼저 읽어 본 뒤 IO/import/reflection을 금지한 AST 부분집합에서 CPU 3초·벽시계 8초 제한을 건 별도 Python 프로세스로 실행했다. checker가 정답/오답/금지 코드를 구분하는지 보는 self-check를 통과했다. macOS RLIMIT_DATA 설정은 거부돼 메모리 한도는 강제하지 않는다. 실행 전 소스 검토가 필요하다.
- 본 비교 완료: 기존→비동기→기존 모두 코드 테스트 136/137, Android 판단 3/6, 장문 조회 2/2. 실제 입력은 36,934토큰과 147,526토큰이다. 완료 JSON·운영 해시 불변·복원 smoke를 확인했다. Python 코드는 원문을 확인한 뒤 실행했고 설정 간 실패 항목이 같았다. Android 기대값은 공식 Flow/lifecycle/Compose 문서와 대조했다.
- 조건을 명확히 한 후속 2문제도 마쳤다. 실수 구간 병합은 세 설정 모두 34/34, 순차 cold Flow 수집은 모두 counter2로 정답이었다. 원래 결과를 덮어쓰지 않고 `clarified/`에 따로 보존했다. Flow 응답은 의미상 정답이지만 JSON 코드펜스를 붙여서 순수 JSON으로 답하라는 형식 지시를 어겼다.
- 실제 Android 앱 빌드·기기 실행과 262K 전체 입력은 미검증이다. 자동 승격은 하지 않았다.
- 최종 판단: 이 표본에서는 비동기 때문에 생긴 추가 품질 회귀를 관측하지 못했다. 다만 기존과 비동기 모두 `repeatOnLifecycle` 시작 횟수와 `remember(key)` 재계산 횟수를 잘못 답했다. 정답률 100%나 일반 품질 동등성으로 표현하지 않는다. 두 실험 모두 thinking=false였다.
- [품질 보고서](async-quality-20261104/quality-report.md)에 검사·실패·명확화·공식 근거·복원 결과를 기록했다. 본 코드 검사 408/411, 명확화 102/102이고 설정별 독립 문제는 코드 4종이다. 최종 운영 해시 불변과 복원 smoke를 확인했다. 현 운영은 비동기 미적용 상태다.

### 사용자 승인 후 비동기 운영 적용

- 사용자가 품질 결과를 확인하고 상시 적용을 명시적으로 승인했다. `strata-nvfp4.json`의 args에 `--adapt-async 1`만 추가하고 재시작했다. 다른 설정과 전문가 프로파일은 그대로다. 이전 상태는 Windows Strata 폴더의 `strata-nvfp4.before-async-20261104.json`에 보존했다.
- 앞선 품질 비교는 요청별로 `enable_thinking=false`를 준 것이고 운영의 추론 설정을 끈 것이 아니라고 설명했다. 이번 적용은 추론 관련 설정을 변경하지 않는다.
- 적용 후 `enable_thinking=true`로 산술 391·순차 cold Flow2를 물었고 두 응답 모두 정답·stop·reasoning_content를 확인했다. `results/async-quality-20261104/async-applied.json`과 async-thinking-smoke.json에 보존했다.
- 첫 시도에서는 검사 코드가 JSON 응답을 잘못 비교해 맞는 답을 실패로 처리하고 자동 복원했다. JSON 객체를 직접 비교하도록 고친 두 번째 시도에서 `ASYNC_APPLIED_THINKING_SMOKE_OK`를 확인했다.
- 현재 운영은 비동기 적용 상태다. 앞서 본 +16.42% 속도는 thinking-off 짧은 요청 조건에서 나온 값이고 thinking-on에서 같은 향상률을 측정하지는 않았다. thinking-on 전체 품질 재평가는 이번 2문제 smoke와 구분한다.

### 최종 thinking-on 스트리밍 속도 실측

- 사용자가 TTFT와 tok/s를 물어서 현재 비동기 운영을 Mac의 `127.0.0.1:18080` 터널로 측정했다. Python LRU·구간 병합·Android Flow 3개 짧은 입력(84/88/96토큰), temperature 0, thinking=true, 출력 상한 1024, prompt cache hit 0이다. 운영 설정은 바꾸지 않았다.
- 추론 첫 토큰 TTFT는 1.320/1.298/1.887초, 답변 본문 첫 토큰은 11.949/14.804/14.593초였다. 서버가 보고한 decode는 53.5/40.2/53.7 tok/s다. 평균은 각각 1.50초/13.78초/49.13 tok/s이고 요청 전체 시간 기준 합산은 41.34 tok/s다.
- 출력은 961/971/1024토큰이고 앞의 2개는 stop, Android는 length로 끝났다. 외부 요청 혼입은 없었다. `results/async-quality-20261104/final-stream-timings.json`과 final-stream-summary.json에 기록했다. 클라이언트 TTFT와 서버 prompt_ms는 서로 다른 지표라 하나를 다른 것으로 바꿔 쓰지 않는다.
- 사용자가 보고한 M5 Pro Q2_0·Splash/DFlash2의 100 tok/s는 양자화·추론·입력 조건이 달라 엔진 우열을 직접 비교한 값으로 보지 않는다. 사용자의 TTFT 표현 “920초대”가 920ms인지 9~20초인지는 확정하지 못했다.
- TTFT 계측에 빈 청크가 섞였는지 추가로 확인했다. `first-delta-probe.json`에 이벤트별 원문과 시각을 보존했다. 시작 0.042초의 빈 role 청크는 제외했고 첫 reasoning 텍스트 `We`는 1.942초였다. 이 요청의 서버 prompt_ms는 1782.3ms다. 앞의 3건은 청크별 원문을 저장하지 않았다. 서버 prompt_ms가 클라이언트의 첫 reasoning 도착보다 큰 불일치도 남아 있다. 그래서 1.50초는 클라이언트에 비어 있지 않은 첫 reasoning 델타가 도착한 값으로만 한정한다. 서버 내부 생성 TTFT로 확정하거나 prompt_ms로 대체하지 않는다.

### OMP Windows 모델 표시 이름

- 사용자 요청으로 활성 설정 `../omp-config/work/models.yml`에 있는 기존 strata 모델의 표시 이름을 `Win NVFP4`로 줄였다. 모델 ID·터널 주소·262144 컨텍스트·8192 출력 상한은 유지했다. 중복 항목은 추가하지 않았다.
- `~/.omp/agent/models.yml`이 work 설정을 가리키는 심볼릭 링크인지, `omp models strata`가 모델 1개·262K/8.2K로 인식하는지 확인했다. 현재 세션에서 선택한 모델은 바꾸지 않았다.
- 이어진 사용자 요청으로 표시 이름을 Mac `qfn_iq1m_coder`, Windows `qfn_nvfp4`로 바꿨다. Mac `/v1/models`는 GSQ-RCO-Coder를, `/status`의 memory_plan.model.model_name은 `Qwen3.8-Flash-Next-Coder-IQ1_M/IQ1_M`을 보고한다. 그래서 Q2_0 이름은 쓰지 않았다. 서버 ID는 유지했다.
- 사용자가 추가한 strata의 reasoning=true와 thinking effort low/medium/xhigh 설정은 보존했다. `omp models strata`와 `omp models m5pro`에서 두 항목의 262K·8.2K·추론 단계가 등록된 것을 확인했다. Strata가 effort 단계별로 실제 적용하는지는 미검증이다.
- 추가 호환성 확인: Strata 터널에 reasoning_effort low/xhigh를 보내 둘 다 HTTP 200·reasoning_content·정답 391·stop을 확인했다. 출력은 각각 71/57토큰이다. 근거는 `results/async-quality-20261104/omp-effort-compatibility.json`이다. 요청을 받아들이는 것은 확인했지만 단계별 추론 강도 차이는 이 2회 검사로 입증하지 못한다.

### 실제 모델명 및 MagicDNS 직접 연결

- 사용자 요청으로 OMP Mac ID를 서버가 공개하는 `ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-Coder-GGUF`로 바꾸고 표시 이름도 실제 모델명으로 복원했다. Windows ID는 유지하고 표시 이름을 Qwen3.8 Flash Next NVFP4 GPTQ로 되돌렸다. 두 항목의 추론·토큰 설정은 보존했다.
- Windows baseUrl을 `http://rtx4090.example.ts.net:8080/v1`로 바꿨다. 기존 localhost 18080은 SSH로 Windows localhost 8080에 전달하는 터널이었다. 터널 서비스 자체는 지우지 않았다.
- 직접 접속에서 난 403은 Strata의 DNS rebinding 보호 때문이었다. Windows 운영 JSON에 `allowed_hosts: ["rtx4090.example.ts.net"]`만 추가했다. idle 상태와 기타 설정 불변을 확인한 뒤 타임스탬프를 붙인 `.before-magicdns-...` 백업을 만들고 재시작했다. 소스·바이너리는 수정하지 않았다.
- Mac에서 실제 모델 ID로 보낸 요청은 HTTP 200/OK/stop이었고 OMP 두 모델 등록도 확인했다. Windows 재시작 직후에는 urllib 연결 종료·시간 초과가 있었다. Windows 내부 health loaded=true를 확인한 뒤 curl로 MagicDNS에 직접 요청해 OK·reasoning_content·stop을 받았다. 초기 연결 실패의 정확한 원인은 확정하지 못했다. 업데이트가 운영 JSON을 덮어쓰는지까지는 검증하지 않았다.

### Swift IQ3_S 전환 요청

- 사용자 요청: Windows의 `Swift-Qwen3.8-Flash-Next-GSQ-RCO-abliterated-IQ3_S`를 로드하고 OMP 모델 목록에 추가한다.
- 기존 `strata-iq3_s.json`을 바탕으로 `C:\Users\me\Workspace\Strata\strata-iq3_s-active.json`을 준비했다. MagicDNS 허용 호스트와 `STRATA_ROUTE_TAIL_SKIP=0`을 명시하고 vision 모델 경로도 Swift 파일로 맞췄다. 기존 NVFP4 설정과 원래 IQ3 설정은 보존했다.
- 1차 전환은 구 IQ3 설정을 재사용해 엔진 0.1.55로 실행했다. 사용자가 최신 설정을 유지해 달라고 해서 폐기했다. `strata-iq3_s-active.json`은 쓰지 않는 상태로 남아 있다.
- 운영 `strata-nvfp4.json`을 그대로 복제해 `strata-iq3_s-latest.json`을 만들고 가중치·토크나이저·MTP 경로만 IQ3로 교체했다. 엔진·vision은 `engine-0.1.56`, 전문가 프로파일은 `expert-profile-android-dev-20261104.bin`, RAM 41GiB·VRAM reserve 2048·pool 48·PCIe 0.20·spec 6·spec-min-p 0.7·`--adapt-async 1`을 유지했다. NVFP4 전용인 `--native-dense-gguf`·`--embd-gguf`만 제거했다.
- 재시작 후 `/health` `loaded=true`, 모델 ID `qwen3.8-flash-next-iq3_s-abliterated`, context 262144. telemetry `engine 0.1.56`·kv int8·drafting mtp·expert_slots 5967·cache 11594MiB·pool_workers 15와 실행 경로 `engine-0.1.56\strata.exe`, `--adapt-async 1`·`--resident-budget-gib 41`·`--pool-tasks 48`·`--vram-reserve-mib 2048`·지정 프로파일을 확인했다. `--spec 6`으로 요청했는데 telemetry는 `spec 12`·`mtp_max 6`으로 보고했다(0.1.56의 보고 의미 차이로 보이지만 확정하지 못했다).
- 전문가 프로파일 호환성: 파일은 STRP v1, 48레이어×512전문가=24,576쌍이고 IQ3·NVFP4 팩 모두 레이어당 512전문가다. 번호 공간이 같아 재사용은 가능하지만 abliterated 변형의 라우팅 빈도가 같다는 보장이 없어 IQ3에 최적인 배치라고 주장하지 않는다. 미검증.
- OMP `../omp-config/work/models.yml`의 strata에 `qwen3.8-flash-next-iq3_s-abliterated`를 추가했다. 262144 context, 8192 maxTokens, reasoning과 low/medium/xhigh는 그대로다. `omp models strata`에서 두 항목을 확인했다. 모델 목록에서 고른다고 Windows 엔진의 모델이 자동으로 바뀌지는 않는다.
- Mac에서 OMP와 같은 MagicDNS `/v1/chat/completions`로 reasoning_effort=low 요청을 보냈다. 17×23 정답 391, finish_reason=stop, 54입력/63출력 토큰, 벽시계 1.73초, 서버 decode 72.2 tok/s, draft 52/57 채택을 확인했다. 근거: `results/iq3-switch-20261104/smoke-latest.json`. 직전 구설정 측정은 `smoke.json`(2.35초, 60.4 tok/s)이다. 둘 다 짧은 단일 smoke라 모델 간 속도 우열의 근거가 되지 못한다.
- 반복 합성 입력(45,839토큰)에서는 prefill 2,917 tok/s·decode 85.7 tok/s가 나왔지만 라우팅이 몰리는 최선 조건이다. 반복 없는 실제 소스 200KB(48,654토큰)로 다시 재면 prefill 1,241.5 tok/s·decode 88.1 tok/s·총 42.3초로 prefill이 약 2.35배 낮아졌다. 근거: `results/iq3-switch-20261104/smoke-real-text.json`. 이 값도 단일 요청이라 운영 평균은 아니다.
- 엔진 `VLLM`·SGLang 전환은 미검증이고 IQ3의 전문가 I/O·RAM 병목도 확인하지 않았다. 앞선 NVFP4 디스크·적중률 기록을 IQ3에 적용하지 않는다.
- 재시작은 `C:\Users\me\restart_strata.ps1 -Cfg C:\Users\me\Workspace\Strata\strata-iq3_s-latest.json`으로 한다. 스크립트 기본값이 NVFP4라 `-Cfg` 없이 재시작하면 NVFP4로 돌아간다. 장문·도구 호출·이미지·모델 간 품질 비교와 NVFP4 대비 tok/s 우열은 미검증이다.

### M5 Splash 앱과 SC117 모델

- M5 Pro에서 Splash 1.6.0 앱으로 전환했다. 기존 `com.splash.serve.plist`는 휴지통으로 옮겼고 터미널 서버는 종료했다. `~/splash_128.sh` 등 실행 스크립트는 보존했다.
- 원본 Q2_0은 `/Users/me/Models/Qwen3.8-Flash-Next-GSQ-RCO-GGUF/Q2_0`에 보존했다. 기존 Draft 경로 `~/Models/Qwen3.8-Flash-Next-DFlash2`는 Hugging Face 캐시의 같은 파일을 가리키는 심볼릭 링크다. 캐시를 지우면 링크가 끊긴다.
- 사용자 요청으로 SC117 거부 완화 `IQ2_XS`만 Hugging Face 캐시에 받았고 Splash 설치와 빠른 preflight를 통과했다. 비전 프로젝터와 DFlash2 draft도 준비됐다. 이 모델의 두 번째 GGUF와 기존 Q2_0의 두 번째 GGUF는 SHA-256이 같지만 중복 파일은 보존했다.
- SC117 저장소에서 `:Q2_0`을 고르면 루트의 `mtp-q2_0.gguf`가 먼저 선택돼 `qwen4exp-mtp` 오류가 난다. IQ2_XS는 정상 설치됐다. Q2_0을 쓸 때는 본 모델의 분할 파일을 명시해야 한다.
- OMP `../omp-config/work/models.yml`의 `m5pro` 모델 ID를 `SC117/Qwen3.8-Flash-Next-GSQ-RCO-abliterated-GGUF:IQ2_XS`로 바꿨다. 사용자 요청에 따라 context를 서버와 같은 262144로 설정했고 maxTokens 8192와 기존 추론 설정은 유지했다. `omp models m5pro`에서 262K/8.2K를 확인했다. 앞의 Mac Coder 모델 기록은 과거 상태다.
- 사용자가 Splash 앱의 네트워크 설정과 API 키를 바꾸고 재시작한 뒤 Mac MagicDNS의 `/v1/chat/completions`에서 해당 ID로 HTTP 200, `OK`, stop을 확인했다. 키 없이 부른 `/v1/models`는 HTTP 401이다. 실제 OMP 채팅은 미검증이다.
- Hermes `~/.hermes/config.yaml`의 기본값은 기존 `zai`/`glm-5.3-flash`이고 `m5pro` 모델은 SC117 IQ2_XS·context_length 262144다. Hermes 설정 로더로 값을 확인했다. 전체 provider를 숨겼던 이전 변경은 사용자가 정정을 요청해 원복했다. TUI picker payload에서 `zai`, `strata`, `opencode-go`가 복구됐고 M5 Pro 모델이 한 개인 것을 확인했다.
- Herdr flockbook의 모델 메뉴에 넣었던 하드코드 필터는 사용자 요청에 따라 원복했다. OMP 설정에는 M5 Pro 모델이 SC117 한 개이고 `models.db`에도 해당 행이 없다. 그런데 실행 중인 Herdr의 `flockbook.models` 캐시에는 이전 ISTA 항목이 남아 있다. 캐시·앱은 변경하지 않았고 UI 재생성은 미검증이다.

### 서버 기본 생성값 요청

- M3 OMP의 M5 Pro·strata 모델에서 `maxTokens` 8192를 빼고 `omitMaxOutputTokens: true`와 `compat.supportsReasoningEffort: false`를 적용했다. context 262144는 클라이언트 압축 메타데이터로 남겼다. M1 OMP의 strata에도 출력 상한 생략을 적용했다. 클라우드 모델 설정은 유지했다.
- M3·M1 Hermes에 명시돼 있던 `agent.reasoning_effort: medium`을 지웠지만 현재 Hermes는 custom OpenAI 호환 경로에서 설정이 없을 때도 `medium`을 생성한다. 서버 기본 추론값으로 동작한다고 볼 수 없다.
- 사용자 요청에 따라 내부 압축 같은 요청의 샘플링을 보존하려고 M3·M1의 `supportsSamplingParams: false`를 지웠다. 이 설정은 내부 요청까지 막아서 일반 요청과 내부 요청 예외를 구분하지 못한다. 이전 캡처에서는 temperature를 생략한 요청과 temperature 0 요청이 모두 관찰됐다. 실제 Splash 변경 후의 요청과 압축 요청을 구분해 보는 것은 미검증이다.
- M3·M1 설정의 YAML 파싱과 M1 값 반영을 확인했다. Windows Strata는 Tailscale에서 오프라인이라 그 머신의 클라이언트 설정은 확인·수정하지 못했다. M5는 서버이고 OMP·Hermes 설정이 없었다.
- Splash `/status`: maximum_batch_width 4, 컨텍스트 최대 262144, KV capacity 770048 tokens, 메모리 압박 normal, 당시 요청 1건 실행 중. 동시 4개 실측과 장문 부하는 미검증이다. 배치 폭이 동시 요청 수를 보장하지는 않는다.

### MagicDNS 403 재발과 허용 호스트 복구 (2026-11-10)

- 증상: Mac에서 `http://rtx4090.example.ts.net:8080/v1/models`가 403 `forbidden`(DNS rebinding, Host `rtx4090.example.ts.net:8080`)을 돌려줬다. 같은 시각 터널 `127.0.0.1:18080`은 200이었다.
- 원인: 06:18 KST 기동(Windows `CreationDate` 06:18:17, strata 시작 06:18:22) 때 쓰인 config가 `C:\Users\me\Workspace\Strata\strata-iq3_s.json`이었고 이 파일에는 `allowed_hosts`·`api_key`가 없었다. 11-04의 허용 호스트 수정은 NVFP4 운영 JSON에만 들어가 있었다. 추정하지 않고 실행 인자·`server.py --config`로 실제 파일을 확인했다.
- 조치: `strata-iq3_s.json`에만 `allowed_hosts` 4개(`rtx4090.example.ts.net`, 같은 값 `:8080`, `127.0.0.1:8080`, `localhost:8080`)를 추가했다. 백업은 `strata-iq3_s.before-dnsrebind-20261110-0820.json`. `restart_strata.ps1 -Cfg C:\Users\me\Workspace\Strata\strata-iq3_s.json`으로 재기동했다. args·parallel·sampling·vision·tokenizer 등 나머지 항목이 그대로인 것은 diff로 확인했다.
- 검증: 재기동 약 65초 뒤 `/health` `status=ok`·`model=qwen3.8-flash-next-iq3_s-abliterated`·`api_key=false`. 로드 중에는 터널·직결 모두 empty reply(52)였다. MagicDNS `/v1/models`는 200, Bearer 헤더를 붙인 `/v1/chat/completions`도 200이었다(24토큰 상한을 reasoning이 다 써서 `finish_reason=length`).
- 추가 검증: Mac `models.yml`과 같은 흐름(Bearer 키 + 모델 id `qwen3.8-flash-next-nvfp4-gptq`)으로 200, content `OMP_FLOW_OK`, `finish_reason=stop`, 60/36 토큰(벽시계 58초, thinking 소비). 서버는 id가 달라도 거부하지 않고 응답 `model`에 실제 `qwen3.8-flash-next-iq3_s-abliterated`를 돌려준다.
- 남은 위험: 서버에 `api_key`가 없어 Tailscale로 닿기만 하면 인증 없이 사용 가능하다. `strata-iq3_s-latest.json`은 `api_key`가 있어 Host 검사가 꺼지므로 403은 재발하지 않지만 키를 보내지 않는 클라이언트는 401을 받을 수 있다. `-262`·`-active`에는 이번 수정이 없어 그 config로 재기동하면 403이 재발할 수도 있다.

### M5 Pro 27B 비교: 다운로드 단계 (2026-11-19)

- 목표: DaisyRose-27B, Sabi-noema, Qwen3.8-27B의 로컬 속도·정확도 비교. 먼저 Hugging Face에서 같은 Q4_K_M GGUF 등급의 텍스트 체크포인트를 받는다. 게시자마다 텐서 양자화 구성이 달라 동일 가중치 정밀도 대조군은 아니다.
- M5 Pro(64 GiB, 여유 196 GiB)를 SSH로 확인했다. `~/Models/27b-benchmark-20261119/`에 DaisyRose(bartowski), Sabi-noema(mradermacher), Qwen3.8(bartowski) 총 51.32 GB를 `bg_4`에서 순차 다운로드하기 시작했고 첫 파일이 시작되는 것까지 봤다. 커밋을 고정하고 파일별 크기와 Hugging Face LFS SHA-256을 검사한 뒤 `.part`를 최종 이름으로 옮긴다. 로그는 같은 디렉터리의 `download.log`다.
- [DaisyRose 모델 카드](https://huggingface.co/RadixArk/DaisyRose-27B)와 세 원본 `config.json`의 컨텍스트는 262,144토큰이다. 100만 토큰은 하네스가 요약·분할한 학습 세션의 누적치다. 같은 조건으로 짧게 비교한 뒤 DaisyRose 기본 창 안에서 위치별 회수 정확도와 prefill·TTFT·decode를 측정한다. 요약을 켠 누적 100만 토큰 세션에서는 초반 정보 보존과 상태 일관성을 따로 측정할 예정이다.
- 다운로드를 시작할 때 운영 Splash는 실행 중이었고 wired 메모리 약 45 GiB·system-wide free 27%였다. 운영 서비스는 건드리지 않았다. 다운로드 검증이 끝나면 운영 부하·메모리 여유 확인과 공통 Metal 런타임 preflight가 필요하다. 모델 로드와 벤치마크는 아직 실행하지 않았다.
- DaisyRose 파일이 SHA-256 검사를 통과했다. 원격 `benchmark.py` 배치와 산술·순서·SQL 정답, 채점 로직을 확인했다. 같은 Metal 런타임에서 512/4,096토큰 입력과 128토큰 생성을 각각 3회 측정하고 정답이 정해진 6개 문제를 모델마다 풀도록 구성했다. DaisyRose 장문은 8K·32K·128K·256K의 10/50/90% 위치 회수와 요약을 넘기는 64K급 16턴(신규 입력 누적 100만 이상)의 상태 정확도로 나눴다.
- 벤치 전 메모리 재확인: 64 GiB 중 wired 45.0 GiB, non-wired 상한 19.0 GiB, system-wide free 26%. 모델 가중치만 약 16 GiB이고 장문 Q8 KV가 최대 약 8.5 GiB라 Splash와 동시에 실행하지 않는다. 운영 Splash가 가동 중이면 중지 승인 없이 벤치마크를 시작하지 않는다.
- 기존 vendored `llama.cpp`를 별도 디렉터리에 빌드했다. `runtime-headless-clean.log`의 `llama-bench --list-devices`에서 Apple M5 Pro Metal을 확인했다. 첫 빌드는 HF 사전 빌드 UI의 누락 파일 때문에 실패했다. 벤치에 필요 없는 UI를 끄고 불완전한 빌드 산출물은 격리했다. 모델 로드는 아직 하지 않았다.
- 세 GGUF의 크기와 Hugging Face LFS SHA-256을 모두 검증했다. 사용자가 폼에서 Splash 일시 중지와 종료·실패 시 복구를 승인해 `bg_9`를 시작했다. 벤치가 끝나면 기존 `:8000/health`의 `ok`와 SC117 IQ2_XS 서빙 프로세스를 기준으로 Splash 재시작과 같은 모델의 서빙 복귀를 검사한다. 결과는 원격 폴더의 `*-speed.json`, `short.jsonl`, `window.jsonl`, `session.jsonl`과 실행 로그에 기록한다.
- `bg_9`는 기존 vendored llama.cpp로 DaisyRose 가중치를 로드하지 못했다. Splash 앱만 다시 실행하면 서버가 정지 상태로 남는다는 것도 확인했다. 앱에서 기존 SC117 모델의 Start를 눌러 `/health` OK, 같은 모델 프로세스, 미인증 `/v1/models` 401을 확인하고 복구했다.
- DaisyRose 양자화 게시자가 명시한 공식 llama.cpp `b12412` macOS arm64 배포본을 GitHub SHA-256으로 검증했다. 세 모델 모두 토크나이저 preflight를 통과했고 이 빌드로 `bg_18`을 시작했다. 종료 트랩에는 앱 재실행, 기존 모델의 Start, API·인증 확인을 넣었다.
- `bg_18`의 짧은 비교 완료. M5 Pro Metal·llama.cpp b12412·Flash Attention·3회 평균으로 DaisyRose/Sabi-noema/Qwen의 512토큰 prefill은 398.16/369.03/363.65 tok/s, 4,096토큰은 385.62/358.61/354.32 tok/s, 128토큰 decode는 15.89/16.00/15.40 tok/s다. 정답은 6/6, 5/6, 6/6. Sabi는 SQL 집계값은 맞혔지만 2차원 배열 대신 객체 배열을 반환했다. 짧은 6문항의 정확 일치 점수이고 일반 성능 결론은 아니다. DaisyRose 단일 창 검사는 23:08:15 UTC에 시작했다.
- 사용자 요청으로 공식 llama.cpp v1.0.0과 같은 커밋의 macOS arm64 `b12359`를 따로 배치했다. 배포본 SHA-256과 세 모델 토크나이저 검사를 통과했다. 이전 `b12412`가 더 늦은 nightly라서 stable이 당연히 더 빠르다고 보지 않는다. z-lab Qwen3.8-27B DFlash2 Q4_K_M 보조 GGUF도 검증했다. Stable에는 `draft-dflash2`라는 별도 플래그가 없고 `draft-dflash`가 GGUF selector를 감지한다.
- `tune-v1.py`를 벤치 폴더에 배치했다. 가중치는 고정하고 M5 기본 tensor API/비활성 대조군, Flash Attention, 배치 크기, CPU 스레드, KV f16/Q8/FP8, residency/repack, MTP·DFlash2 초안 길이, n-gram을 비교한다. Sabi GGUF에는 MTP 헤드가 없다. 최적 후보는 6문항 재채점과 반복 프롬프트 캐시 확인을 거친다. 기존 장문 벤치와 GPU를 나눠 쓰지 않도록 그 작업이 끝난 뒤 실행한다.
- DaisyRose 단일 창 완료. 입력 8,215/32,791/131,072/261,122토큰에서 10·50·90% 위치의 코드 값을 모두 3/3 회수했다. 앞의 세 요청은 JSON 키에 `AUTHORITATIVE `를 붙여서 엄격 형식 점수는 실패했다. 261,122에서는 형식도 맞았다. Prefill 339.58/293.95/175.61/110.31 tok/s, 첫 토큰 24.2/111.57/746.49/2367.19초, 생성 15.05/13.27/8.53/5.48 tok/s. 입력 캐시 미사용, 길이마다 1회. 누적 100만 토큰 세션은 00:02:55 UTC에 시작했다.
- 사용자 요청으로 DaisyRose 세션을 14턴째 처리하던 중 SIGINT로 멈췄다. 응답이 돌아와 채점까지 끝난 분량은 13/16턴·신규 입력 825,331토큰·13/13 엄격 일치(상태값 78/78)다. 턴마다 입력은 약 63.5K, 입력/생성 속도 중앙값은 220.06/10.18 tok/s, 완료 요청의 벽시계 합은 3,890초다. 목표한 100만 토큰에는 닿지 못했다. `bg_18`이 끝날 때 Splash 원래 모델·health·인증을 확인했다.
- 사용자가 준 [YouTube 원문](https://www.youtube.com/post/UgkxiOiHqCwGpK7aMo7Adep5rW1sa5fe-usK)은 VRAM 8 GB 게이밍 노트북의 Q5_K_S를 전제로 한 경험담이다. Apple 통합 메모리 실측으로 해석하지 않는다. `bg_29`에서 DaisyRose를 빼고 Qwen3.8-27B·Sabi-noema만 공식 v1.0.0으로 최적화한다. 결과는 원격 `v1-tuning/`, `v1-tuning-run.log`에 기록하고 Splash를 복구한다.
- `bg_29`는 Qwen DFlash2 초안 길이 비교까지 출력하고 SSH 단절(255)로 끝났다. 그때까지 나온 중간값은 Qwen v1 비추측 13.03, MTP4 20.70, DFlash2 4/7/12는 21.88/23.97/23.96 tok/s다. 7이 비추측보다 약 84% 빠르지만 40 tok/s에는 못 미친다. 이 값은 짧은 프롬프트 3종의 중앙값이라 기존 `llama-bench` 합성 숫자와 분리한다. FP8 KV arm은 실패했고 원인 로그는 회수하지 못했다. 최종 정확도 재검증·Sabi·Splash 복구는 관측되지 않았다. 직후 Tailscale에서 M5 Pro는 offline, SSH는 timeout이었다. 재접속하면 원격 로그와 후보 JSON, Splash `:8000/health`부터 확인한 뒤 미완료 arm만 별도 출력 경로에서 재개해야 한다.
- mDNS LAN 경로에서 기존 SSH 호스트 키로 재접속했다. 원격 벤치 Python 프로세스와 Metal 서버가 계속 실행 중이라 재시작하지 않았다. `bg_30`에서 kqueue 종료 이벤트를 구독해 같은 결과와 Splash 복구를 기다린다. 끝난 스윕에서 4K prefill은 ubatch 256이 372.02 tok/s로 512(357.92)·1024(298.09)·2048(250.34)보다 빨랐다. M5 tensor API on/off의 4K prefill은 300.02/115.98 tok/s였다. FP8 KV는 프로세스가 -6으로 종료돼 미지원인지 판정하지 못했다.
- 최종 원격 파일 확인: Qwen `qwen-winner-dflash7.json` 재실행 생성 중앙값 31.41 tok/s, 정확도 6/6(비추측 대조 13.03 tok/s·6/6), 프롬프트 캐시 검사 2건이 저장돼 있었다. 처음 잰 DFlash2 7은 23.97 tok/s로 값에 변동이 있었다. 두 번 모두 40 tok/s 미달이다. 전체 `winners.json`과 Sabi v1 기준선 파일은 없다. Splash는 기존 Flash-Next IQ2_XS로 복구됐고 health OK다. ToolSpace는 모델과 체크포인트만 확인했고 다운로드·벤치는 하지 않았다.
- 사용자 요청으로 M5 Pro에서 `ToolSpace-35B-A3B.i1-Q5_K_S.gguf`(23,981,284,640 bytes)를 `~/Models/ToolSpace-35B-A3B/`에 백그라운드로 받기 시작했다(`bg_34`). Hugging Face 리비전과 LFS SHA-256은 고정했다. Sabi 재개용 스크립트는 준비만 해 두었고 운영 Splash는 이번 단계에서 내리지 않았다.
- ToolSpace 다운로드는 HTTP/2 framing 오류(16)로 실패했다. HTTP/1.1로 다시 시작한 것도 약 1.31 MB를 받은 뒤 조기 종료됐다(18). 최종 파일과 해시 검증은 없다. 재개에 쓸 `.part`는 보존했다.
- Gemma 4 26B-A4B 파생 5종(ThinkingCap, Agent University v4, Orion v1.1, StyleTune V2, Rune v3)과 Qwen3.6-35B-A3B 파생 5종(KAT-Coder V2.5 Dev, Occamy, ToolSpace, BigBang, Empero Distill)의 계보·GGUF·외부 평가를 확인했다. Ornith 1.5는 공개 카드에서 Qwen3.5 계열인 Ornith 1.0을 잇는다고 설명하므로 Qwen3.6 직접 파생 목록에서 뺐다. M5 Pro 코딩 비교 우선순위는 KAT-Coder, Occamy, ToolSpace와 순정 Qwen 기준선이고 Gemma 쪽 효율 후보는 ThinkingCap이다. 장문 40 tok/s는 모두 미검증이다.
- M5 Pro의 기존 Splash 번들 Python에 `huggingface_hub`와 `hf_xet`이 설치돼 있는 것을 확인했다. ToolSpace를 고정 리비전으로 받는 마지막 재시도는 `nohup`으로 SSH에서 분리했다(`bg_41` 종료 감시). SHA-256 검증 전까지는 완료로 보지 않는다. Splash health는 OK다. 다운로드와 운영 서비스에 영향을 주지 않도록 Sabi 속도 재개는 실행하지 않았다.
- M5 Pro 기본 GGUF 경로에 있는 Flash-Next Q2_0 두 파일(66.42 GB)과 별도 SC117 IQ2_XS 가중치를 확인했다. Q2_0을 휴지통으로 옮기는 작업은 LAN SSH 타임아웃으로 두 번 모두 실행되지 않았다. 활성 설정과 IQ2_XS는 건드리지 않았다.
- 2026년 하반기 HF API와 비교 근거를 조사했다. Flint 40B-A2.5B는 M5 Pro 속도 1순위, Ornith 1.5는 품질 대조군, Qwen3.8 Pi용 RL LoRA는 완료시간 실험 후보로 골랐다. Maxwell은 트렌딩이 높지만 공식 llama.cpp v1.0.0에서 아키텍처를 확인하지 못했고 GGUF 게시자가 포트를 요구한다. Flint 공개 M5 Pro 48 GB llama.cpp Q4_1의 32K/64K decode 61.5/46.7 tok/s는 엔진 개발팀 외부 자료다. 사용자 장비와 Q5는 미측정이다.
- `bg_41` 종료 코드 1. 원격 `hf_xet`은 CAS 응답 본문 디코딩 오류로 파일 재구성에 실패했다. HTTP/2, HTTP/1.1, Xet 세 경로 모두 전송이 끝나지 않았다. 최종 GGUF·SHA-256·벤치는 미확인이다. 같은 M5 Pro 다운로드 경로는 다시 시도하지 않는다. 다음 경로로는 다른 회선에서 같은 고정 리비전을 받고 SHA-256을 확인한 뒤 M5 Pro로 전송하는 방법을 검토한다.
- mDNS가 IPv4 주소 두 개를 반환해 접속이 불안정했다. M5 Pro LAN `192.168.x.x`에 기존 SSH 호스트 키로 직접 접속했다. 쓰지 않는 Q2_0 GGUF 두 조각(66,423,878,624 bytes)과 정확히 대응하는 `.done`을 `~/.Trash/Flash-Next-Q2_0.0oJXJE/`로 옮기고 원래 경로에 없는 것과 휴지통에 있는 것을 확인했다. 휴지통은 비우지 않았다. Splash 앱 PID는 그대로였고 `:8000/health`는 작업 전부터 연결 거부였다. 모델 로드나 앱 설정은 바꾸지 않았다.
- Splash 서버가 정지 상태이고 메모리 여유가 있는 것을 확인한 뒤 M5 Pro에서 Sabi만 기존 v1.0.0 코드로 재개했다. 분리 실행 PID 41637, `~/Models/27b-benchmark-20261119/v1-tuning-sabi.HryIbS/`(`bg_55` 종료 감시). 기준선과 plain·Qwen용 DFlash2·ngram 후보를 비교하고 후보가 정해지면 같은 6문항·캐시를 다시 검사한다. Splash는 건드리지 않았다.
- 현재 Mac의 대체 HF 경로에서는 같은 ToolSpace 파일의 8 MiB 범위 요청이 206으로 완료됐다. 고정 리비전과 LFS SHA-256을 유지한 채 현재 Mac 임시 디렉터리에 다운로드를 시작했다(`bg_57`). 로컬 해시를 통과하면 M5 Pro LAN으로 전송하고 원격 해시를 확인해야 한다. 전체 다운로드는 아직 성공하지 않았다.
- `bg_55`는 SSH 감시만 255로 끊겼다. 다시 접속해 보니 원격 PID 41637이 그대로 살아 있었고 Sabi 기준선 16.22 tok/s가 저장된 채 plain 후보를 실행하고 있었다. 중복 실행하지 않고 `bg_60`에서 같은 PID의 종료 이벤트와 `comparison.json`을 기다렸다.
- `bg_60` 정상 완료. Sabi 기준선 16.22 tok/s·5/6, plain 15.93, ngram 15.89, DFlash2 초안 7은 스크리닝 27.43·재채점 실행 25.78 tok/s다. 재채점에서 후보가 기준선의 정답 문항을 모두 지키지 못해 기준선을 채택했다. Qwen DFlash2 31.41 tok/s·6/6 결과와는 분리한다. 둘 다 측정한 짧은 프롬프트에서 40 tok/s 목표에 못 미쳤다.

### M5 Pro 정리와 Phai-A1-35B-1M 비교 (2026-11-20)

- 실측에서 40 tok/s에 못 미친 벤치 전용 DaisyRose·Sabi-noema·Qwen3.8-27B GGUF와 전용 DFlash2를 Splash 파일 참조와 대조했다. 네 파일(52,458,180,000 bytes)은 M5 Pro `~/.Trash/under-40tok-27b.nxouyunq/`로 옮기고 원래 경로에서 사라졌는지와 이동 결과를 확인했다. Splash의 Flash-Next, Qwen3.6 Unsloth·llmfan46과 모든 별도 모델·부속 파일, 벤치 로그는 유지했다. 휴지통은 비우지 않았다.
- [공식 Phai GGUF](https://huggingface.co/PhaiModelLab/Phai-A1-35B-1M-GGUF)에서는 Q4_K_M·Q3_K_M만 확인됐다. 21,166,758,880-byte Q4_K_M을 골랐고 리비전 `9677eac2b33533672fd2c3c7e99a41e896c5f26d`, SHA-256 `96373361bbbe1c355b160bc2a18864937126ee36865eb1b721bb44dfe25ac9d3`으로 고정했다. M5 Pro LAN·Tailscale SSH가 타임아웃이라 현재 Mac에서 `bg_67`로 다운로드를 시작했다. 8 MiB 범위 요청은 완료됐고 전체 파일·전송·벤치는 아직 미검증이다.
- Phai-A1은 Qwen3.6-35B-A3B를 사후 학습한 모델이고 YaRN factor 4를 쓴다. 공식 GGUF에는 MTP 가중치가 없어 비추측 Metal 조건을 사용한다. 짧은 벤치와 32K·64K 장문 회수를 마친 뒤 메모리 여유가 있으면 단일 창 1M 속도와 정확도를 따로 확인한다.
- 이전 Phai 임시 파일은 현재 Mac의 임시 경로에서 사라졌다. 지속 경로 `~/Downloads/Phai-A1-35B-1M-staging/`에서 고정 리비전 다운로드를 다시 시작했다(`bg_3`). 예상 크기와 SHA-256을 검사하기 전까지는 미완료다. M5 Pro의 이전 LAN 주소는 SSH 인증 거부, Tailscale 주소는 연결 시간 초과라서 보호 모델 확인·삭제·전송·벤치를 진행하지 않았다.
- 사용자 정정: 모든 모델은 M5 Pro에서 직접 받는다. 현재 Mac의 Phai 스테이징 작업은 취소했다. 기존 `id_herdr` 키로 M5 Pro LAN SSH를 복구했다. 고정 리비전 Phai를 `~/Models/Phai-A1-35B-1M/`에 직접 받는 중이다(PID 48554, `bg_9`). 크기와 SHA-256을 통과해야만 `.part`를 최종 이름으로 바꾼다.
- 다운로드가 끝나고 해시가 맞으면 짧은 벤치를 돌리는 대기 작업을 M5 Pro에 띄웠다(PID 48986, `bg_15`, `bench-v1.fIRxf0/`). Splash 포트가 비어 있고 다른 llama 프로세스가 없을 때만 llama.cpp v1.0.0 Metal로 이전 3프롬프트·6문항과 캐시를 실행한다. 32K 이상은 짧은 벤치 결과를 확인한 뒤에 한다.
- 이어서 HF를 조회해 [prithivMLmods Phai](https://huggingface.co/prithivMLmods/Phai-A1-35B-1M-GGUF)의 `Q5_K_S` 23.98 GB, `Q5_K_M` 24.73 GB, `Q8_0` 36.90 GB를 확인했다. 공식 Phai는 여전히 Q3/Q4만 배포한다. [mradermacher ToolSpace i1](https://huggingface.co/mradermacher/ToolSpace-35B-A3B-i1-GGUF)은 `Q5_K_S` 23.98 GB, `Q5_K_M` 24.73 GB, `Q6_K` 28.51 GB이고 정적 양자화 저장소에는 `Q8_0` 36.90 GB도 있다. 조회 시점에 M5의 Phai 공식 Q4 다운로드는 1.6 GiB까지 진행됐고 ToolSpace는 1.3 MiB `.part`만 있고 전송 프로세스가 없었다.
- 사용자 요청으로 Phai와 ToolSpace 모두 `Q5_K_S` 테스트로 바꿨다. Phai 공식 Q4 전송과 대기 벤치는 종료하고 기존 부분 파일은 보존했다. M5 Pro 직접 다운로드 작업 `bg_23`: Phai PID 51389, 리비전 `4eff1e4b8f86f44357848f3a70468762756b33e4`, SHA-256 `dbf1fba9ec256b48de2ce3c2545e84a6ba8c17d70e11a6fa0fa8c8af8a8d7fdc`; ToolSpace PID 51390, 기존 리비전·SHA-256 유지, 1,311,670 bytes부터 재개. 128 MiB 단위로 Content-Range와 길이를 확인하고 마지막에 전체 해시를 검사한다.
- 처음 띄운 Q5 벤치 대기는 다운로드 시작 전이라 PID 파일이 없어서 종료됐다. 확인된 두 다운로드 PID의 종료 이벤트를 기준으로 `bg_25`에서 다시 기다린다. 두 파일이 해시를 통과하면 Splash 미가동과 메모리를 확인하고 같은 v1.0.0 Metal 기준선으로 차례로 비교한다. 32K 이상은 첫 결과가 나온 뒤 실행한다.
- `bg_23`·`bg_25` SSH 감시는 LAN 타임아웃(255)으로 끝났다. LAN·Tailscale 모두 SSH 재접속에 실패했다. 재접속하면 두 `download-q5.log`, `moe-q5.cO1PWt/run.log`와 원격 PID를 확인해야 한다. 원격 `nohup` 다운로드·벤치 프로세스가 종료됐는지 확인하지 못해 재시작하지 않았다.
- 마지막 재접속 검사에서 LAN `192.168.x.x`와 Tailscale `100.x.x.x`의 TCP 22 연결은 됐지만 두 경로 모두 SSH 서버 배너 교환에서 26초 제한 시간을 넘겼다. 이 상태로는 인증이나 원격 프로세스 상태를 판정할 수 없다. 현장 Mac 터미널에서 로그 확인이나 SSH 복구가 필요하다.
- 재접속 요청 때 Tailscale SSH는 복구됐고 LAN은 타임아웃이었다. 기존 두 다운로드는 DNS/연결 시간 초과와 90초 저속 제한으로 끝나 있었다. Phai `.part` 671,088,640 bytes, ToolSpace `.part` 1,343,488,950 bytes, 최종 파일 없음. 대기 벤치는 검증되지 않은 파일을 감지해 중단됐고 세 PID 모두 종료했다. 다운로드는 재시작하지 않았다.
- 사용자 요청으로 M5 Pro의 기존 `.part`에 이어받는 16 MiB 범위 전송을 시도했지만 `bg_31`은 SSH 연결 시간 초과로 원격에서 시작됐는지 확인하지 못했다. LAN·Tailscale을 따로 검사해도 둘 다 포트 22 연결 시간 초과라 M5 Pro의 브라우저도 원격으로 열지 못했다. 전송을 재개하면 최종 SHA-256을 따로 검사해야 한다. 기존 부분 파일은 보존했다.
- 이후 Tailscale SSH가 연결됐다. `local://resume-m5-q5.sh`를 M5 Pro `~/Models/q5-resume.EuVnd3/run.sh`로 전송하고 원격에서 `bash -n` 검사를 한 뒤 `nohup` PID 60791로 실행했다. 기존 `.part`를 16 MiB 단위로 이어받으며 Phai와 ToolSpace를 차례로 처리한다. SHA-256이 실패하면 최종 파일 이름으로 바꾸지 않는다. 완료 여부는 `bg_34`가 `run.log`와 PID 종료 이벤트로 감시한다. 이전 벤치 대기 PID는 종료한 상태라 두 파일 검증이 성공하면 비교를 새로 실행해야 한다.
- `bg_34`는 SSH 서버 배너 교환 타임아웃(255)으로 로그를 읽기도 전에 끝났다. 이어 띄운 `bg_35`도 Tailscale TCP 연결 시간 초과와 LAN 배너 교환 시간 초과로 실패했다. M5 Pro PID 60791의 생존·전송 진행·SHA-256·벤치는 모두 미확인이다. 재접속하면 `q5-resume.EuVnd3/run.log`와 `.part` 크기부터 확인하고 로그를 보기 전에는 중복 실행하지 않는다.
- 최신 검사에서는 Tailscale direct ping 30 ms, 두 주소 모두 TCP 22와 OpenSSH 배너 응답이 있었고 Tailscale로 실제 SSH 로그인도 성공했다. 이어받기 PID 60791은 종료했고 두 `.part`는 이전과 같은 크기(Phai 671,088,640 / ToolSpace 1,343,488,950 bytes)였다. 새 16 MiB 범위는 모두 시간 초과·빈 응답·TLS 시간 초과로 끝나지 못했다. SHA-256 통과나 벤치 결과는 없다. SSH와 HF 전송은 서로 다른 실패다.
- M5 Pro에서 일반 HTTPS와 HF 모델 API는 HTTP 200, 고정 리비전 Phai의 파일 CDN은 HTTP 206을 반환했지만 256 KiB 범위에서 55,786 bytes만 받고 시간 초과됐다. 사용자가 M5 Pro Safari로 받는 쪽으로 전환했다. Tailscale·LAN SSH로 Safari를 띄우는 것은 시간 초과였고 IPv6 경로로도 시작 상태를 읽지 못했다. Safari에서 실제 전송이 시작됐는지는 미확인이다. 기존 부분 파일은 유지했다.
- MagicDNS `m5pro.example.ts.net`으로 SSH 재접속 성공. Tailscale JSON의 `.HostName`은 `(기기 표시 이름)`(NBSP 포함)이라 `m5pro`와 정확히 비교하면 누락된다. 그래서 `.DNSName`으로 검색했다. Safari에 두 고정 리비전 다운로드 URL을 넘겼고 Safari PID 1764도 확인했다. `~/Downloads`에 모델 이름과 맞는 파일이 아직 없어서 실제 다운로드 시작은 미확인이다.
- 사용자가 Safari로 받은 Q8 두 파일이 M5 Pro `~/Models/` 최상위에 있다. Phai 36,903,140,512 bytes, ToolSpace 36,903,140,384 bytes. 크기와 Hugging Face LFS SHA-256이 모두 일치했다(`bg_45`, `q8-check.VkR5M5/hash.log`). ToolSpace 하위 디렉터리의 i1 Q5는 미완료 `.part` 1,343,488,950 bytes이고 지우지 않았다.
- 실제 Q8 GGUF 헤더는 둘 다 `qwen35moe`, 733 텐서, 명목 262,144 토큰이다. Phai에는 YaRN 4가 들어 있다. ToolSpace에는 `nextn_predict_layers=1`만 남아 있고 두 파일 어디에도 MTP 텐서가 없어 native MTP는 제외했다. 확인한 v1.0.0 커밋 배포본(build 12359)에서 M5 Pro Metal tensor API와 Flash Attention을 사용한다.
- Q8 최적화 런너를 `~/Models/q8-metal.EWZW0h/run.py`로 배치했다. Python 3.9 `kqueue`의 context-manager 미지원 오류를 고친 뒤 대상 Mac에서 컴파일하고 nohup PID 19758로 시작했다(`bg_50`). 같은 조건에서 배치, tensor API, repack, KV 타입, ngram과 Qwen3.6 DFlash2 초안 길이 4·7을 비교한다. 570 MB draft는 M5 Pro가 직접 받고 SHA-256을 통과했을 때만 로드한다. 기준선의 정답을 유지하면서 재측정에서 빨라진 설정만 채택한다. 결과 파일은 `comparison.json`이고 실측은 아직 끝나지 않았다.
- Q8 스윕에서 Phai는 기준선 59.33 tok/s·5/6, FP16 KV 재확인 59.74·5/6(SQL 불일치), DFlash2 4/7은 58.96/47.53이다. ToolSpace는 기준선 59.25·6/6, DFlash2 4/7은 71.54/60.20이다(정확도 확인 전 스크리닝). 두 모델 모두 4K 합성 prefill은 테스트한 ubatch 128/256/512 중 512가 가장 높았다(Phai 1,625.0, ToolSpace 1,526.7 tok/s). ToolSpace 후보 정확도를 다시 재기 직전에 39.5 GiB가 42 GiB 안전조건을 밑돌아 종료했다. 이후 메모리 여유와 Splash 미실행을 확인하고 같은 안전조건으로 미완료 ToolSpace 정확도만 재개했다(`bg_52`, PID 21608, `final-check.log`).
- `bg_52` 정상 완료. ToolSpace Q8 DFlash2 4는 최종 68.05 tok/s(+14.9% vs 59.25)에 6/6을 유지했다. Phai Q8은 DFlash2 없이 최종 59.74·5/6. 공통 Metal·FA·`-b 2048 -ub 512`, KV는 ToolSpace Q8_0, Phai FP16. `~/Models/q8-metal.EWZW0h/comparison.json`에 고정한 설정과 문항별 결과를 보존했다. 16K 설정의 짧은 생성 프롬프트 실측이라 32K 이상 성능이나 실제 장시간 OMP 코딩까지 일반화하지 않는다. 미완료 Q5 부분 파일은 보존했다.
- 사용자 기준은 최소 262,144 토큰이다. 16K 짧은 결과로는 기준을 충족했다고 보지 않는다. M5 Pro `~/Models/q8-262k.wT7nFZ/`, PID 22436(`bg_54`)에서 llama.cpp v1.0.0 Metal로 ToolSpace Q8 DFlash2 4·Phai Q8 FP16 KV·ToolSpace Q8 비추측을 차례로 실행한다. `-c 262144`, 실제 약 261,120 입력, 비캐시 조건에서 10/50/90% 위치 코드 회수와 설명 생성의 정확도·TTFT·prefill·decode를 측정한다. Splash나 OMP 설정은 변경하지 않았다.
- 사용자가 진행 상황을 물었을 때 M5 Pro PID 22436은 실행 중이었다. 두 Q8 모델 모두 `n_ctx=262144`와 실제 입력 261,113토큰을 확인했다. ToolSpace DFlash2 초안 4는 첫 토큰 875.42초, 생성 9.69 tok/s, 코드 3/3 엄격 일치. Phai FP16 KV는 첫 토큰 897.69초, 생성 16.48 tok/s, 코드 3/3 엄격 일치(설명은 300토큰 상한). ToolSpace 비추측 대조는 실행 중이었고 조회 시점에 81,920토큰까지 처리했다.
- `bg_54` 262K 비교 세 조건 모두 완료. 마지막 ToolSpace Q8 비추측은 실제 입력 261,113, 첫 토큰 924.44초, 생성 14.95 tok/s, 코드 3/3 엄격 일치(300토큰 제한 도달). ToolSpace DFlash2 4는 짧은 입력에서는 이득이었지만 꽉 찬 262K에서는 약 35% 느렸다. 세 조건 모두 생성 40 tok/s 미달. 콜드 입력 독립 요청이라 OMP 증분 턴·캐시 히트·코딩 과제는 측정하지 않았다.
- 사용자가 Safari로 직접 받던 실제 대상은 두 `Q5_K_M`이었다. 2026-11-20에 확인했을 때 `~/Downloads/`의 `.gguf.download` 임시 묶음이었고 `~/Models/`의 기존 `Q5_K_S.part`와는 별개다. Q5_K_S 직접 다운로드·비교는 더 진행하지 않는다. Q5_K_M 예상 파일: Phai 24,729,131,872 bytes, SHA-256 `2b743a06ff65631e3567d82182d44dbeda0593f115fef3f79e75f17400cd3c58`; ToolSpace 24,729,132,064 bytes, SHA-256 `3fe44c4026e62593570455ef148f8f57a2fbf89f16aa04e6312eb339f716c4ca`. Safari 다운로드는 건드리지 않았다. 두 파일이 완성된 것을 확인한 뒤 해시 검사와 동일 조건 비교가 남았다.
- 사용자 요청으로 M5 Pro의 Safari 완료본을 확인했다. `~/Downloads/`의 Phai·ToolSpace `Q5_K_M.gguf` 두 파일 모두 HF 크기와 일치한다. `bg_56`은 예상 SHA-256을 모두 검사한 뒤에만 `~/Models/` 최상위로 옮기고 기존 파일은 덮어쓰지 않는다. 이어서 DFlash2 없이 `-c 262144`, Q8의 비추측 조건과 같은 입력·KV 설정으로 모델을 하나씩 측정한다. 해시·이동·생성 결과는 작업 로그에서 확인해야 한다. Q8과 기존 `.part`는 건드리지 않았다.
- `bg_56` 정상 완료. 두 Q5_K_M 파일의 SHA-256이 일치했고 `/Users/me/Models/`로 옮겨진 것도 확인했다. 캐시 없이 입력 261,113토큰, 단일 262,144 창, DFlash2 끔 조건에서 ToolSpace는 첫 토큰 829.10초·생성 16.40 tok/s(같은 Q8 924.44초·14.95), Phai는 첫 토큰 902.00초·17.33 tok/s(같은 Q8 897.69초·16.48)였다. 둘 다 코드 회수 3/3 엄격 일치, 295토큰 생성 후 stop, 40 tok/s 기준 미달. 결과는 `~/Models/q5m-262k.0ay6Wm/`의 `{toolspace-plain,phai-tuned}.json`에 보존했다. 구성마다 1회씩이고 OMP 증분 턴은 측정하지 않았다.
- Splash 앱 1.7.0의 `serve-8000.json`에서 앱 로드 실패 원문 `GGUF metadata does not match the target: rope.scaling.type yarn (expected none)`을 확인했다. Phai의 YaRN GGUF와 맞는 증상이다. 일반 GGUF 미지원이 아니다. 별도 loopback 서버 50777에서는 같은 ToolSpace Q5_K_M 파일이 DFlash2 초안과 262,144 한도로 로드돼 `OK`로 응답했다. 앱/운영 설정/가중치는 수정하지 않았다.
- Splash 동일 261K 콜드 입력 벤치: `~/Models/splash-262k.BeVFkR/`. 첫 요청은 llama.cpp 전용인 `parse_special:false`를 Splash 토크나이저에 보내 400으로 끝났다. 그 필드를 빼고 `bg_63`으로 다시 시작했다. `comparison.json`이 남기 전까지 장문 성능은 미확인이다. 이 비교는 엔진과 함께 추측 디코딩 설정도 달라서 순수한 엔진 단독 차이가 아니다.
- `bg_63` 완료. M5 Pro Splash 1.7.0 ToolSpace Q5_K_M+DFlash2, 최대 262,144, 실제 입력 261,113, cache 0: 첫 토큰 297.84초, prefill 877.13 tok/s, 생성 78.73 tok/s, 코드 회수 3/3 엄격 일치. 생성은 300토큰 상한에 도달했다. 같은 GGUF·같은 입력의 llama.cpp 비추측은 첫 토큰 829.10초·생성 16.40 tok/s. KV 구현이 서로 다르고 추측 디코딩도 포함된 운영 구성끼리의 비교다. 단회 측정. `~/Models/splash-262k.BeVFkR/comparison.json`에 보존했다. 사용자 앱 설정은 수정하지 않았다.
- 사용자 요청으로 M5 Pro APFS에 `/Users/me/Models/Phai-A1-35B.{Q5_K_M,Q8_0}-no-yarn.gguf`를 만들었다. APFS 복사본에서 `qwen35moe.rope.scaling.{type,factor,original_context_length}`만 제거하고 중립 패딩 메타데이터로 텐서 오프셋을 유지했다. 두 파일의 텐서 테이블·가중치 바이트를 원본과 전수 비교해 통과했다(`bg_67`). 원본 파일 수정이나 재다운로드는 없다. Splash 1.7.0의 별도 사전 검사 `bg_69`가 진행 중이다. 운영 Splash 포트 8000이 가동 중이라 모델 교체와 장문 추론은 하지 않는다.
- `bg_69`에서 두 파일 모두 설치된 Splash 1.7.0의 `install.local`과 네이티브 모델 검사를 통과했다. 262,144 기본 컨텍스트 메타데이터는 그대로 유지했다. 포트 8000 운영 모델을 보호하려고 실제 Phai 로드·262K 생성과 정확도는 측정하지 않았다.

### M5 Pro Q8 비교 (2026-11-20)

- 대상: M5 Pro 64 GiB의 Phai-A1-35B Q8_0(no-YaRN)과 ToolSpace-35B Q8_0. 둘 다 Splash+DFlash2·262,144 토큰 고정. 기존 Splash 포트 8000과 기존 모델 선택은 수정하지 않았다.
- 두 Q8 모두 OMP 격리 프로필·Hermes에서 실제 응답을 확인했다. 기본 OMP 프로필로 Phai를 짧게 호출하면 입력이 257,989토큰이었고 격리 프로필에서는 두 모델 모두 196토큰이었다. 기본 프로필은 변경하지 않았다.
- Phai / ToolSpace: 단독 짧은 생성 중앙값 91.65 / 96.49 tok/s, 같은 모델에 2요청을 보내도 각자 60 tok/s를 넘었다. 실제 입력 255,201토큰·캐시 0에서 모두 5/5 회수. 첫 토큰 322.91 / 311.97초, 이후 84.18 / 77.30 tok/s. 콜드 합성 단회 측정이라 1M·증분 턴·장기 코딩 정확도까지 보장하지는 않는다.
- 추가 검증: 의존 그래프·업데이트 경합 0/2 / 2/2. Kotlin은 둘 다 추론 켬에서 코드가 없었다. 추론 끔에서는 Phai가 정렬을 빠뜨렸고 ToolSpace는 컴파일에 실패했다. 단문 정답 검증 보조로는 ToolSpace를 우선한다.
- 주요 결과 파일의 지표/정답을 확인했다. `bg_107`의 셸은 양쪽 suite가 끝난 뒤 실행 중 파일이 갱신된 영향으로 끝부분에서 구문 오류를 냈다. 지금은 `bash -n`을 통과한다. Kotlin 대조 `bg_121`과 결과 집계 `bg_117`은 정상 종료. 사용자의 모델 파일과 Splash 포트 8000은 변경하지 않았다.

### Flash Next 같은 조건 비교 (2026-11-21)

- M5 Pro 64 GiB의 기존 `SC117/Qwen3.8-Flash-Next-GSQ-RCO-abliterated-GGUF:IQ2_XS` 2개 shard(68,465,153,504 bytes)와 모델에 맞는 `incoai/Qwen3.8-Flash-Next-DFlash2`를 사용했다. 별도 Splash 1.7.0 loopback 18190에 text-only, 262,144 한도, disk cache 0으로 로드했다. 운영 :8000은 미가동 상태였고 설정은 변경하지 않았다. 기존 Q8에 활성 요청이 없을 때 Splash의 공식 memory release로 가중치만 내려 두었고 Q8 라우터와 기존 모델 파일은 보존했다.
- `bg_136` 정상 완료. Flash Next 짧은 생성 중앙값 126.09 tok/s(3회), 동시 요청 98.70/89.57, 의존성·경합 2/2. Kotlin 추론 끔 607/607, 켬은 최종 코드 없음. 동일 255,201 입력·캐시 0에서 5/5, 첫 토큰 243.17초와 생성 105.71 tok/s. 40,932·123,028 입력에서는 두 Q8보다 첫 토큰이 늦었다.
- 좁고 검증 가능한 Kotlin 작업에는 추론을 끈 Flash Next를 우선한다.
- 벤치 전용 :18190 인스턴스만 정상 종료했다(`bg_140`, `bg_134`). 운영 :8000 설정과 Q8 라우터/가중치 원본은 바꾸지 않았다. 이번 비교는 Splash와 과제는 같지만 양자화·DFlash2 체크포인트가 서로 다른 구성의 비교다.

### Flash Next IQ3_S 및 Inkling 2 Mini (2026-11-21)

- M5 Pro에 Flash Next IQ3_S가 없어서 IQ2_XS와 같은 SC117 변형/리비전의 `IQ3_S`를 골랐다. 모델은 총 83,863,586,496 bytes이고 기존 IQ2_XS와 같은 28,800,138,432 bytes shard는 재사용한다. 디스크 28 GiB로는 부족해서 사용자 승인을 받아 `~/.Trash/Flash-Next-Q2_0.0oJXJE/`의 기존 Q2_0 두 shard와 해당 `.done`만 영구 삭제했다. `df`에서 90 GiB 가용을 관측했다. 다른 휴지통 항목과 운영 모델은 보존했다.
- `bg_148`: M5 Pro HF 캐시로 IQ3_S 고유 shard 다운로드(55,063,448,064 bytes, 이어받기). 양쪽 SHA-256을 검증한 뒤 snapshot 경로에 연결할 예정이다. `bg_155`: `~/Models/Inkling-2-Mini-GGUF`에 공개 GGUF `UD-Q8_K_XL`, DSpark Q8, 공식 가이드가 지정한 Unsloth llama.cpp Metal 빌드 `b12588-mix-c0c3de8` 다운로드. 두 다운로드는 공간을 동시에 예약해 최소 12 GiB를 남긴다.
- Flash IQ3_S는 기존 Splash 1.7.0과 같은 Qwen DFlash2로 잰다. Inkling은 루프를 지원하는 llama.cpp + DSpark가 필요해 엔진이 다르다고 따로 표시한다. 두 모델을 동시에 로드하지 않는다. 다운로드와 실제 로드는 아직 완료를 확인하지 못했다.
- `bg_155` 정상 종료: Inkling 가중치·DSpark·macOS 엔진 3개 SHA-256 일치. `bg_163`의 18192에서 모델 ID와 262,144/2슬롯을 확인했다. Inkling에서 추론을 끌 때는 native `reasoning_effort=0.0`과 `reasoning_budget_tokens=0`을 쓴다(`enable_thinking`만으로는 템플릿의 추론 경로가 닫히지 않는다). 실제 추론 응답을 본 뒤 `bg_169`에서 같은 시험을 시작했다. Inkling은 tokenizer가 달라 합성 입력 텍스트가 같아도 토큰 수가 다를 수 있다.
- 정리 후보: `Swift-1.5-Qwen3.8-Flash-Next-Q2_0`의 미완료 8개(89.24 GiB)는 완성 가중치도 활성 참조도 없다. `lily-q4-xl` 99.59 GiB는 다른 완성 가중치다. 둘 다 보존하며 추가 영구 삭제 권한은 받지 않았다.
- `bg_148` 정상 종료: IQ3_S 두 shard SHA-256 일치, HF 캐시 `snapshots/90a3350cd800ec1fe0d1660a38414ad9e985782f/IQ3_S`, 양쪽 다운로드 완료 직후 가용 17 GiB. Inkling 벤치(`bg_169`)가 끝나기를 macOS 프로세스 이벤트로 기다렸다가 `bg_170`에서 그 벤치 인스턴스만 종료하고 IQ3 벤치를 시작할 예정이다.
- Inkling 벤치가 끝난 뒤 그 인스턴스만 정상 종료했다(`bg_169`, `bg_163`, `bg_170` 모두 종료). 짧은 중앙값 26.91 tok/s, 동시 17.22/18.92, Kotlin 추론 끔 607/607, 장문 0/5(37,038·111,373·230,646토큰, 동일 320 출력 한도). IQ3_S는 `bg_171`에서 Splash 262,144 모델 로드를 마쳤고 `bg_172`에서 smoke 및 동조건 벤치를 시작했다. 운영 모델·Swift 미완료 파일은 보존했다.
- IQ3_S 벤치 `bg_172`가 끝났고 벤치 전용 Splash `bg_171`도 정상 종료했다. Splash 1.7.0 + 같은 DFlash2 + 262,144, KV SSD 캐시 끔·expert SSD 스트리밍 auto. 짧은 중앙값 89.65 tok/s, 동시 69.94/64.91, 255,201 입력 5/5·101.93 tok/s·TTFT 269.787초, Kotlin 추론 끔 607/607. 실측상 일상 코딩은 IQ2_XS 추론 끔을 유지하는 편이 맞다. 운영 서버 설정·모델은 그대로 두었다. 정리 대상으로 제시한 Swift 미완료·Inkling은 추가로 삭제하지 않았다.
- 후속 Inkling Q3 비교: `bg_173`에서 M5 Pro의 `~/Models/Inkling-2-Mini-GGUF/Inkling-2-Mini-UD-Q3_K_XL.gguf`를 이어받기로 다운로드한다. 13,631,778,016 bytes, HF `ae9327c5fbc7333116ba32eee78bb5d2bbefae4f`이고 SHA-256 검증 전에는 `.part`로 둔다. 기존 Q8은 보존하며 다운로드 뒤 약 5 GiB가 남을 것으로 예상한다. 같은 llama.cpp + DSpark + 262,144 + 2슬롯에서 Q8→Q3→Q8→Q3 순으로 번갈아 양자화별 단일 5회와 동시 요청, Kotlin 추론 끔을 비교할 예정이다. 별도 청소나 운영 모델 설정 변경은 없다.
- `bg_173` 종료: Inkling Q3_K_XL 해시 일치, 다운로드 후 M5 Pro 가용 5.3 GiB. `bg_174`는 로컬 `mkdir` 경로 문제로 벤치 시작 전에 끝났다. `bg_175`에서 Q8→Q3→Q8→Q3 비교를 시작했다.
- `bg_175` 완료, 벤치 포트 종료도 확인했다. Inkling Q3 34.30 vs Q8 27.08 tok/s 단일 중앙값(각 5회, +26.66%), 동시 요청 20.20–21.42 vs 17.10–19.22 tok/s. 둘 다 Kotlin 607/607. Q3 표본이 모두 40 미만이라 속도 기준 미달 판단은 그대로다. Q3 장문은 실행하지 않았다. 모델은 지우지 않았고 M5 Pro 가용은 5.3 GiB다.

### Inkling 2 Mini Q4 최적화 (2026-11-21)

- 목표: M5 Pro 64 GiB에서 Q4 단일 요청으로 실출력 40 tok/s 이상을 재현한다. 컨텍스트 설정 262,144를 유지하고 동시 요청은 따로 요청당 속도·Kotlin·장문 품질을 확인한다. 짧은 속도는 앞서 쓴 Kotlin/Java/Swift 체크리스트 프롬프트로 900토큰을 생성해 다시 측정한다.
- 사용자 승인을 받아 Swift Q2_0 `.incomplete` 8개(95,818,874,880 bytes)만 삭제했다. 완성 GGUF와 열린 파일이 없는 것을 확인한 뒤 실행했다. `bg_176`: Unsloth의 `UD-Q4_K_XL`과 속도 우선 `UD-IQ4_XS`를 기존 Model 경로에 이어받고 SHA-256을 검증하는 중. `bg_177`: 대체용 `mlx-community/Inkling-2-Mini-oQ4e-mtp`와 oMLX 0.8.2 공식 DMG를 별도 벤치 경로에 받으며 검증하는 중. 다른 기존 가중치와 운영 설정은 그대로다.
- Unsloth B12588에서는 M5 Metal tensor API가 이미 켜져 있다. DSpark host copies가 소스·실행 로그에 나타난다. 조정할 때는 sampler/KV 변경을 구분해 기록한다. AC와 기본 power mode를 확인했다. 시스템 설정은 변경하지 않았다. oMLX 공개 39.5 tok/s는 4K 사례라 262K 실측 증거가 아니다.
- `bg_181` 완료: Q4_K_XL B12588에서 17개 설정 예비 시험(480 생성 토큰, 설정당 2 프롬프트). 최고 n-gram 30.61, no-draft 29.99, DSpark 최대 3은 29.95, 최대 7은 24.13 tok/s. DSpark+Q4 KV는 최종 답변이 비어서 제외했다. 그래프 옵션·배치·스레드·슬롯 축소는 40 미달. `bg_187`은 추가 sampler/KV 비교, `bg_188`은 BF16 DSpark 준비.
- 빌드 `e94fed7`은 레시피 브랜치로 확인돼 새 엔진 비교에 쓰지 않는다. `bg_186`에서 upstream b12606에 실제 Inkling pin(dual-layout, scale fix, DSpark, attention)을 따로 적용해 빌드했다. 기존 앱·엔진은 교체하지 않았다. EXO의 M5 Max/Ultra 홍보 수치는 Mini가 포함된 공개 릴리스/브랜치를 찾지 못해 이번 실측에 넣지 않았다.
- `bg_176` 완료: `UD-Q4_K_XL` 17,629,759,456 bytes, `UD-IQ4_XS` 15,733,755,232 bytes 모두 SHA-256 일치. `bg_187` 및 `bg_190` 종료: 기존 B12588 총 34개 설정에서 최고 중앙값은 IQ4_XS DSpark 3의 31.76 tok/s, 성공 32개. Q4 KV 양쪽 압축은 smoke 실패 2회, V만 Q4는 12.39 tok/s라 점수 우선순위에서 제외했다. BF16 draft와 CPU draft도 개선이 없었다.
- `bg_186`에서 Inline Metal patched build `99470dd137`, tree `f5d76b4acdf738cbffdeaba640a7e53d34c3623b`를 생성하고 실행 파일을 확인했다. `bg_191`에서 GGUF 2개를 새 엔진으로 차례로 비교한다. `bg_192`는 독립 quant `ggml-org`의 `IQ4_NL` 17.63 GB 다운로드. `bg_177`은 oMLX 가중치·DMG를 준비하는 중이다. 시스템이나 운영 모델 설정은 변경하지 않았다.
- `bg_177`/`bg_193`: `oQ4e-mtp` 16,873,807,686 bytes, 가중치 SHA-256과 소형 git blob 해시, oMLX DMG SHA-256·코드 서명·CLI 버전 0.8.2 확인. 앱은 설치하지 않고 읽기 전용 마운트에서 실행한다. `bg_194`는 진행 중인 Metal 시험이 끝나면 oMLX 시험을 실행한다.
- `bg_194` 첫 성공 후보 `mlx-adapt`: 동일 M5 Pro의 oMLX 0.8.2 / oQ4e-mtp / adaptive DSpark(block 8, 최대 7) / 2슬롯 / 262,144 확인. 처음 두 480토큰 예비 요청은 실제 본문이 477토큰씩이었고 43.10/45.98 tok/s가 나왔다. 서버도 42.82/45.63 tok/s·reasoning 0을 기록했다. 최종 900토큰 5회·동시·Kotlin·긴 입력 검증은 아직이다.
- `bg_191` 종료: 새 패치 엔진 14개 예비 시험의 최고 중앙값이 20.42 tok/s로 기존 B12588보다 느려 선택하지 않았다. `bg_194` oMLX 11개 예비 시험 완료: adaptive+affine8 44.84, adaptive 기본 44.54, 고정2 44.33, draft 끔 41.54 tok/s. `bg_195`에서 adaptive 기본/affine8 각각 900토큰 5회, 동시 2쌍, 상위 후보 Kotlin, 약 37K·255K 합성 키 회수를 차례로 검증한다.
- `bg_195` 완료: oMLX `oQ4e-mtp` + 적응형 DSpark 단문 900토큰 5회 실출력 중앙값 46.70 tok/s(43.74–52.77), 추론 0. 동시에는 요청당 약 25.3 tok/s. Kotlin은 607/607, 37,038토큰 회수는 5/5. `bg_196`의 254,634 입력은 기본/affine8 모두 메모리 가드가 거부했다. [oMLX v0.8.2 scheduler](https://github.com/jundot/omlx/blob/v0.8.2/omlx/scheduler.py)는 Inkling 복합 KV를 affine 대상으로 허용하지 않는다. 안전 가드는 유지하고 GGUF 255K 검증을 따로 진행한다.
- `bg_192` 제한 시간이 지난 뒤에도 원격 쓰기 프로세스가 남아 있어 `bg_198`과 파일 끝부분이 겹쳤다. `bg_200`에서 그 프로세스만 종료하고 2.60 GB 끝 범위를 다시 받아 전체 SHA-256 `cbdf3fa9dc50a4124977980f37da4f1fa764b0cfe800d275cd43d26ce2a81af4`, 17,627,940,768 bytes를 확인했다. `bg_197`은 B12588 + IQ4_XS + Q8 KV·1슬롯·초안 끔으로 255K 과제를, `bg_201`은 전용 터널 종료 뒤 IQ4_NL의 5개 단문 구성을 비교한다.
- `bg_197` GGUF 255K는 254,634 입력을 잘림 없이 처리했지만 4,131.91초 뒤에도 가시 답변이 없어 0/5. 서버 내부 생성 14.20 tok/s는 답변 속도가 아니다. `bg_201` IQ4_NL 5개 구성: B12588은 `inkling2_loop` 미지원, 패치 빌드는 smoke 무응답. `bg_203`에서 파서를 꺼도 특수 마커만 반복했다. `bg_202`/`bg_204` 공식 upstream `19bc41d` Metal 빌드도 IQ4_NL smoke 3개 구성 모두 가시 답변이 없었다. 추천은 oMLX adaptive 단문 1요청이고 262K 실제 작업에는 부적합하다. 운영 등록 없이 별도 벤치 포트에서 시험했다.

### Flash Next Q4 후보 · Lily XL (2026-11-23)

- 같은 `SC117/...GSQ-RCO-abliterated-GGUF@90a3350c`에는 IQ2_XS/IQ3_XXS/IQ3_S/Q2_0만 있다. `mtp-...-Q4_0.gguf`는 보조 헤드다. SC117의 별도 `UD-IQ4_XS`는 다른 Unsloth 계열로 93,672,359,738 bytes이고 기존 IQ2/IQ3와 해시가 같은 shard가 없다. M5 Pro의 가용 24,999,104 KiB, 외장 볼륨 없음. 기존 모델·캐시는 제거하지 않았다.
- M5 Pro의 기존 Lily XL은 원본 Qwen 변환이고 safetensors 55/55와 총 106,905,155,192 bytes를 확인했다. 같은 SC117의 비트 대조군은 아니다. 로컬 Lily 바이너리에 저메모리 expert-streaming 옵션이 있어 loopback 18193, 262,144·48 GB 프로세스 한도·Q8 KV·MTP 2·한 요청·프리로드/SSD 세션 캐시 끔으로 따로 실행한다(`bg_7`). 운영 설정과 가중치는 유지한다. 단문 5회와 Kotlin을 먼저 보고 기준을 통과하면 장문을 같은 입력으로 시험한다.
- `bg_7`·`bg_8`은 포트/라우터 사전 검사에서 중단돼 Lily 적재·생성은 실행되지 않았다. Phai 라우터가 등록된 상태였지만 Splash `/status`의 `weights.released=true`, `active_requests=[]`와 약 1.19 GB 실할당을 확인했다. 사용자 요청이 저장소 조사로 바뀌어 재시도나 삭제는 하지 않았다.

### M5 Pro 저장소 조사 (2026-11-23)

- APFS 994.6 GB 중 969.3 GB 사용, 25.3 GB(23.55 GiB) 가용. `du`의 주요 경로: `~/Models` 468.93 GiB, HF 캐시 163.55 GiB, `~/WorkSpace/AI/models/Edge0-145B-q3k` 98.90 GiB, Kapitsa Flash Next 패키지 64.80 GiB, 이전 27B 벤치 휴지통 48.86 GiB, Splash prefix-cache 23.53 GiB. APFS clone/shared extent는 중복 계상될 수 있어 전부 합산하거나 삭제 시 확보량으로 보지 않는다. Data 볼륨 스냅샷 없음. 사용자가 재확인을 요청해 삭제 승인 폼은 완료되지 않았다.
- 벤치 운영 FQN Q2는 SC117 `IQ2_XS` 타깃 68,465,153,504 bytes + `incoai` DFlash2 draft 1,206,140,008 bytes다. Swift가 아니다. 이전 SC117 `Q2_0`은 별도 타깃이고 로컬 가중치가 없다. `ukisai/Swift-1.5` Q2_0 로컬 디렉터리와 HF 캐시에 큰 가중치·미완료 blob이 없다. IQ2/IQ3는 n-gram 28,800,138,432-byte shard 하나를 공유한다.

### M5 Pro 승인 정리 (2026-11-23)

- 사용자 승인: DFlash2 보존, Edge0 가중치뿐 아니라 커밋하지 않은 수정과 로그가 있는 소스 저장소도 영구 삭제. 보존 대상이 아닌 모델·미완료 파일, HF의 IQ3_S를 포함한 다른 모델과 xet 캐시, Kapitsa 캐시·테스트 폴더, 사용자 휴지통 항목까지 총 74 경로를 `bg_12`에서 삭제했다. 파일이 제거된 Phai/ToolSpace 전용 Q8 라우터만 정상 종료했다. 모델 벤치 자료·엔진과 HF 인증 토큰은 보존했다.
- 삭제 직전/직후 `df -k` 가용 47,199,124 / 776,313,076 KiB로 695.34 GiB를 확보했다. HF에는 IQ2_XS 두 shard, 실제 Splash IQ2 선택에서 참조하는 SC117 vision projection, 전용 DFlash2와 관련 메타데이터만 남겼다. 링크 해석·inode·크기 불변과 빈 휴지통을 확인했다. `bg_13`의 별도 Splash 포트에서 IQ2_XS+DFlash2·262,144 로드와 `17×23` → `391` 정상 응답을 확인하고 서버를 종료했다. OMP·Hermes의 삭제된 모델 등록은 수정하지 않았다.

### SC117 Flash Next UD-IQ4_XS · M5 Pro Splash (2026-11-23)

- 사용자 요청: 보존한 IQ2는 운영 상태 그대로 두고 SC117의 Unsloth 기반 Q4를 같은 Splash·DFlash2·262,144와 같은 과제로 실측한다. GSQ-RCO IQ2의 단순 양자화 대조가 아니다.
- `bg_15`: M5 Pro `~/Models/SC117-Flash-Next-UD-IQ4_XS/`에 `SC117/Qwen3.8-Flash-Next-abliterated-UD-GGUF@2eb0ef18bfb05164030b5559539bc1e183fa977f:UD-IQ4_XS` 4 shard·93,672,359,738 bytes 전송 시작. 원격 nohup PID 93246, `download-run.1KZaal.log`. 단일 파일 잠금으로 겹쳐 쓰기를 막고 `.part`에서 이어받으며 SHA-256이 일치하면 게시한다. 운영 모델·캐시는 그대로.
- `bg_16`: SHA-256 네 개가 통과하고 안전한 RAM 여유가 생기면 별도 loopback 18193에서 Splash 1.7.0을 text-only로 실행한다. `:8000` 서버는 중지·변경하지 않고 다운로드 이후 최대 90분 동안 메모리 여유를 기다린다. 기존 DFlash2와 262,144, SSD 프롬프트 캐시 끔. 고정 smoke를 통과하면 기존 단문·병렬·Kotlin·동일 합성 장문 벤치를 실행한다.
- `bg_15` 정상 완료: 네 조각 93,672,359,738 bytes, SHA-256 전부 일치. `bg_16`의 `Q4_INPUTS_VERIFIED` 통과. M5 Pro wired가 42.49 GiB라 안전 대기 중이고 Q4 적재·실측은 아직 없다.
- 사용자가 직접 앱 로드를 요청해 `bg_16` 격리 런처만 종료했다. 이후 Splash 운영 `:8000`에서 실제 API ID `local/SC117-Flash-Next-UD-IQ4_XS`, text-only·262,144·Metal 정상을 확인했다. OMP `~/.omp/agent/models.yml`, Hermes 기본과 `omh-tui` 프로필의 `m5pro`에 해당 ID만 추가하고 기본 모델은 유지했다. OMP 실제 모델 목록과 두 Hermes YAML의 context를 확인했다. `bg_19`가 사용자가 띄운 서버에서 `17×23` → `391`을 확인하고 공통 벤치를 백그라운드에서 실행한다. 별도 서버를 띄우지 않으며 기존 모델 설정과 API 키는 변경하지 않는다. 시작 시 `/status`에 PLE와 expert SSD 스트리밍, Metal 실할당 51.54 GB가 기록됐다.
- `bg_19` 중간 실측: 단문 3회 중앙값 76.40 tok/s(72.50–96.18), 동시 두 요청 62.25/50.36 tok/s. 정답형 2/2, Kotlin 추론 끔 607/607, 켬은 2,500토큰 안에 코드가 없어 실패. 동일 콜드 입력 40,932/123,028/255,201토큰 모두 5/5, TTFT 40.874/141.694/325.178초, 생성 71.21/89.46/61.36 tok/s.
- `bg_19` 종료 0. 사용자가 띄운 Splash의 종료 시점 요청 111/111 완료·오류 0. Splash 서버는 변경하지 않았고 SSH 터널만 종료했다. 앱의 Q4 target 4개·기존 DFlash2 링크가 일치하는 것도 확인했다.

### Flash Next Q5-PLE4 · M5 Pro Splash

- `bg_20`: `Vardaan97/Qwen3.8-Flash-Next-Splash-GGUF@e20868ef27d5c2ecd19fe66e7403b2e7d8249f50:Q5-PLE4`, 8 shard 121,414,092,032 bytes를 M5 Pro `~/Models/Flash-Next-Q5-PLE4/`에 직접 이어받기 시작했다. 원격 nohup PID 14112, `download-run.nlu6QD.log`; 크기·SHA-256을 통과하면 게시한다. 128 GB에서 Splash 호환이 확인된 Q5 몸체+IQ4_NL PLE 빌드이고 64 GB 실측은 아직 없다. SC117에는 Q5가 없다. 운영 IQ4와 보존 IQ2는 변경하지 않는다.
- `bg_21`: 검증이 끝나면 `~/Models/Flash-Next-Q5-PLE4/Splash/`에 같은 접두사를 단 심볼릭 링크 8개를 만든다(디스크 복제 없음). 설치된 Splash 1.7.0의 로컬 직접 선택은 원본 이름의 7+1 분할을 서로 다른 대상으로 판단하지만 같은 접두사 8개는 허용한다. 실행 중인 `:8000` Splash가 사용자의 Stop으로 종료되고 wired가 12 GiB 미만이면 별도 포트 18195에서 Q5·기존 DFlash2·262,144로 적재한 뒤 공통 벤치를 실행한다. 같은 Kotlin·합성 장문 입력을 준비했다. Q5가 활성화되기 전에는 기존 앱 서버나 시스템 Metal 메모리 한도를 변경하지 않는다.
- `bg_20` 완료: 121,414,092,032 bytes, 8개 SHA-256 일치. `bg_21`에서 정규화 심볼릭 링크 8개를 확인했다. `:8000` 미실행과 2.43 GiB wired를 확인한 뒤 18195 격리 Splash 적재를 시작했다. 생성 속도·장문 결과는 아직 없다.
- `bg_21` Q5 smoke 통과: API `local/Flash-Next-Q5-PLE4`, 262,144, `17×23` → `391`/stop, Metal 정상, int8 KV, 실할당 50.01 GB. 전문가 메모리 cap 41.40 GB, PLE 테이블 28.80 GB SSD 스트리밍. 이어서 같은 본 벤치를 실행하는 중이다.
- `bg_21` 종료 0. 격리 Splash 18195의 111/111 요청 완료·오류 0, 종료 후 해당 포트가 비어 있는 것도 확인했다. 단문 중앙값 54.49 tok/s, 동시 2요청 35.51/36.08 tok/s로 미달. 실제 255,201 입력에 5/5, TTFT 338.78초, 생성 73.69 tok/s. Kotlin 추론 끔 607/607, 켬 미통과. Q5 파일은 M5 Pro `~/Models/Flash-Next-Q5-PLE4/Splash/`(심볼릭 링크)로 유지하고 기본 모델 설정은 바꾸지 않았다.

### Inkling-2-Mini-oQ4e-mtp · M5 Pro oMLX (2026-11-24)

- oMLX 0.8.3 운영 `m5pro.example.ts.net:8001/v1`. 8000에서 8001로 옮긴 사용자 설정은 그대로 둔다. 체크포인트와 `/v1/models`의 기본 컨텍스트는 1,048,576토큰. 양쪽 OMP의 oMLX 모델 등록만 32,768에서 262,144로 고치고 모델 목록에서 확인했다. 자동 compaction은 유지했다.
- oMLX 로그 분리: 기존 Orca 탭의 50K 콜드 요청은 첫 토큰까지 36~51초였다. 캐시 이후에는 반복된 `sl suggest_flow` 도구 호출이 전체 대기 시간을 늘렸다. 31토큰 직접 요청은 5.63초에 끝났다.
- 운영 oMLX 내장 Code (Mixed) 벤치, 순차 단일 요청·384토큰 생성·외부 게시 없음: 4K/64K 생성 tok/s는 모델 기본 50.0/26.9, adaptive depth 5는 48.6/34.0, fixed depth 4는 46.0/32.1이다. 장문 목표에 맞춰 adaptive depth 5를 선택했다. 64K 콜드 TTFT는 기본 78.3초, depth 5 79.8초로 나아지지 않았다. 조건당 1회 결과이고 262K 생성 속도·품질 벤치는 하지 않았다.
- 운영 모델에 `mtp_adaptive_max_depth: 5` 적용. DSpark 로드 로그 `depth=5 adaptive=True`, MagicDNS 직접 요청 `2+2` → `4`(1.22초), 실제 OMP 설정을 쓰는 새 print 세션의 `4`와 해당 compaction 경고가 없는 것을 확인했다. 열려 있던 OMP 프로세스는 다시 실행해야 새 모델 등록을 읽는다.
- 진단 함정: OMP v19.1.1에서 `--no-tools`는 내장 `eval`만 끄고 MCP는 유지할 수 있다. 로컬 수신 테스트에서는 MCP 도구 스키마가 804,050바이트였고 실제 서버 로그에서는 373,160토큰 요청이 관측됐다. 같은 구성에서 내장 도구를 켜면 스키마 29,561바이트, REA 직접 노출 0개였다. MCP 전역 설정은 변경하지 않았다.

### Ternary Bonsai 2.5 27B · M5 Pro 엔진 비교 (2026-11-25)

- 경로 `~/Models/Ternary-Bonsai-2.5-27B/`: `gguf/…PQ2_0-mtp.gguf`(HF `28a7093c`), `mlx/`(HF `aa432fd0`), `llama/`(Prism llama.cpp `prism-b12178-03ec600`). SHA-256 전부 일치. MLX venv는 uv Python 3.13(`.venv`)이다. Splash 번들 Python으로 만든 venv는 Team ID 서명 불일치로 mlx 로드에 실패했다.
- 운영 Splash `:8000`(Inkling-2-Mini UD-Q4_K_M)은 `/v1/memory/release`로 가중치만 내렸다. 벤치 중 외부 요청 때문에 1회 자동 복원됐다(`restores: 1`). 끝난 뒤 다시 release했다. API 키는 서버 프로세스 env `SPLASH_API_KEY`에 있다.
- 벤치 `bench/run.sh`·`bench/*.json`: 격리 포트 18196, 한 엔진씩 로드, temp 0·thinking off, 3프롬프트×3회·400토큰, 10,527토큰 prefill, `17×23`·`is_prime` 실행 검사.

| 엔진 | 생성 중앙값 tok/s | prefill tok/s | 정답 |
|---|---:|---:|---|
| Splash 1.7.2 PQ2_0 + `incoai/Qwen3.8-27B-DFlash2` | **118.96** (98.9–155.3) | 514.1 | 2/2 |
| Prism llama.cpp PQ2_0 + MTP(n_max 1, p 0.6) | 35.76 | 355.3 | 2/2 |
| Prism llama.cpp PQ2_0 plain | 26.26 | 335.8 | 2/2 |
| MLX pack + MTP head | 28.65 | 373.8 | 1/1 |
| MLX pack plain | 26.97 | 378.6 | 1/1 |

- Splash+DFlash2가 차선(llama MTP)보다 약 3.3배 빠르다. 앱 운영 로드·OMP 등록·장문/에이전트 품질은 시험하지 않았다. 조건마다 단회 세션이다.

### Bonsai와 Unsloth Inkling 장기 도구 비교

- [Astra 출제·채점기](bonsai-inkling-agent/astra.py), [40쪽 원장 마감 문제](bonsai-inkling-agent/journal.py). M5 Pro의 Splash 1.7.2, 모델별 DFlash2, 텍스트 전용, 262,144 한도. Unsloth `Inkling-2-Mini-UD-Q4_K_M.gguf` 로컬 SHA-256이 공식 `78fcedcf…e5834ae`와 일치했다.
- 중단 전 결과는 보존하고 M5 Pro `~/Models/astra-resume.IbPEgI/`에서 미완료 사례만 실행했다. [장문·도구·동시 요청 결과](bonsai-inkling-agent/RESULTS.md). 40쪽 마감은 출력 상한 8,192에서 Inkling 기본·보강 모두 8/8, Bonsai 모두 4/8. 약 246K 장문은 양쪽 모두 6/6이지만 Inkling은 답변 예산을 늘려야 했다.
- [실제 OMP 호출·코딩·개인 보고 결과](bonsai-inkling-agent/omp-coding/RESULTS.md). 작성자 `me`의 이번주/다음주만 대상으로 한 합성 한 주. 두 모델 모두 개인 보고 8/8, 코드 숨은 검사 20/20. OMP 코딩 두 과제는 Bonsai 494초, Inkling 158초. 실제 프로젝트 데이터로는 검증하지 않았다.
- 같은 문제로 Splash 직접 호출과 OMP를 24회 비교한 결과를 추가했다. 코딩 2회에서 Bonsai 직접 0/20(두 번 모두 추론만 출력), OMP 20/20. Inkling은 두 경로 모두 20/20, 평균 16.72→42.25초. 3회 연쇄 조회는 정확도 동률, Bonsai 11.45→89.01초, Inkling 6.50→6.02초. [상세·원본](bonsai-inkling-agent/omp-coding/RESULTS.md). 운영 OMP 카탈로그에 Bonsai PQ2_0을 추가했다. 운영 Splash가 실제로 광고한 모델은 Inkling이었다.
- [16,384 출력 상한 대조](bonsai-inkling-agent/omp-coding/RESULTS.md#코딩-출력-상한-8192--16384): Bonsai 직접 코딩 0/20→20/20. OMP는 코드만 추출하면 두 번 모두 통과하지만 한 번은 출력 형식을 어겼다. Inkling은 두 경로 모두 20/20을 유지했다. 운영 설정 미변경, 시험 8회 모두 정상 종료.
- M5 Pro 64 GiB 격리 Splash에 Bonsai `--max-context 524288` 적용: [실제 상태](bonsai-inkling-agent/omp-coding/bonsai-window-status.json)에서 YaRN factor 2, 원본 262,144, 유효 창 524,288을 확인했다. [32,768 출력 상한 요청](bonsai-inkling-agent/omp-coding/bonsai-window-probe.json)은 입력 417·출력 2,821(추론 2,610)·24.25초·코딩 10/10. 한 요청의 512K KV는 계산값 16.25 GiB이고 피크 실측이 아니다. 491,520 입력 품질과 실제 32,768 생성·동시성은 미검증이고 운영 설정은 바꾸지 않았다. 100만 목표를 중단한 과거 벤치는 DaisyRose의 누적 825,331 입력·13턴이지 Bonsai 단일 창이 아니다.
