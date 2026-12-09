# Colima에서 Orca Slack 봇 격리 실험

M5에서 돌아가는 로컬 모델을 Slack으로 쓸 수 있는지, 봇에 M5의 홈 디렉터리나 기존 Orca를 노출하지 않고도 되는지 확인했다. 봇은 별도 Colima VM에 넣고, 모델은 기존 Splash에서 계속 실행했다.

```mermaid
flowchart LR
    Slack[Slack] <--> Cloud[Orca Cloud]
    subgraph M5[M5]
        subgraph Guest[전용 Colima VM]
            Bot[컨테이너: orca-ide serve + OMP]
        end
        Splash[호스트: Splash 모델 API]
        Bot -->|TCP 8000| Splash
    end
    M3[M3: Orca 관리 클라이언트] -.->|Tailscale 페어링 TCP 16768| Bot
    Cloud <--> Bot
```

## 설치 순서

1. M5에 Docker를 사용하는 전용 Colima 프로필 `<profile>`을 만들었다. `colima start <profile> --activate=false`로 기본 Docker 연결을 바꾸지 않았다. 전용 프로필의 Docker 소켓은 M5에서 이미지와 컨테이너를 관리할 때만 썼다. 컨테이너에는 마운트하지 않았다.
2. Debian Bookworm 기반 이미지에 공식 [Orca 1.4.300 Linux arm64 서버 패키지](https://github.com/stablyai/orca/releases/tag/v1.4.300)를 풀었다. 빌드 시 패키지의 SHA-256을 확인했고, OMP 공식 바이너리 설치 도구로 설치한 버전은 `19.4.9`였다. 컨테이너는 비루트 사용자, 읽기 전용 루트, `--cap-drop ALL`, `no-new-privileges`로 실행했다. `/data`에는 전용 상태 디렉터리를, `/data/.config/orca`에는 전용 런타임 볼륨을 붙였다. `/tmp`와 키 전달용 디렉터리는 tmpfs였다.
3. 시작 스크립트는 tmpfs의 이름 있는 파이프로 `<splash-api-key>`를 받아 Orca 프로세스 환경에 전달했다. 키를 이미지나 영구 볼륨에 넣지 않았다. 그 뒤 `orca-ide serve --supervise --no-pairing --bind <container-bind-address> --port 16768 --refuse-public`을 실행했다. 상시 실행 시에는 호스트의 `<tailscale-ip>:16768`만 게시했다. M3에는 앞선 페어링에서 받은 코드로 `orca environment add --name '<environment>' --pairing-code '<pairing-code>'`를 실행해 관리 연결을 저장했다.
4. 원격 서버에서 `orca-ide auth login`을 실행하고 브라우저에서 회사 계정의 로그인을 승인했다. 컨테이너 안 `orca-ide auth status`로 로그인 상태를 확인했다. M3의 Orca Cloud 로그인은 이 로그인과 별개였다. 상태에는 마지막 확인 시각만 있고 만료 시각은 표시되지 않았다.
5. M3의 봇 채팅에서 `orca bot create --offer --name '<bot-name>' --purpose '<purpose>' --on '<environment>'`로 원격 봇 생성 카드를 띄웠다. 소유자가 카드를 승인한 뒤, **원격 봇 자신의 채팅**에서 `orca bot connectors --offer slack`을 실행해 Slack 연결 카드를 띄웠다. M3에서 원격 봇을 대상으로 실행한 커넥터 오퍼는 거부됐다.

## 격리 검증

- 컨테이너 안에서 M5의 작업 폴더, 키체인, 호스트 SSH와 Docker 소켓에 접근할 수 없었다. 영구 쓰기 범위는 `/data`였다. 컨테이너 안 OMP는 호스트 Splash로 모델 응답을 받았다.
- 초기 구성에서는 컨테이너가 사설망에 접근할 수 있었다. 파일 시스템과 실행 환경을 나눈 것만으로 네트워크가 격리되지는 않았다.
- VM 재부팅 후 DNS의 UDP/TCP 조회, Orca Cloud TLS, Slack `api.test` 응답, M3 관리 연결, 원격 봇 Slack 연결 상태, OMP에서 Splash까지의 모델 응답을 확인했다. 실제 Slack 메시지의 송수신은 시험하지 않았다.

## 게스트 이그레스 제한

전용 Colima 게스트의 `/etc/slackbot-egress.nft`에 `docker0`에서 시작하는 트래픽 정책을 두었다. 입력 체인은 지정 게스트 리졸버의 UDP/TCP 53만 허용했다. 포워드 체인은 지정된 Splash 주소의 TCP 8000을 예외로 허용한 뒤 비공용 IPv4 대역을 막고, 공용 TCP 443을 허용했다. 그 외 트래픽은 거부했다. 두 체인 모두 이미 연결된 세션의 응답 트래픽은 허용했다.

Docker의 `/etc/systemd/system/docker.service.d/10-slackbot-egress.conf`에서 `ExecStartPre`로 규칙을 적재했다. VM 재부팅 후 이 단계의 성공과 nft 테이블 복원을 확인했다. 컨테이너에서 다른 사설망의 비밀 관리 서비스, SSH, 개발 서버, Tailscale IPv6, 공용 HTTP 80 연결이 차단됐다. 이 규칙은 게스트의 `docker0`에 적용된다. 호스트나 게스트 자체의 송신 정책이 아니며, 공용 HTTPS를 목적지 도메인별로 제한하지도 않는다.

## 운영 결론

Colima VM이나 컨테이너를 재시작하면 이름 있는 파이프로 Splash 키를 다시 주입해야 한다. 상태 볼륨이 남아 있어도 키를 넣기 전에는 Orca 서버가 올라오지 않는다.

팀이 필요로 한 것은 모델 호출이어서 Slack 봇 대신 모델 API를 제공하기로 했다. 모델만 쓸 때는 API가 별도 VM, 봇 런타임, Slack 연결을 관리하는 것보다 단순하다. 봇에 도구와 작업을 맡겨야 하고 그 실행 환경을 호스트에서 분리해야 할 때는 이 구성이 의미가 있다.
