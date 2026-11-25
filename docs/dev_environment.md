> **이 문서는 개발·시각화 환경 안내다.** 제출용 설명은 저장소 루트 [README.md](../README.md)에 있다.
> 2026-11-26에 README.md에서 이 경로로 옮겼고 내용은 그대로 두었다. 그래서 일부 서술
> (예: "제어기 경로는 닫힌 루프 전용이라 직선 편도 경로로는 아직 주행할 수 없다")은
> **MPC 구현 이전 시점의 기록**이고 현재와 다르다. 최신 상태는 루트 README.md와 docs/final/을 본다.

# f1tenth_ws

> **2026-11-13: 시뮬레이션은 더 쓰지 않는다.** 개발과 검증은 실차와 rosbag으로만 한다.
> 아래 시뮬(f1tenth_simulator, levine, sim.launch, run_experiment.py) 설명은 과거 기록이다.
> 현재 실험 구조는 [docs/experiment_design.md](docs/experiment_design.md), 실차 실행은
> [실차 bringup과 trial 운영](#실차-bringup과-trial-운영-복도-직선-편도) 절을 본다.

최신 팀 공유 기준은 `main` 브랜치입니다.
현재 구현과 검증 결과는 [Scan 분리 및 M2 masking](#scan-분리-및-m2-masking),
다음 작업과 완료 기준은 [NEXT_STEPS.md](NEXT_STEPS.md)를 확인하세요.
개발 도구 공통 규칙은 [AGENTS.md](AGENTS.md)에 있으며 `CLAUDE.md`는 같은 파일의 심볼릭 링크입니다.

실차 명령어는 **[조향·스로틀 테스트 모음](docs/ACTUATOR_TESTS.md)**을 확인하세요.

## 빠른 시작

1. **설치**: Docker (맥/윈도우는 Docker Desktop, 리눅스는 Docker Engine —
   [2번](#2-os별-사전-준비) 참고), Git, VSCode + Dev Containers 확장, Chrome
   (윈도우는 Docker Desktop 전에 관리자 PowerShell에서 `wsl --install` 먼저)
2. **확인**: `docker run hello-world` 가 성공하면 준비 완료
   (리눅스에서 permission denied가 나면 [2번](#2-os별-사전-준비)의 docker 그룹 설정 먼저)
3. **받기**: `git clone https://github.com/wjchoi777/f1tenth_ws.git ~/f1tenth_ws`
4. **열기**: VSCode로 그 폴더를 열고 우하단 **Reopen in Container** 클릭 (첫 실행은 이미지 pull에 시간이 걸립니다)
5. **빌드**: 컨테이너 터미널에서 `catkin_make && source devel/setup.bash`
6. **실행**: `roslaunch conf_speed sim.launch`
7. **보기**: Chrome에서 **http://localhost:8080** — 연결과 레이아웃이 자동입니다

VSCode 없이: `docker compose up -d` 후 `docker exec -it -u ubuntu f1tenth-melodic bash`

> **윈도우**: 터미널 작업은 전부 **Ubuntu(WSL) 창**에서 하고, 저장소도 WSL 안
> (`~/f1tenth_ws`)에 clone하세요. `C:\` 경로에 두면 느리고 빌드가 깨집니다.

자세한 내용은 아래 섹션을 보세요. 사전 준비는 [1~2번](#1-사전-준비),
시각화는 [5번](#5-시각화), 실차 이식은 [11번](#11-jetson-nano실차로-옮기기) 입니다.

F1TENTH 팀 공용 개발 환경입니다. 이 저장소 폴더 자체가 catkin 워크스페이스이고,
GUI 없는(headless) ROS Melodic 컨테이너 안에서 시뮬레이터와 우리 노드를 돌립니다.
시각화는 웹소켓으로 내보내서 브라우저에서 봅니다. 데스크톱 앱 설치는 필요 없습니다.

- 실차: F1TENTH / Jetson Nano / Ubuntu 18.04 / ROS Melodic / Python 2 / catkin_make
- 개발 환경: 컨테이너 안이 실차와 같은 ROS Melodic + Python 2
- 코드 편집과 터미널: VSCode Dev Containers
- 이미지: GitHub Actions가 멀티 아키텍처로 빌드해서 GHCR에 올립니다. 팀원은 pull만 합니다

```
┌─────────────────────── 내 노트북 / 팀원 노트북 ───────────────────────┐
│                                                                      │
│  브라우저 localhost:8080            VSCode (Dev Containers)           │
│         │                                   │                        │
│         │  ws://localhost:8765              │ 터미널 / 편집           │
│  ┌──────┴──────┐                   ┌────────┴─────────────────────┐   │
│  │ viz 컨테이너 │                   │ ros 컨테이너 (f1tenth-melodic)│   │
│  │ Lichtblick  │◀──────────────────▶│ roscore + f1tenth_simulator  │   │
│  │ (웹 정적서빙)│    foxglove_bridge │ + conf_speed + 브리지         │   │
│  └─────────────┘                   └──────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
```

GUI는 컨테이너에 없습니다. 시각화는 브라우저로만 합니다.

## 1. 사전 준비

### 브라우저 (공통)

**Chrome 또는 Chromium 계열 브라우저를 쓰세요.** Edge, Brave도 Chromium 계열이라
괜찮습니다. Lichtblick이 Chrome 76 이상을 요구합니다.

| 브라우저 | 상태 |
| --- | --- |
| Chrome / Chromium / Edge / Brave | 권장. 모든 기능 동작 |
| Firefox | 보기와 브리지 연결은 되지만 **일부 기능이 안 됩니다** |
| Safari | 검증하지 않았습니다. 권장하지 않습니다 |

Firefox에서는 `Layouts` > `Import from file...` 이 동작하지 않습니다
(`TypeError: window.showOpenFilePicker is not a function`). 레이아웃 파일을
내보내기/불러오기 하거나 확장 기능을 쓸 때 문제가 생깁니다.

**다만 기본 레이아웃은 이미지에 내장해 두었으므로 Import를 누를 필요가 없습니다.**
Firefox에서도 접속하면 바로 우리 레이아웃이 뜨고 브리지에 연결됩니다.
그래도 레이아웃을 직접 수정하고 파일로 주고받으려면 Chromium 계열이 필요합니다.

## 2. OS별 사전 준비

### Ubuntu

1. Docker Engine + Compose 플러그인 설치

   ```bash
   sudo apt-get update
   sudo apt-get install -y ca-certificates curl gnupg
   sudo install -m 0755 -d /etc/apt/keyrings
   curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
   echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list
   sudo apt-get update
   sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
   ```

2. `sudo` 없이 docker를 쓰려면 docker 그룹에 자기 계정을 넣고 다시 로그인

   ```bash
   sudo usermod -aG docker $USER
   newgrp docker
   ```

3. 확인

   ```bash
   docker compose version
   ```

> **패키지 이름 주의.** 이미 Ubuntu 기본 저장소의 `docker.io`를 쓰고 있다면 위 1번을
> 건너뛰고 Ubuntu 쪽 패키지로 Compose만 추가해도 됩니다. 이름이 다릅니다.
>
> ```bash
> sudo apt-get install -y docker-compose-v2 docker-buildx
> ```
>
> Docker 공식 저장소를 등록하지 않은 상태에서는 `docker-compose-plugin`,
> `docker-buildx-plugin` 이라는 이름의 패키지가 **없습니다**.

### macOS

1. Docker Desktop for Mac 설치 (Apple Silicon이면 Apple Chip용 설치 파일)
2. Docker Desktop > Settings > Resources에서 메모리를 **4GB 이상**으로 올립니다.
3. Apple Silicon은 네이티브 arm64로 돌아갑니다. 이미지가 arm64/amd64 둘 다 빌드되므로
   Rosetta 설정은 필요 없습니다. (아래 "멀티 아키텍처" 참고)

### Windows

1. WSL2 설치 (관리자 PowerShell)

   ```powershell
   wsl --install
   ```

2. Docker Desktop for Windows 설치 후 Settings > General에서
   "Use the WSL 2 based engine"을 켭니다.
3. Settings > Resources > WSL Integration에서 쓰는 배포판(예: Ubuntu)을 켭니다.
4. **저장소는 반드시 WSL 파일 시스템 안에 clone하세요.** Windows 쪽 경로
   (`C:\...`, WSL에서는 `/mnt/c/...`)에 두면 파일 I/O가 매우 느리고 파일 권한과
   파일 변경 감지(VSCode, catkin_make)가 깨집니다.

   ```bash
   # WSL 터미널에서
   cd ~
   git clone https://github.com/wjchoi777/f1tenth_ws.git f1tenth_ws
   ```

   VSCode도 WSL 터미널에서 `code ~/f1tenth_ws`로 여세요.

## 3. 이미지 받기

이미지 패키지(`ghcr.io/owner/f1tenth_ws`)는 **public** 이라서 로그인이 필요 없습니다.
저장소 코드는 private이지만 이미지는 누구나 pull할 수 있습니다.

```bash
docker compose pull
```

`docker login ghcr.io` 나 토큰은 필요하지 않습니다.

## 4. 실행 순서

```bash
# 1. 받기 (Windows는 WSL 안에서)
git clone https://github.com/wjchoi777/f1tenth_ws.git ~/f1tenth_ws
cd ~/f1tenth_ws

# 2. VSCode로 열기
code .
```

4. VSCode 우하단 알림에서 **Reopen in Container** 를 누릅니다.
   (알림이 안 뜨면 `F1` > "Dev Containers: Reopen in Container")
   `ros` 서비스와 `viz` 서비스가 같이 올라오고, VSCode 터미널이 컨테이너 안
   `/home/ubuntu/f1tenth_ws` 가 됩니다.

5. 컨테이너 터미널에서 빌드하고 실행합니다.

   ```bash
   catkin_make
   source devel/setup.bash
   roslaunch conf_speed sim.launch
   ```

6. 브라우저에서 **http://localhost:8080** 을 엽니다. 그게 끝입니다.
   웹소켓 연결과 레이아웃이 자동으로 적용됩니다.

VSCode를 안 쓰고 터미널만 쓰려면:

```bash
docker compose up -d
docker exec -it -u ubuntu f1tenth-melodic bash
```

## 5. 시각화

**브라우저에서 http://localhost:8080 만 열면 됩니다.** 클릭할 것이 없습니다.

- 주소창에 `localhost:8080` 만 쳐도 자동으로
  `?ds=foxglove-websocket&ds.url=ws://localhost:8765` 가 붙어서 브리지에 연결됩니다
  (`viz/Caddyfile` 의 리다이렉트)
- `foxglove/layout.json` 이 Lichtblick의 **기본 레이아웃으로 내장**되어 있어서
  `Import from file...` 을 누를 필요가 없습니다. 이 방식은 Firefox에서도 동작합니다

레이아웃에는 두 개의 패널이 들어 있습니다.

| 패널 | 내용 |
| --- | --- |
| 3D | `/map`, `/scan`, TF(`map`/`base_link`/`laser`), `/odom` |
| Plot | `/odom.twist.twist.linear.x` (선속도) |

기본 표시 설정은 이렇게 맞춰 두었습니다.

| 항목 | 값 | 이유 |
| --- | --- | --- |
| 3D 카메라 | 위에서 내려다보는 직교 시점, `distance: 30` | 직교 모드에서 `distance` 는 **화면 세로 범위(m)** 입니다. 30이면 차 주변 ±15m가 보입니다 |
| `/scan` | 빨간색(`#ff0000`), `pointSize: 8` | 기본값 1.5는 너무 작아서 점이 안 보입니다 |
| `/map` | `alpha: 0.4` | 불투명하면 맵이 흰 판처럼 덮여서 scan과 차가 묻힙니다 |
| 추적 대상 | `base_link` (`follow-position`) | 차가 항상 화면 중앙에 옵니다 |

### 차 위치 재설정 (충돌 후 복구)

RViz의 2D Pose Estimate와 같은 기능이 레이아웃에 들어 있습니다. 맵 위를 클릭-드래그하면
`/initialpose` 가 발행되고 차가 그 자리로 옮겨집니다.

1. 3D 패널 왼쪽 위 **Publish 아이콘**(화살표 모양)을 눌러 publish 도구를 켭니다
2. 맵 위에서 **클릭한 뒤 드래그**해서 방향을 정하고 놓습니다
3. 차가 그 위치/방향으로 즉시 이동합니다

레이아웃의 `publish` 설정이 `type: pose_estimate`, `poseEstimateTopic: /initialpose`
로 되어 있어서 따로 설정할 필요가 없습니다. 브리지(`foxglove_bridge`)는
`clientPublish` 기능이 켜져 있고 `client_topic_whitelist` 가 `.*` 라서 브라우저에서
온 publish를 그대로 ROS로 넘깁니다.

터미널에서 직접 보내도 됩니다.

```bash
rostopic pub -1 /initialpose geometry_msgs/PoseWithCovarianceStamped \
  "{header: {frame_id: map}, pose: {pose: {position: {x: 0.0, y: 0.0, z: 0.0},
   orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}}}"
```

### 레이아웃을 고치고 팀에 반영하기

화면에서 패널을 고친 뒤 팀 전체에 반영하려면, Lichtblick에서 레이아웃을 파일로
내보내 `foxglove/layout.json` 을 덮어쓰고 PR을 올리면 됩니다. 내보내기는
Chromium 계열 브라우저에서만 됩니다 (위 "브라우저" 항목 참고).

`viz` 컨테이너는 `foxglove/layout.json` 을 그대로 읽습니다. 파일을 바꾼 뒤에는
반드시 **컨테이너를 새로 만들어야** 합니다.

```bash
docker compose up -d --force-recreate viz
```

`docker compose restart viz` 는 반영되지 않습니다. 레이아웃 주입이 컨테이너를 처음
띄울 때 `index.html` 의 자리표시자를 치환하는 방식이라, 이미 치환된 컨테이너를
재시작해도 자리표시자가 없어서 그대로입니다. (실제로 확인했습니다)

이미 Lichtblick을 쓰면서 "Default" 레이아웃을 고쳐 둔 사람은 브라우저에 저장된
레이아웃이 남아 있어 새 기본 레이아웃이 바로 보이지 않을 수 있습니다. 그 경우
`Layouts` 에서 기존 "Default" 를 지우고 새로 고치세요.

### 브리지

`sim.launch`가 띄우는 브리지는 `foxglove_bridge`이고 포트는 **8765**입니다.
Melodic용 `ros-melodic-foxglove-bridge` 바이너리 패키지(0.6.3)가 amd64/arm64 둘 다
배포되어 있어서 소스 빌드 없이 그대로 씁니다. 그래서 `rosbridge_server`(9090)는
쓰지 않습니다.

브리지 포트는 보안상 `127.0.0.1`에만 바인딩되어 있습니다. 같은 노트북의 브라우저에서만
접속할 수 있고, 외부에서는 접속되지 않습니다.

### 브리지가 의심될 때

브라우저에서 아무것도 안 보이면 브리지부터 확인합니다. 브라우저 없이 웹소켓 접속과
메시지 수신만 점검하는 스크립트가 들어 있습니다. Python 2와 3 모두에서 돌아가고
외부 라이브러리가 필요 없습니다.

```bash
# 컨테이너 안에서 (Melodic의 python2)
python2 tools/ws_check.py /scan

# 또는 노트북에서 (python3)
python3 tools/ws_check.py /scan 127.0.0.1 8765

# 실차의 Jetson 브리지를 점검할 때
python3 tools/ws_check.py /scan <Jetson_IP> 8765
```

`PASS` 가 나오면 브리지와 토픽은 정상이고, 문제는 브라우저 쪽(주소 오타, 레이아웃)
입니다. 인자는 `[토픽] [호스트] [포트] [측정초]` 순서이고 전부 생략 가능합니다.

### 데스크톱 앱 (선택)

Foxglove 또는 Lichtblick 데스크톱 앱을 설치했다면 같은 방식으로
`ws://localhost:8765` 에 연결하고 같은 `foxglove/layout.json` 을 불러오면 됩니다.
브라우저만으로 충분하므로 설치는 필수가 아닙니다.

## 6. 이미지 갱신과 로컬 빌드

평소에는 **pull만** 합니다. `docker/` 폴더가 main에 push되면 GitHub Actions가
멀티 아키텍처(amd64/arm64)로 빌드해서 GHCR에 올립니다.

```bash
docker compose pull
docker compose up -d
```

`docker-compose.yml` 에는 `build` 설정이 **없습니다.** 그래서 `docker compose up -d` 는
항상 이미지를 pull하고, pull이 실패하면 조용히 로컬 빌드로 넘어가는 대신 그 자리에서
실패합니다.

```
ghcr.io/wjchoi777/f1tenth_ws:latest: not found
```

이렇게 나오면 태그나 네트워크, 패키지 공개 여부를 확인하세요.

### Dockerfile을 고칠 때만 로컬 빌드

`docker/Dockerfile` 을 직접 고쳐서 시험할 때는 `docker-compose.build.yml` 을 같이
넘깁니다. 이 파일에만 `build` 설정이 들어 있습니다.

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build
```

빌드만 하려면:

```bash
docker compose -f docker-compose.yml -f docker-compose.build.yml build
```

확인이 끝나면 PR로 올리고, 머지 후 Actions가 올린 이미지를 `docker compose pull` 로
받아 쓰는 상태로 돌아오세요.

### 이미지 크기

| 아키텍처 | 다운로드 크기 (압축 기준) |
| --- | --- |
| linux/amd64 | 약 600MB |
| linux/arm64 | 약 570MB |

처음 pull할 때만 받고, 그 뒤에는 바뀐 레이어만 받습니다.
RViz는 이미지에 포함되어 있습니다.

### 멀티 아키텍처

| 이미지 | amd64 | arm64 |
| --- | --- | --- |
| `ros:melodic-ros-base` (베이스) | O | O |
| `ghcr.io/lichtblick-suite/lichtblick:1.30.0` (viz) | O | O |
| ROS Melodic 패키지 저장소 | O | O |

`docker manifest inspect`로 확인한 결과입니다. 베이스 이미지는 `linux/amd64`,
`linux/arm64`, `linux/arm/v7` 을 제공하고, ROS Melodic 스냅샷 저장소도
`amd64 arm64 armhf i386` 를 제공합니다. 따라서 Apple Silicon 맥에서도 에뮬레이션 없이
네이티브로 돌아가고, `platform:` 고정이나 Rosetta 설정이 필요하지 않습니다.

## 7. 리눅스 선택 사항: RViz를 X11로 띄우기

리눅스 호스트에서는 컨테이너의 RViz를 호스트 화면에 직접 띄울 수 있습니다.
rviz는 이미지에 그대로 들어 있습니다.

```bash
xhost +local:docker
docker compose -f docker-compose.yml -f docker-compose.x11.yml up -d
docker compose exec ros bash
# 컨테이너 안에서
rviz -d /opt/sim_ws/src/f1tenth_simulator/launch/simulator.rviz
```

끝났으면 `xhost -local:docker` 로 되돌리세요.
맥과 윈도우에서는 동작하지 않습니다. 그쪽은 브라우저 시각화를 쓰세요.

## 8. scan 발행 주기를 40Hz로 맞춘 이유와 방법

실차의 Hokuyo UST-10LX는 40Hz로 스캔을 냅니다. 시뮬레이터 기본값은 1000Hz라서
알고리즘이 실차보다 25배 많은 스캔을 받게 되고, 주기에 의존하는 코드가 실차에서
다르게 동작합니다.

`f1tenth_simulator`는 **물리 업데이트와 스캔 발행이 같은 타이머 하나**
(`update_pose_rate`, `node/simulator.cpp`의 `update_pose`)를 씁니다. 소스를 확인한
결과 **파라미터만으로 스캔 발행 주기만 따로 바꿀 수는 없습니다.**

그래서 이렇게 분리했습니다.

1. 시뮬레이터는 스캔을 `/sim/scan_full` 로 내보냅니다
   (`src/conf_speed/config/sim_overrides.yaml` 의 `scan_topic`)
2. `topic_tools/drop` 노드가 25개 중 1개만 통과시켜 `/scan` 으로 다시 냅니다
   (1000Hz / 25 = 40Hz). `sim.launch` 의 `scan_rate` 인자, 기본값 40

물리 업데이트 주기(`update_pose_rate: 0.001`)는 건드리지 않았습니다.

| 토픽 | 주기 | 용도 |
| --- | --- | --- |
| `/sim/scan_full` | 1000Hz | 시뮬레이터 원본. 시뮬레이터에만 존재합니다 |
| `/scan` | 40Hz | scan_mask 노드 입력 |
| `/scan_raw` | 40Hz | 입력을 그대로 보존한 안전 지표용 scan |
| `/scan_loc` | 40Hz | localization 입력 전용 scan; L0는 원본과 동일 |

`sim.launch`는 scan_mask 노드를 함께 띄웁니다. 시야는 270°, 빔 수는 1081개입니다.
레벨 선택과 실행 중 변경은 [M2 masking 사용법](#scan-분리-및-m2-masking)을 참고하세요.

주기를 바꿔보고 싶으면:

```bash
roslaunch conf_speed sim.launch scan_rate:=20
```

`sim.launch` 가 `scan_rate` 와 `sim_rate`(기본 1000, `update_pose_rate: 0.001`에서
나온 값)로 몇 개마다 하나를 통과시킬지 계산합니다. `update_pose_rate` 를 바꾸면
`sim_rate` 도 같이 넘겨야 합니다.

```bash
roslaunch conf_speed sim.launch scan_rate:=40 sim_rate:=500
```

### 왜 throttle이 아니라 drop인가

처음에는 `topic_tools/throttle messages` 를 썼는데, 실제 측정값이 요청한 40Hz가
아니라 **33.3Hz(30ms 간격)** 로 나왔습니다. 원인은 `throttle` 의 판정 방식입니다.

```cpp
if ((now - g_last_time) > g_period)   // throttle.cpp
```

`throttle` 은 **메시지가 도착한 순간의 시계**를 보고 "지난 발행 이후 25ms가
지났는가" 를 판정합니다. 그래서 출력 주기가 콜백이 돌아오는 간격의 배수로
양자화됩니다. 콜백 간격이 5ms면 25ms 직후가 아니라 30ms에서 처음 조건을 만족해서
33.3Hz가 됩니다. 비교가 `>` 라서 요청값보다 항상 조금 느리기도 합니다.
입력이 1000Hz라 노드 부하에 따라 이 간격이 바뀌고, 그래서 측정값이 39.3Hz에서
33.3Hz로 흔들렸습니다.

`topic_tools/drop` 은 시계를 보지 않고 **메시지 개수**로 자릅니다
(25개 중 24개 버리고 1개 통과). 부하와 무관하게 결정적으로 1000/25 = 40Hz가
나옵니다. 측정값은 **39.987Hz** (약 1500샘플, std dev 0.2ms) 입니다.

`mux_controller`와 `behavior_controller`는 `params.yaml` 기본값대로 `/scan` 을
구독하므로, 실차와 똑같이 40Hz 스캔을 보고 동작합니다.

### 키보드로 차 조종하기 (teleop)

키보드 노드는 **별도 터미널에서 직접 띄웁니다.** `sim.launch` 에는 넣지 않았습니다
(이유는 아래).

시뮬레이터가 돌아가는 상태에서 터미널을 하나 더 열고 스크립트 한 줄로 실행합니다.

```bash
docker exec -it -u ubuntu f1tenth-melodic bash
./src/conf_speed/scripts/teleop.sh
```

스크립트가 `_keyboard_topic:=/key` 로 노드를 띄우고 1초 뒤 조작 안내를 출력합니다.
`-it` 없이 실행하거나 시뮬레이터가 안 떠 있으면 이유를 알려주고 멈춥니다.

직접 띄우려면 (스크립트와 동일):

```bash
rosrun f1tenth_simulator keyboard _keyboard_topic:=/key
```

| 키 | 동작 |
| --- | --- |
| `k` | **키보드 조종 켜기. 먼저 눌러야 나머지가 듣습니다** |
| `w` | 전진 (1.8m/s, `params.yaml` 의 `keyboard_speed`) |
| `s` | 후진 |
| `a` / `d` | 좌 / 우 조향 (속도 유지) |
| 스페이스 | 정지 |
| `r` | 랜덤 주행 모드 |
| `b` | 비상 제동 |
| `n` | nav 모드 (`/nav` 토픽으로 조종) |

한 번 누르면 그 명령이 유지됩니다. 계속 누를 필요가 없고, 멈추려면 스페이스입니다.

> **`k` 는 토글입니다.** 켜고 끄기가 번갈아 됩니다. 키를 눌러도 반응이 없으면 이미
> 꺼진 상태일 수 있으니 `k` 를 한 번 더 누르세요. 노드를 띄운 직후 바로 누른 첫 키는
> 구독자 연결이 끝나기 전이라 유실될 수 있습니다. 1초쯤 기다렸다 누르세요.

### 충돌했을 때

충돌하면 차가 멈추고 `Collision detected` 가 뜹니다. **전진 명령이 남아서 멈춘 것이
아닙니다.** 소스를 확인한 결과 두 곳에서 명령을 끊습니다.

- `simulator.cpp` 의 `first_ttc_actions()` → `desired_speed = 0` 으로 시뮬레이터가
  스스로 속도 명령을 지웁니다
- `behavior_controller.cpp` 의 `collision_helper()` → **mux의 모든 채널을 끕니다.**
  즉 키보드 채널도 꺼지므로 아무 채널도 주행 명령을 내지 않습니다

문제는 차가 **벽에 붙은 상태로 멈춘다**는 점입니다. 그 자리에서 다시 전진시키면
움직이는 순간 TTC가 또 걸려서 즉시 멈추고 메시지가 다시 뜹니다. 실제로 확인해 보면
벽에 붙은 상태에서는 `k` 와 `w` 를 눌러도 차가 빠져나오지 못합니다.

**복구 방법:**

1. **스페이스**로 정지합니다
2. 브라우저 3D 패널에서 **차 위치를 재설정**합니다
   (위 ["차 위치 재설정"](#차-위치-재설정-충돌-후-복구) 참고)
3. `k` 로 키보드 조종을 다시 켜고 `w` 로 출발합니다

벽에서 떨어진 위치로 옮기면 정상적으로 다시 달립니다.

#### 왜 `_keyboard_topic:=/key` 가 필요한가

`keyboard.cpp` 는 private 네임스페이스에서 파라미터를 읽습니다.

```cpp
ros::NodeHandle n = ros::NodeHandle("~");
n.getParam("keyboard_topic", keyboard_topic);
ros::Publisher key_pub = n.advertise<std_msgs::String>(keyboard_topic, 10);
```

`rosrun` 으로 띄우면 이 파라미터가 없어서 `keyboard_topic` 이 **빈 문자열**이 되고,
빈 이름은 private 네임스페이스 자신으로 해석되어 `/key` 가 아니라 **`/keyboard`**
토픽에 발행됩니다. 노드는 멀쩡히 살아 있는데 `mux_controller` 와
`behavior_controller` 는 `/key` 를 구독하므로 아무도 키를 받지 못합니다.
그래서 키를 눌러도 차가 안 움직입니다.

#### 왜 터미널(`-it`)이 필요한가

이 노드는 `termios` 로 raw 입력 모드를 켜고 `getchar()` 로 한 글자씩 읽습니다.
stdin이 터미널이 아니면 raw 모드 설정이 실패해서 키가 터미널에 echo되고 Enter를
눌러야 전달됩니다. `docker exec` 에 `-it` 를 꼭 붙이세요.

#### 왜 `sim.launch` 에 넣지 않았는가

roslaunch는 노드에 터미널을 주지 않습니다. 그러면 `getchar()` 가 즉시 EOF를
반환하면서 무한 루프를 돌고, 측정해 보면 `/key` 에 **초당 약 42,000건**을
쏟아붓습니다. 그래서 별도 터미널 방식으로 두었습니다.

### 키보드 없이 조종하기

터미널에서 직접 `/key` 에 발행해도 됩니다. 스크립트로 자동화할 때 편합니다.

```bash
rostopic pub -1 /key std_msgs/String "k"   # 키보드 모드로 전환
rostopic pub -1 /key std_msgs/String "w"   # 전진
rostopic pub -1 /key std_msgs/String " "   # 정지
```

## 9. 협업 규칙

- **`main` 에 직접 push 금지.** 기능별 브랜치를 만들고 PR로 머지합니다.

  ```bash
  git switch -c feat/wall-following
  # 작업 후
  git push -u origin feat/wall-following
  # GitHub에서 PR 생성 → 팀원 리뷰 → 머지
  ```

- 브랜치 이름은 `feat/...`, `fix/...`, `exp/...` 처럼 목적을 앞에 붙입니다.
- **rosbag은 Git에 넣지 않습니다.** `*.bag`은 `.gitignore`에 들어 있습니다.
  용량이 크고 Git 히스토리를 영구적으로 오염시킵니다. 공유 드라이브에 올리고
  PR이나 이슈에 링크만 남기세요.
- `docker/` 폴더를 고치면 이미지가 다시 빌드되어 모두에게 영향이 갑니다.
  반드시 PR로 올리고 로컬 빌드
  (`docker compose -f docker-compose.yml -f docker-compose.build.yml up -d --build`)로
  확인한 뒤 머지하세요.

### 연구 코드를 이미지에 넣지 않습니다

**GHCR 이미지 패키지는 public입니다.** 저장소 코드는 private이지만 이미지는 누구나
pull할 수 있습니다. 따라서 이미지에 들어간 것은 전부 공개된다고 생각해야 합니다.

- `docker/Dockerfile` 에 **`COPY` / `ADD` 를 추가하지 마세요.** 특히 `src/` 나
  저장소 루트를 이미지에 넣으면 우리 알고리즘이 그대로 공개됩니다
- 이미지는 **환경(ROS, 시뮬레이터, 브리지)만** 담습니다. 우리 코드는
  `docker-compose.yml` 의 bind mount로 들어가므로 이미지에 넣을 이유가 없습니다
- 토큰, 비밀번호, 키를 **build arg로 넘기지 마세요.** build arg는
  `docker history` 와 빌드 프로비넌스에 그대로 남습니다. 필요하면
  BuildKit의 `--secret` 을 쓰고 PR에서 상의하세요
- 맵, rosbag, 대회 자료처럼 공개하면 안 되는 데이터도 이미지에 넣지 않습니다

빌드 컨텍스트가 `./docker` 로 제한되어 있어서 그 폴더에는 `Dockerfile` 하나만
있습니다. 실수로 `COPY . .` 를 써도 저장소 코드는 들어가지 않는 구조이지만,
`context` 를 저장소 루트로 바꾸는 변경은 특히 주의해서 리뷰하세요.

## 10. 네트워크

**개발 중에는 네트워크 설정이 필요 없습니다.** ROS, 브리지, 브라우저가 모두 같은
노트북 안(localhost)에서 돌아가므로 학교 와이파이로 충분하고, 와이파이가 끊겨도
개발은 계속됩니다.

**실차 모니터링은 학교 와이파이를 쓰지 않을 예정입니다.** 이유는 세 가지입니다.

- 클라이언트 격리(AP isolation)로 노트북과 Jetson이 서로 통신되지 않는 경우가 많습니다
- 기업용 인증(802.1X)은 Jetson에 설정하기 번거롭습니다
- 지연 변동이 커서 모니터링 화면이 튑니다

대신 **휴대폰 개인 핫스팟에 Jetson과 노트북을 둘 다 붙이는 방식**을 쓸 계획입니다.

> 이 방식은 **아직 확정이 아닙니다.** 실차 테스트를 해 보고 핫스팟의 지연,
> 동시 접속 제한, 발열 등을 확인한 뒤 바뀔 수 있습니다. 유선 이더넷이나 전용
> 라우터로 갈 수도 있습니다.

**비상정지는 와이파이에 의존하지 않습니다.** 네트워크가 끊기거나 노트북이 꺼져도
차를 멈출 수 있어야 합니다. 비상정지는 차량의 물리 수단(수신기 연동 킬스위치,
전원 차단)으로 처리하고, 네트워크 기반 정지 명령은 보조 수단으로만 씁니다.

## 11. Jetson Nano(실차)로 옮기기

Jetson에는 이 Docker 환경을 올리지 않습니다. Jetson은 이미 Ubuntu 18.04 + ROS
Melodic + Python 2 라서 패키지만 복사해서 다시 빌드하면 됩니다.

**Jetson에는 지금 웹소켓 브리지가 없고 인터넷도 없습니다.** 그래서 브리지 설치용
arm64 `.deb` 파일을 이 저장소 `jetson/debs/arm64/` 에 **미리 받아서 커밋해 두었습니다.**
(합쳐서 1MB 정도입니다. Melodic은 EOL이라 저장소가 내려가도 쓸 수 있게 받아둔 것입니다)

### 11.1 USB로 복사할 것

```
src/conf_speed/     # 우리 패키지
jetson/             # 브리지 .deb + 설치 스크립트
```

`build/`, `devel/` 은 복사하지 않습니다. 아키텍처(x86_64 / aarch64)가 달라서
그대로 쓸 수 없고, Jetson에서 다시 빌드해야 합니다.

### 11.2 Jetson에서 브리지 설치 (인터넷 없이)

```bash
cd /media/<USB경로>/jetson
./install_bridge.sh
```

`ros-melodic-ros-babel-fish` 와 `ros-melodic-foxglove-bridge` 를 `dpkg -i` 로
설치합니다. 의존성이 모자라면 어떤 패키지가 없는지 알려주고 멈춥니다.
(`zlib1g-dev` 는 혹시 없을 경우를 대비해 같이 받아두었습니다)

브리지 `.deb` 를 다시 받거나 버전을 올릴 때는 인터넷이 되는 노트북에서:

```bash
ARCH=arm64 ./jetson/fetch_bridge_debs.sh
```

### 11.3 Jetson에서 우리 패키지 빌드

```bash
cp -r /media/<USB경로>/conf_speed ~/catkin_ws/src/
cd ~/catkin_ws
catkin_make
source devel/setup.bash
```

### 11.4 실차 모니터링

Jetson에서 브리지를 띄웁니다.

```bash
roslaunch foxglove_bridge foxglove_bridge.launch port:=8765
```

노트북에서는 **viz 서비스만** 띄웁니다. ROS 컨테이너는 필요 없습니다.

```bash
docker compose up -d viz
```

노트북 브라우저에서 아래 주소로 접속하면 레이아웃은 그대로 쓰면서 Jetson에
연결됩니다. (기본 리다이렉트는 `localhost:8765` 를 가리키므로 실차에서는 주소를
직접 넣어야 합니다)

```
http://localhost:8080/?ds=foxglove-websocket&ds.url=ws://<Jetson_IP>:8765
```

시뮬레이터에서 보던 것과 같은 화면으로 실차를 모니터링할 수 있습니다.
Jetson 주소를 고정해서 쓰고 싶으면 `viz/Caddyfile` 의 리다이렉트 주소를 바꾸세요.

실차에서는 `/scan` 이 Hokuyo에서 직접 40Hz로 나오므로 decimator 노드가 필요
없습니다. `sim.launch` 는 시뮬레이터 전용입니다.

### 11.5 실차 조향·스로틀 테스트

[명령어와 점검 순서](docs/ACTUATOR_TESTS.md)에 서보 중앙/소각도 테스트, ERPM 테스트, 정지 명령, 상태 확인을 모았습니다. 현장에서 사람이 수행하는 절차이며 구동 테스트는 아직 미검증입니다.

## 12. 폴더 구조

```
f1tenth_ws/
├── .devcontainer/
│   └── devcontainer.json       # VSCode Dev Containers 설정 (ros 서비스 사용)
├── .github/workflows/
│   └── docker.yml              # GHCR 멀티아키텍처 이미지 빌드
├── docker/
│   └── Dockerfile              # ros:melodic-ros-base 기반, headless
├── docker-compose.yml          # ros + viz 서비스 (pull 전용)
├── docker-compose.build.yml    # Dockerfile 고칠 때만 쓰는 build 오버라이드
├── docker-compose.x11.yml      # 리눅스 RViz용 선택 오버라이드
├── foxglove/
│   └── layout.json             # Lichtblick 기본 레이아웃 (이미지에 주입됨)
├── viz/
│   └── Caddyfile               # localhost:8080 -> 웹소켓 자동 연결 리다이렉트
├── jetson/
│   ├── debs/arm64/             # 브리지 .deb (오프라인 설치용, 커밋됨)
│   ├── fetch_bridge_debs.sh    # .deb 다시 받기 (인터넷 있는 곳에서)
│   └── install_bridge.sh       # Jetson에서 오프라인 설치
├── tools/
│   └── ws_check.py             # 브리지 웹소켓 점검 스크립트 (Python 2/3)
├── src/
│   └── conf_speed/
│       ├── CMakeLists.txt
│       ├── package.xml
│       ├── config/
│       │   ├── sim_overrides.yaml   # /sim/scan_full, 270°, 1081빔
│       │   └── scan_mask.yaml       # L0/L1/L2 프리셋과 노드 설정
│       ├── launch/
│       │   └── sim.launch           # 시뮬레이터 + scan 분리/masking + 브리지
│       ├── scripts/
│       │   ├── scan_mask_node.py    # Python 2, 항상 적용 모드
│       │   └── teleop.sh
│       └── tests/
│           └── verify_scan_mask.py  # 컨테이너 통합 검증
├── AGENTS.md                       # 공통 작업 규칙
├── CLAUDE.md -> AGENTS.md
├── NEXT_STEPS.md                   # 팀 공유 진행 현황과 다음 작업
├── .gitignore
└── README.md
```

## 13. 고정한 버전

| 대상 | 버전 |
| --- | --- |
| 베이스 이미지 | `ros:melodic-ros-base` |
| ROS 패키지 저장소 | `snapshots.ros.org/melodic/final` (Melodic EOL 최종 스냅샷, 2023-06-29) |
| f1tenth_simulator | `6b8adede93f00e1f56d924d998024ee5f2b51e13` |
| foxglove_bridge | `0.6.3-1bionic` |
| Lichtblick | `1.30.0` |

시뮬레이터 버전을 올릴 때는 `docker/Dockerfile` 의 `SIM_COMMIT` 만 바꾸고 PR을 올립니다.

### ROS apt 서명 키

2025년에 ROS apt 저장소 서명 키가 만료되어 오래된 Melodic 이미지는 `apt-get update`가
`EXPKEYSIG` 로 실패할 수 있습니다. `docker/Dockerfile` 은 `apt-get update` 전에 ROS
공식 키를 최신본으로 덮어씁니다.

```
키 출처: https://raw.githubusercontent.com/ros/rosdistro/master/ros.key
키 ID  : C1CF 6E31 E6BA DE88 68B1 72B4 F42E D6FB AB17 C654 (Open Robotics)
유효기간: 2030-06-01
저장 위치: /usr/share/keyrings/ros-archive-keyring.gpg
```

키 파일을 keyring에 넣고 저장소 목록을 `signed-by=` 로 다시 써서 그 키로만 검증하게
합니다. 현재 공식 이미지에는 갱신된 키가 들어 있어 당장은 문제가 없지만, 이미지가
오래되어도 빌드가 깨지지 않도록 그대로 둡니다.

### 컨테이너 사용자

호스트와 파일 권한이 어긋나지 않도록 컨테이너에 `ubuntu` 사용자를
**uid/gid 1000** 으로 만들어 두고 그 사용자로 실행합니다. 리눅스 데스크톱의 첫 번째
사용자는 보통 1000이라서 그대로 맞습니다. 다르면 `docker-compose.yml` 의
`docker-compose.build.yml` 의 `USER_UID`, `USER_GID` 를 자기 값(`id -u`, `id -g`)으로
바꾸고 로컬 빌드하세요.
맥과 윈도우(Docker Desktop)는 Docker가 알아서 처리하므로 신경쓰지 않아도 됩니다.

## 14. GHCR 이미지 경로

이미지 경로는 `ghcr.io/wjchoi777/f1tenth_ws:latest` 로 설정되어 있습니다.
저장소 소유자가 바뀌면 아래 한 곳만 고치면 됩니다. Docker는 저장소 이름에
대문자를 허용하지 않으므로 **소문자로** 쓰세요.

| 파일 | 줄 | 내용 |
| --- | --- | --- |
| `docker-compose.yml` | 3 | `image: ghcr.io/wjchoi777/f1tenth_ws:latest` |

`.github/workflows/docker.yml` 은 `${{ github.repository_owner }}` 를 소문자로 바꿔
자동으로 쓰므로 수정할 필요가 없습니다.

### 이미지 패키지를 public으로 바꾸기

저장소가 private이면 처음 빌드된 이미지도 private입니다. 팀원이 로그인 없이
pull하려면 패키지를 public으로 바꿔야 합니다. GitHub 화면에서:

1. 저장소 페이지 오른쪽 아래 **Packages** 에서 `f1tenth_ws` 클릭
   (또는 `https://github.com/users/wjchoi777/packages/container/package/f1tenth_ws`)
2. 오른쪽 **Package settings** 클릭
3. 맨 아래 **Danger Zone** > **Change visibility** > **Public** 선택
4. 확인란에 패키지 이름(`f1tenth_ws`)을 입력하고 확정

패키지는 **첫 Actions 빌드가 끝난 뒤에** 생깁니다. 그 전에는 위 메뉴가 없습니다.

## 15. 검증 기록

Ubuntu 22.04 / Docker 29.1.3 / Docker Compose 2.40.3 (amd64) 에서 확인했습니다.

- `docker compose up -d` 성공 (ros, viz 두 서비스 기동). 로컬 빌드 경로는
  `-f docker-compose.yml -f docker-compose.build.yml` 로 확인
- 컨테이너 안 `catkin_make` 성공, 컨테이너의 `ubuntu`(1000) 와 호스트 사용자 파일
  소유권이 일치
- `roslaunch conf_speed sim.launch` 실행 후 `/scan`, `/odom`, `/drive` 확인
- `rostopic hz /scan` → **39.987Hz** (약 1500샘플/37초, min 0.024s max 0.027s,
  std dev 0.00022s). `rostopic hz /sim/scan_full` → 999.8Hz로 물리 주기는 그대로.
  `/scan_raw` 는 존재하지 않음(의도대로 비어 있음)
- `tools/ws_check.py` 로 `ws://127.0.0.1:8765` 접속 확인 (컨테이너의 Python 2.7.17과
  노트북의 Python 3 양쪽에서 실행)
  - 핸드셰이크 `101 Switching Protocols`, 서브프로토콜 `foxglove.websocket.v1`
  - `/scan` 이 `sensor_msgs/LaserScan` 으로 advertise됨
  - 4초간 메시지 153건 수신 (약 38Hz), 평균 페이로드 8697바이트
  - `/odom` 도 `nav_msgs/Odometry` 로 수신 확인
  - decimator 적용 후 브리지에서도 `/scan` 10초간 401건 수신 (40.1Hz)
- `/initialpose` 로 차 위치 재설정: `rostopic pub` 으로 x=5,y=2 전송 → `/odom` 위치가
  정확히 그 값으로 바뀜. **브리지 웹소켓을 통해서도** 확인 (foxglove 프로토콜로
  client advertise 후 ros1 직렬화한 `geometry_msgs/PoseWithCovarianceStamped` 363바이트를
  보내 x=-3.5,y=1.25 로 이동). 브리지의 `capabilities` 에 `clientPublish` 포함 확인
- 충돌 동작: 벽까지 주행 후 정지(x=50.8)하고, 그 자리에서는 `k`+`w` 로도 복구되지 않음.
  위치를 원점으로 재설정한 뒤 `k` → `/mux` 가 `[0, 1, 0, 0, 0]` 으로 켜지고 `w` 로
  재주행(x=12.5, 1.8m/s) 확인. `rosout` 로그의 `Keyboard turned on/off` 로 `k` 가
  토글인 것도 확인
- `teleop.sh`: 실제 pty로 실행해 `k`, `w` 가 `/key` 에 **정확히 2건만** 발행되고
  차가 원점에서 x=21.2까지 1.8m/s로 주행. `-it` 없이 실행하면 안내 메시지와 함께
  종료되어 EOF 폭주가 발생하지 않음
- 키보드 teleop: `rosrun f1tenth_simulator keyboard _keyboard_topic:=/key` 로 띄운 뒤
  `k` → `w` 를 보내면 `/key` 수신 2건, `/mux` 가 `[0, 1, 0, 0, 0]` 으로 전환,
  `/drive` speed 1.8, `/odom` 의 `twist.twist.linear.x` 가 **1.79999995232** 로
  유지되는 것까지 확인. 파라미터 없이 띄우면 `/keyboard` 토픽에 발행되어 아무
  반응이 없는 것도 재현함
- 시각화 (브라우저)
  - `http://localhost:8080/` → 302로 `?ds=foxglove-websocket&ds.url=ws://localhost:8765`
    로 리다이렉트, 한 번만 거쳐 200. 파라미터가 있을 때는 리다이렉트 없음(루프 없음)
  - 서빙되는 `index.html` 안에 `LICHTBLICK_SUITE_DEFAULT_LAYOUT` 으로 우리 레이아웃이
    주입된 것 확인 (JSON 파싱해서 패널 `3D!f1tenth`/`Plot!speed`, 3D 토픽
    `/map`,`/odom`,`/scan`, Plot 경로 `/odom.twist.twist.linear.x` 까지 확인)
  - Lichtblick 1.30.0 번들에서 `layoutUrl` 처리 코드를 확인: 레이아웃을 `File` 객체로
    직접 만들어 import 함수에 넘기므로 `window.showOpenFilePicker` 를 쓰지 않음
  - 레이아웃 기본값(카메라 `distance: 30`, scan 빨강 `rgba(255, 0, 0, 1)` `pointSize: 8`,
    map `alpha: 0.4`)이
    실제로 주입되는 것을 서빙된 HTML에서 다시 파싱해 확인. 설정 키 이름과 단위는
    번들의 기본값 정의에서 확인함 (직교 카메라 `top = distance/2`, scan 기본
    `pointSize: 1.5` / `colorMode: "flat"` + `flatColor`, OccupancyGrid `alpha` 기본 1)
  - `docker compose restart viz` 로는 레이아웃 변경이 반영되지 않고
    `up -d --force-recreate viz` 가 필요한 것을 실제로 비교 확인
  - 3D 패널의 색 설정값은 hex(`#ff0000`)가 아니라 `rgba(r, g, b, a)` 문자열이어야
    합니다. 번들의 3D 렌더러 청크에는 hex 파싱이 아예 없고, 기본값 자체가
    `rgba(255, 255, 255, 1)` 형식으로 생성됩니다 (`ve({r,g,b,a})`).
    hex로 적으면 점이 보이지 않습니다
  - 팀원이 Firefox에서 브리지 연결과 3D TF 표시를 확인. `Import from file...` 은
    Firefox에서 실패(`window.showOpenFilePicker is not a function`)하지만,
    기본 레이아웃 내장 방식으로 우회함
- Jetson 오프라인 브리지 설치: **실제 arm64**(`--platform linux/arm64`, QEMU)
  스톡 Melodic 컨테이너에서 네트워크를 끊고(`--network none`) `install_bridge.sh` 로
  설치 성공. `uname -m` = `aarch64`, `dpkg --print-architecture` = `arm64` 확인,
  `foxglove_bridge` / `foxglove_nodelet_manager` 노드 기동 및 8765 포트 리스닝 확인
- `.github/workflows/docker.yml`, `docker-compose.yml`, `docker-compose.x11.yml`,
  `devcontainer.json`, `layout.json`, `sim.launch` 문법 확인

### 이미지 public 전환 전 점검 (2026-10-29)

패키지를 public으로 바꾸기 전에 아래를 확인했습니다.

| 항목 | 결과 |
| --- | --- |
| Dockerfile의 `COPY`/`ADD` | **없음.** 저장소 파일이 이미지로 들어가지 않습니다 |
| 빌드 컨텍스트 | `./docker` 에 `Dockerfile` 하나뿐 |
| `/home/ubuntu/f1tenth_ws` | 이미지 안에서는 **빈 디렉터리** (마운트 지점) |
| `conf_speed` 코드 | 이미지에 없음 |
| `.git` | 업스트림 `f1tenth_simulator` clone 하나뿐 (공개 저장소, remote URL에 자격증명 없음) |
| SSH 키 / `.netrc` / `.docker` / `.git-credentials` | 없음 |
| 토큰 형태 문자열 (`ghp_`, `github_pat_`, `AKIA...`) | 0건 |
| `/etc/apt/auth.conf.d` | 비어 있음 |
| `.pem` 파일 | 시스템 CA 인증서뿐 |
| `docker history` | 비밀값 없음. build arg는 `SIM_COMMIT`, `USER_UID`, `USER_GID` 뿐 |
| 이미지 환경변수 | `PATH`, `LANG`, `LC_ALL`, `ROS_DISTRO` 뿐 |
| CI 로그 | `secrets.GITHUB_TOKEN` 은 `***` 로 마스킹. 토큰 형태 문자열 0건 |
| CI 토큰 | `docker/login-action` 에만 전달. build arg가 아니므로 레이어에 남지 않고, 런 종료와 함께 만료되는 일회용 토큰 |

라이선스는 전부 재배포를 허용합니다.

```
f1tenth_simulator MIT | foxglove_bridge MIT | ros_babel_fish MIT
rviz BSD | map_server BSD | topic_tools BSD | ackermann_msgs BSD | joy BSD | amcl LGPL
전체 패키지: BSD-3-Clause 80, Boost 63, LGPL-2.1 52, GPL-2 52, MIT 46, ... (모두 재배포 허용)
```

GPL/LGPL 구성요소는 소스 제공 의무가 따르지만, 모두 공개된 Ubuntu/ROS apt 저장소에서
그대로 받은 것이고 소스도 같은 저장소에서 공개되어 있습니다. 베이스 이미지인
`ros:melodic-ros-base` 자체가 이미 public이므로, 우리 이미지를 public으로 바꾸는 것이
새로운 라이선스 노출을 만들지는 않습니다.

참고로 이미지의 `ubuntu` 사용자는 비밀번호 없는 sudo 권한을 가집니다. 개발
컨테이너에서는 일반적인 설정이고 비밀값은 아니지만, 이미지를 받는 쪽에서는
자기 컨테이너 안의 권한이라는 점만 알아두면 됩니다.

### GitHub Actions 빌드

첫 빌드는 **성공**했습니다 (12분 55초).

```
run 40842488574 / workflow_dispatch / main / success
pushed manifest: sha256:e4a23f52796bb69163eafab67c7f81a03c2cce8c5a924450b0607ab5f3708eca
platforms: linux/amd64, linux/arm64
```

브랜치를 새로 만드는 첫 push에서는 경로 필터(`paths: docker/**`)가 비교 대상이 없어
자동 실행이 걸리지 않습니다. 그때는 Actions 탭에서 **Run workflow**(workflow_dispatch)로
수동 실행하세요. 이후 `docker/` 를 고쳐서 push하면 자동으로 빌드됩니다.

### 아직 직접 확인하지 못한 것

- **브라우저 화면에 패널이 그려지는 것**: 검증 환경에 브라우저 자동화가 없어, 주입된
  레이아웃이 실제로 렌더링되는 모습은 직접 보지 못했습니다. HTML에 레이아웃이
  주입되는 것과 브리지에서 데이터가 나가는 것까지는 위와 같이 확인했습니다.
- **arm64 이미지로 실제 개발**: 이미지가 arm64로 빌드되어 올라간 것은 확인했지만,
  Apple Silicon 맥에서 그 이미지를 받아 시뮬레이터를 돌려본 사람은 아직 없습니다.
  맥 팀원이 처음 실행할 때 확인해 주세요.
- **publish 도구로 클릭-드래그**: 브라우저 자동화가 없어 마우스 조작은 대신 해보지
  못했습니다. 같은 경로(브리지 웹소켓 → `/initialpose`)로 차가 옮겨지는 것은
  프로토콜 수준에서 확인했습니다.

## Scan 분리 및 M2 masking

`/scan` → `scan_mask` → `/scan_raw`(안전 지표 d_min), `/scan_loc`(localization).
물리 환경과 원본 scan은 변경하지 않는다. 기본은 **항상 적용**(always)이고, 시뮬에서는 `mask_mode:=segment`로 경로 구간 안에서만 적용할 수 있다([연구 파이프라인](#연구-파이프라인-amclconfidence속도-제어)).
시뮬레이터 관측 시야는 270°(±2.35619449 rad), 1081빔으로 설정하고,
기존 1000Hz 입력의 1/25을 통과시켜 약 40Hz를 유지한다.

```bash
docker exec -it -u ubuntu f1tenth-melodic bash
source /home/ubuntu/f1tenth_ws/devel/setup.bash
rosnode list  # 기존 sim.launch가 있으면 중복 실행하지 않는다
roslaunch conf_speed sim.launch scan_mask_level:=L2
# 다른 터미널에서 같은 ROS 환경을 source한 후 실행
rostopic pub -1 /scan_mask/set_level std_msgs/String "data: 'L0'"
rostopic echo /scan_mask/state
```

AMCL은 `launch/amcl.launch`에서 `scan`을 `/scan_loc`로 remap해 쓴다(sim.launch 기본 포함, `amcl:=false`로 끔).
안전 지표는 반드시 `/scan_raw`를 사용한다. Lichtblick 기본 3D 패널은
원본을 빨강(큰 점), localization 입력을 청록(작은 점)으로 겹쳐 표시한다.
기존에 저장된 브라우저 레이아웃을 쓰는 경우 `foxglove/layout.json`을 다시 가져온다.

### 파라미터와 재현성

모든 노드 설정은 `src/conf_speed/config/scan_mask.yaml`에 있다.

| 파라미터 | 의미 |
|---|---|
| input_topic / raw_topic / loc_topic | 입력, 원본 출력, masking 출력 토픽 |
| level_topic / state_topic | 레벨 변경 String 입력 / JSON String 상태 출력 |
| level | 초기 레벨; sim.launch의 scan_mask_level 인자가 덮어쓴다 |
| seed | 난수 seed, 기본 42 |
| no_return | `inf`(기본), `nan`, `over_max` |
| over_max_margin | over_max에서 입력 range_max에 더하는 양수 거리(m) |
| queue_size | 입력 및 출력 큐 크기 |
| state_rate | 상태 발행 주기(Hz), 기본 2 |
| levels.*.angle_intervals | laser frame rad 구간 목록, 양 끝 포함; 빈 목록이면 비활성 |
| levels.*.random_drop_ratio | 각도 구간 **밖에 남은 빔** 중 탈락 비율; 0이면 비활성 |

L0는 무변경이다. L1은 [-0.35, 0.35] rad와 잔여 빔의 10%,
L2는 [-0.8, 0.8] rad와 잔여 빔의 30%이다.
**강도 숫자는 임시값이며 Phase 8 전에 동결한다.** 검증 결과에 맞춰 강도를 조정하지 않았다.
랜덤 탈락 수는 `floor(잔여 빔 수 × 비율)`로, 중복 없이 매 scan마다 선택한다.
이미 무반사인 빔도 모집단에 포함한다. 따라서 실제 유효 반사의 추가 손실 수와 선택 수는 다를 수 있다.
각도 구간 중첩은 한 번만 센다. ranges 이외의 필드와 header 전체는 보존한다.
rospy가 보통 출력 header.seq를 덮어쓰므로 이 노드는 직렬화 시 그 자동 갱신을 막는다.

노드 시작과 **다른 레벨로 전환할 때** 난수열을 seed로 초기화한다.
동일 레벨 명령은 난수열을 초기화하지 않는다. 같은 seed, scan 형상, 입력 처리 순서,
레벨 전환 순서와 Python 2 런타임에서 같은 masking 순서를 얻는다.
실시간 입력 누락이나 전환 시점이 다르면 동일 timestamp에 같은 패턴을 보장하지 않는다.
잘못된 레벨 명령은 경고 후 무시한다. 레벨 전환과 scan 처리는 잠금으로 직렬화한다.

기본 `inf`는 Melodic AMCL의 `likelihood_field` / `likelihood_field_prob`가
최대 거리 이상의 관측을 건너뛰기 때문에 선택했다.
`nan`도 이 두 모델에서는 건너뛰지만 다른 소비자에서의 취급 차이가 있다.
`over_max`는 range_max + margin으로 같은 최대 거리 조건을 만족한다.
**AMCL의 `beam` 모델은 동일한 무시 동작을 보장하지 않으므로 이 실험에는 사용하지 않는다.**
근거: [Melodic AMCL laser 모델 소스](https://github.com/ros-planning/navigation/blob/melodic-devel/amcl/src/amcl/sensors/amcl_laser.cpp).
이는 Confidence가 실제 오차를 측정한다는 의미가 아니다.

`/scan_mask/state`는 latched JSON String으로 레벨, 실제 프리셋, seed, 무반사 방식,
토픽 설정, always 모드, epoch, 처리 scan 수, 마지막 scan의 timestamp/seq,
각도/랜덤 선택 빔 수와 callback 처리 시간을 주기적으로 기록한다.
레벨 명령 직후에도 발행한다. rosbag에 두 출력 scan 및 state를 함께 기록한다.
state는 저주기 조건 태그이며 모든 scan별 감사 로그는 아니다.
`processing_ms`는 callback 진입부터 마스킹과 두 publish 호출 완료까지의 wall time이다.
네트워크 전달 완료나 AMCL 처리 시간은 포함하지 않는다.

### 구간 열화 설계 (시뮬 구현, 실차 미구현)

localization pose로 s_start~s_end를 판정하면 열화가 판정 입력을 바꾸는 순환이 생긴다.
시뮬은 분석/실험 트리거 전용 `/gt_pose`로 구간을 판정할 수 있지만,
이 값은 속도 제어 로직에 사용하지 않는다. 실차 선택지는 다음과 같다.

| 실차 트리거 | 장점 | 단점 |
|---|---|---|
| 출발 기준점 + 휠 엔코더/IMU 누적 거리 | localization과 독립, 외부 시설 불필요 | 슬립/누적 오차로 구간 경계 이동; 매 lap 기준점 재설정 필요 |
| 고정 광센서·바닥 마커·RFID의 진입/이탈 이벤트 | 물리 위치로 반복 가능, localization과 독립 | 센서/설치 필요, 누락 이벤트 처리와 시간 동기화 필요 |
| 외부 카메라 또는 모션캡처 | 공간 구간을 직접 판정하고 검증 가능 | 비용, 가림, 설치·보정 범위 제한 |
| 출발 후 고정 시간 또는 수동 버튼 | 구현 단순, 초기 점검에 적합 | 속도 조건마다 실제 구간이 달라져 본 비교 실험에는 부적합 |

실차는 고정 진입/이탈 마커를 우선 검토하고, 설치가 어렵다면 기준점으로 리셋하는
엔코더/IMU 거리 방식을 검토한다. 선택 방식, 경계 오차 허용치, 이벤트 누락 시 정책,
독립적인 경계 검증 절차를 Phase 8 전에 정한다. scan_mask 노드 자체는 pose/GT를 구독하지 않는다.
시뮬은 `segment_trigger` 노드가 `/gt_pose`로 판정해 `/scan_mask/set_level`을 보낸다(실험 장치, 제어기는 구독하지 않음).

### 컨테이너 검증

```bash
docker exec -u ubuntu f1tenth-melodic bash -lc '
  source /home/ubuntu/f1tenth_ws/devel/setup.bash
  cd /home/ubuntu/f1tenth_ws
  catkin_make
  rosnode list
  python src/conf_speed/tests/verify_scan_mask.py
'
```

검증 스크립트는 기존 ROS master가 있으면 중단한다. 자체 sim.launch 하나를 시작하고
L0/L2를 각각 6초간 수집하여 header/값의 직렬화 일치, 각도/빔 수, masking 수,
상태 전환, 약 40Hz를 확인한다. 합성 입력으로 seed 재현성 및 세 무반사 방식을 검사한다.
검증용 launch 프로세스 그룹은 성공/실패와 관계없이 finally에서 종료한다.
`/tmp/scan_mask_verify_launch.log`에 launch 로그를 남긴다.
관측자 수신 시각 차이는 콜백 스케줄링 영향을 받으므로 순수 노드 지연과 구분한다.

2026-11-09 노트북의 f1tenth-melodic 컨테이너(Python 2.7.17) 측정 결과:

| 항목 | L0 | L2 |
|---|---:|---:|
| 입력/원본/열화 대응 scan 수 | 241 | 240 |
| /scan_raw 주기 | 40.002 Hz | 40.001 Hz |
| /scan_loc 주기 | 40.001 Hz | 40.001 Hz |
| callback 평균 / 관측 최대 | 0.234 / 0.436 ms | 0.990 / 1.456 ms |
| 관측자 수신 시각 차이 평균 / 최대 | 0.569 / 3.689 ms | 1.304 / 4.576 ms |
| masking 빔 수 | 0 | 581 (각도 367 + 잔여 714 중 214) |

angle_min/max는 -2.356194496 / +2.356194496 rad, 1081빔이었다.
원본 출력은 전체 직렬화 바이트가 입력과 같았고 L0도 같았다.
L2는 지정 구간과 잔여 비율을 만족했고 ranges 외 필드는 같았다.
실행 중 L0→L2 상태 전환과 세 무반사 방식의 동일 seed 재현성 검증을 통과했다.
1000회 L2 순수 masking 측정은 평균 0.485ms, p95 0.563ms, 최대 0.870ms였다.
callback 측정은 2Hz state에 기록된 표본이며 모든 callback의 최대 지연 보장은 아니다.
노트북에서 측정한 값으로 Jetson의 실시간 성능을 보장하지 않는다.

## 연구 파이프라인 (AMCL·Confidence·속도 제어)

2~6단계 구현이다. 숫자는 모두 **DRAFT**이며 동결 절차는
[docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md), 실차 절차는
[docs/JETSON_VALIDATION.md](docs/JETSON_VALIDATION.md)에 있다.

| 노드 | 입력 → 출력 | 설정 |
|---|---|---|
| amcl | `/scan_loc` → `/amcl_pose`, TF map→odom | `config/amcl.yaml` |
| odom_noise (시뮬 전용) | `/sim/odom_true` → `/odom`, TF odom→base_link | `config/odom_noise.yaml` |
| confidence | `/amcl_pose` → `/confidence` (`conf_speed/Confidence`) | `config/confidence.yaml` |
| speed_controller | TF map→base_link, `/confidence` → `/ackermann_cmd`, `/speed_control/state` | `config/controller.yaml` |
| d_min | `/scan_raw` → `/safety/d_min` (`conf_speed/DMin`) | `config/d_min.yaml` |
| segment_trigger (시뮬 전용) | `/gt_pose` → `/scan_mask/set_level`, `/segment_trigger/state` | `config/segment_trigger.yaml` |

- AMCL을 켜면 시뮬레이터 TF는 `odom→base_link`로 내려가고, odom 노이즈를 켜면(기본) 시뮬레이터의
  참 odom은 `/sim/odom_true`로 바뀌어 노이즈 노드만 읽는다. 시뮬 odom을 그대로 쓰면 AMCL이 scan 없이도
  맞아서 열화 효과가 사라지기 때문이다.
- 제어기 조향은 AMCL pose 기반 pure pursuit(levine 루프, `config/paths/levine_loop.csv`)다.
  최저 속도와 ±0.21rad 클리핑은 제어기에서만 한다. 시뮬에서는 `/ackermann_cmd`를 relay로 mux의
  nav 채널(`/nav`)에 넣으므로 `/key`에 `n`을 보내야 주행한다.
- `behavior_controller`는 이제 실제 scan 형상(270도, 1081빔)으로 TTC를 계산한다.
  이전에는 params.yaml 기본값(360도, 1080빔)을 써서 각도표가 어긋났다.

```bash
# 손으로 보기: 제어기와 구간 열화를 켜고 띄운 뒤 enable
roslaunch conf_speed sim.launch controller:=true condition:=P mask_mode:=segment segment_level:=L2
rostopic pub -1 /key std_msgs/String "n"
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"

# 자동 실행(별도 master 포트, rosbag + manifest)과 분석
export ROS_MASTER_URI=http://localhost:11312
python src/conf_speed/tools/run_experiment.py --phase pilot --out ~/conf_speed_runs --b1-file <b1.yaml>
python src/conf_speed/tools/analyze_runs.py ~/conf_speed_runs
python src/conf_speed/tests/test_logic.py      # 계산식 단위 테스트(ROS master 불필요)
```

## 실차 bringup과 trial 운영 (복도 직선 편도)

실험은 복도 코스를 편도로 한 번 통과하는 trial 단위다. 구조와 근거는
[docs/experiment_design.md](docs/experiment_design.md)에 있다. 코스 기하(출발점, 구간, 박스)는 `config/course.yaml`,
trial 운영 설정은 `config/trial.yaml`에 있다(전부 실측 후 확정).

```bash
# 코스 기준 경로 생성과 곡률·여유 검사(직선, boxes.count 0. S자 설정은 비활성)
python src/conf_speed/tools/make_course_path.py
python src/conf_speed/tests/test_course.py
```

`car.launch`는 기본(`bringup:=true`)으로 `car_bringup.launch`를 포함한다.

| 노드 | 역할 | 설정 |
|---|---|---|
| vesc_driver_node | VESC 시리얼 드라이버. 속도 ±5000 ERPM, 서보 0.27~0.80 | `config/car_bringup.yaml` |
| ackermann_to_vesc_node | `/ackermann_cmd` → `/commands/motor/speed`, `/commands/servo/position` | `config/car_vesc.yaml` |
| vesc_to_odom | `/sensors/core` → `/odom`, TF odom→base_link(`odom_tf` 인자) | `config/car_vesc.yaml`, `car_bringup.yaml` |
| urg_node | Hokuyo 192.168.0.10 → `/scan`(frame `laser`) | `config/car_bringup.yaml` |
| laser_static_tf | TF base_link→laser(오프셋 측정 후 확정) | `config/car_bringup.yaml` |
| trial_distance | `/odom` → `/trial/distance`, `/trial/reset_distance` 서비스 | `config/trial.yaml` |

> **경고: 다른 bringup과 같이 띄우지 마세요.** Jetson에는 같은 하드웨어를 여는 launch가 여러 개 있습니다.
> `robo/inha.launch`, `robo/joy_teleop.launch`(inha와 같이 쓰는 경우), `robo/mapping.launch`,
> `k3/k3.launch`, `k3/joy_to_vesc.launch`, `k3/start.launch`, `sensor_bundle/sensor_bundle_all.launch`,
> KORA_K3 launch들, `racecar/teleop.launch`가 VESC 드라이버나 urg_node를 띄웁니다.
> 같이 띄우면 다음 문제가 생깁니다.
> - VESC 드라이버 두 개가 `/dev/ttyACM0`를 동시에 열어 패킷이 섞인다(`Out-of-sync with VESC`). 같은 이름(`vesc_driver_node`)이면 앞 노드가 꺼진다
> - urg_node 두 개가 라이다 하나에 접속을 다툰다
> - 변환 파라미터(`speed_to_erpm_gain` 등)가 루트 네임스페이스에서 서로 덮어쓴다
> - 제어 명령 발행자가 둘이 되어(예: 조이스틱과 제어기) 기록과 실제 명령이 달라진다
>
> 띄우기 전에 `rosnode list`로 확인하고, 이미 bringup이 떠 있으면 그쪽을 끄거나 `bringup:=false`로 띄웁니다.

```bash
# 세션 시작: 조건과 레벨을 정해 띄운다(제어기는 disabled로 시작하고 0 명령을 내므로 서보가 중앙으로 간다)
# map과 path_file 기본값은 course.yaml의 코스와 같다. 다른 코스를 쓸 때만 넘긴다.
roslaunch conf_speed car.launch controller:=true condition:=B0 scan_mask_level:=L0

# 하드웨어와 기록만 점검할 때(구동 명령 없음). controller 기본값이 false다
roslaunch conf_speed car.launch

# trial마다: 차를 출발 마커에 놓은 뒤
python src/conf_speed/tools/start_trial.py --condition B0 --level L0 --trial 1 --placement "marker ok"
# 출발은 사람이 다른 터미널에서
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
# 정지 후 disable, start_trial 터미널에서 Ctrl+C → 결과 입력 → ~/conf_speed_trials/trials.csv

# AMCL 초기 위치만 다시 보낼 때
python src/conf_speed/tools/set_initial_pose.py
python src/conf_speed/tests/test_trial.py        # trial 계산 단위 테스트(ROS master 불필요)
```

주의: 현재 제어기 경로는 닫힌 루프 전용이라 직선 편도 경로로는 아직 주행할 수 없다(다음 작업, 설계 문서 7.3절).
주행 거리 기반 열화 구간과 자동 정지도 설계만 있다(7.1, 7.2절).
