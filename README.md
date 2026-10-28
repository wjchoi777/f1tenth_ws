# f1tenth_ws

F1TENTH 팀 공용 개발 환경입니다. 이 저장소 폴더 자체가 catkin 워크스페이스이고,
Docker 컨테이너 안에서 ROS Melodic + f1tenth_simulator를 돌립니다.
화면은 브라우저로 접속하는 VNC(noVNC)로 봅니다.

- 실차: F1TENTH / Jetson Nano / Ubuntu 18.04 / ROS Melodic / Python 2 / catkin_make
- 개발 환경: 컨테이너 안이 실차와 같은 ROS Melodic + Python 2
- 접속 주소: http://localhost:6080 (VNC 비밀번호: `ubuntu`)
- 컨테이너 이름: `f1tenth-melodic`
- 컨테이너 사용자: `ubuntu` (uid 1000), 워크스페이스 경로 `/home/ubuntu/f1tenth_ws`

## 1. OS별 사전 준비

### Ubuntu (노트북)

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

> 이미 Ubuntu 기본 저장소의 `docker.io`를 쓰고 있다면 위 1번을 건너뛰고
> Ubuntu 쪽 패키지로 Compose만 추가해도 됩니다. 패키지 이름이 다릅니다.
>
> ```bash
> sudo apt-get install -y docker-compose-v2 docker-buildx
> ```
>
> Docker 공식 저장소를 등록하지 않은 상태에서는 `docker-compose-plugin`,
> `docker-buildx-plugin` 이라는 이름의 패키지가 없습니다.

### macOS (맥북)

1. Docker Desktop for Mac 설치 (Apple Silicon이면 Apple Chip용 설치 파일)
2. Docker Desktop > Settings > Resources에서 메모리를 **4GB 이상**으로 올린다.
   (시뮬레이터 + RViz + 데스크톱 환경을 같이 띄우므로 기본 2GB로는 모자랍니다)
3. Apple Silicon 맥은 아래 "Apple Silicon 관련" 항목을 먼저 읽어주세요.

### Windows

1. WSL2 설치 (관리자 PowerShell)

   ```powershell
   wsl --install
   ```

2. Docker Desktop for Windows 설치 후 Settings > General에서
   "Use the WSL 2 based engine"을 켠다.
3. Settings > Resources > WSL Integration에서 쓰는 배포판(예: Ubuntu)을 켠다.
4. 저장소는 Windows 쪽(`C:\...`)이 아니라 **WSL 파일 시스템 안**(`~/`)에 clone하는 게
   훨씬 빠릅니다. WSL 터미널에서 작업하세요.

## 2. 실행 방법

```bash
git clone <이 저장소 주소> ~/f1tenth_ws
cd ~/f1tenth_ws
docker compose up -d --build
```

첫 빌드는 베이스 이미지(약 5GB) 다운로드 + 시뮬레이터 컴파일 때문에 시간이 걸립니다.
빌드가 끝나면 브라우저에서 http://localhost:6080 에 접속합니다.
비밀번호를 물어보면 `ubuntu` 입니다.

컨테이너 관리:

```bash
docker compose ps        # 상태 확인
docker compose logs -f   # 로그 보기
docker compose stop      # 정지
docker compose down      # 정지 + 컨테이너 삭제 (이미지는 남음)
```

## 3. 컨테이너 안에서 빌드하고 시뮬레이터 돌리기

브라우저 화면(localhost:6080)에서 바탕화면의 **Terminator** 아이콘을 눌러 터미널을 엽니다.

워크스페이스 빌드:

```bash
cd ~/f1tenth_ws
catkin_make
source devel/setup.bash
```

시뮬레이터 실행:

```bash
roslaunch f1tenth_simulator simulator.launch
```

RViz 창이 뜨고 차량과 라이다 스캔이 보입니다. 다른 터미널에서 확인:

```bash
rostopic list
rostopic echo /scan -n 1
rostopic hz /odom
```

주요 토픽:

| 토픽 | 타입 | 설명 |
| --- | --- | --- |
| `/scan` | `sensor_msgs/LaserScan` | 라이다 스캔 |
| `/odom` | `nav_msgs/Odometry` | 오도메트리 |
| `/drive` | `ackermann_msgs/AckermannDriveStamped` | 주행 명령 (속도/조향) |

키보드로 몰아보려면 시뮬레이터가 돌아가는 상태에서 RViz 창을 클릭하고
`k`를 눌러 keyboard 모드로 바꾼 뒤 `w/a/s/d`를 씁니다.

`.bashrc`에 아래 두 줄이 이미 들어가 있어서 터미널을 새로 열면 자동으로 환경이 잡힙니다.

- `/opt/sim_ws/devel/setup.bash` (이미지 안에 미리 빌드된 시뮬레이터)
- `/home/ubuntu/f1tenth_ws/devel/setup.bash` (우리 워크스페이스, 빌드돼 있을 때만)

## 4. 고정한 f1tenth_simulator 버전

```
리포지토리: https://github.com/f1tenth/f1tenth_simulator (ROS1)
커밋: 6b8adede93f00e1f56d924d998024ee5f2b51e13
```

이미지 안의 `/opt/sim_ws`에 이 커밋으로 clone/checkout해서 `catkin_make`로 빌드해 둡니다.
팀원 전원이 같은 시뮬레이터 버전을 쓰기 위한 고정이므로, 버전을 올릴 때는
`docker/Dockerfile`의 `SIM_COMMIT` 값만 바꾸고 다시 `docker compose up -d --build` 합니다.

## 5. ROS apt 서명 키 관련

2025년에 ROS apt 저장소 서명 키가 만료돼서, 예전에 만들어진 Melodic 이미지는
`apt-get update`가 `EXPKEYSIG`로 실패할 수 있습니다.
그래서 Dockerfile에서 `apt-get update` 전에 ROS 공식 키를 최신본으로 덮어씁니다.

```
키 출처: https://raw.githubusercontent.com/ros/rosdistro/master/ros.key
키 ID  : C1CF 6E31 E6BA DE88 68B1 72B4 F42E D6FB AB17 C654 (Open Robotics)
유효기간: 2030-06-01 까지
저장 위치: /usr/share/keyrings/ros-archive-keyring.gpg
```

키 파일을 받아 keyring에 넣고, `/etc/apt/sources.list.d/ros-latest.list`를
`signed-by=`로 다시 써서 그 키로만 ROS 저장소를 검증하게 합니다.
(ROS 공식 설치 문서에서 안내하는 방식이며, Melodic/bionic용 `ros-apt-source` deb 패키지는
배포되지 않아서 keyring 파일을 직접 넣는 방법을 씁니다.)

## 6. Apple Silicon 관련

`tiryoh/ros-desktop-vnc:melodic`의 아키텍처 지원을 직접 확인했습니다.

```
$ docker manifest inspect tiryoh/ros-desktop-vnc:melodic
linux/amd64  O
linux/arm64  O
```

**arm64(Apple Silicon) 이미지가 있습니다.** ROS Melodic apt 저장소도
`packages.ros.org/ros/ubuntu bionic`에 `arm64` 바이너리를 제공합니다
(`Architectures: i386 amd64 arm64 armhf`).
따라서 Apple Silicon 맥에서는 에뮬레이션 없이 네이티브 arm64로 돌아갑니다.
`docker-compose.yml`에 `platform`을 고정해 두지 않은 이유입니다.

다만 팀 검증은 amd64(Ubuntu 22.04)에서만 했습니다.
arm64에서 빌드나 실행이 깨지면 `docker-compose.yml`의 `f1tenth` 서비스에
아래 한 줄을 추가해서 amd64 이미지를 강제로 쓰세요.

```yaml
    platform: linux/amd64
```

이 경우 Docker Desktop > Settings > General에서
**"Use Rosetta for x86_64/amd64 emulation on Apple Silicon"** 을 켜야 하고,
속도는 네이티브보다 많이 느려집니다.

## 7. Jetson Nano(실차)로 코드 옮기기

실차 Jetson에는 이 Docker 환경을 올리지 않습니다. 실차는 이미 ROS Melodic + Python 2라서
우리 패키지만 복사해서 다시 빌드하면 됩니다.

1. `src/conf_speed` 폴더만 USB에 복사합니다. (`build/`, `devel/`은 복사하지 않습니다)
2. Jetson에서 USB의 `conf_speed`를 `~/catkin_ws/src/`에 넣습니다.

   ```bash
   cp -r /media/<USB경로>/conf_speed ~/catkin_ws/src/
   ```

3. Jetson에서 다시 빌드합니다.

   ```bash
   cd ~/catkin_ws
   catkin_make
   source devel/setup.bash
   ```

빌드 산출물(`build/`, `devel/`)은 아키텍처가 달라서(x86_64 vs aarch64) 그대로 못 씁니다.
항상 Jetson에서 `catkin_make`를 다시 돌려야 합니다.
Python 노드는 Python 2에서 동작하도록 작성합니다.

## 8. 폴더 구조

```
f1tenth_ws/
├── docker/
│   └── Dockerfile
├── docker-compose.yml
├── src/
│   └── conf_speed/          # 우리 패키지 (rospy, sensor_msgs, std_msgs, nav_msgs, ackermann_msgs)
│       ├── CMakeLists.txt
│       ├── package.xml
│       ├── scripts/         # 노드 (.py, Python 2)
│       ├── launch/
│       └── config/
├── .gitignore
└── README.md
```

`build/`, `devel/`, `install/`, `logs/`, `*.bag`, 그리고 catkin이 자동 생성하는
`.catkin_workspace`와 `src/CMakeLists.txt` 심볼릭 링크는 git에 올리지 않습니다.

## 9. 검증 기록

Ubuntu 22.04 / Docker 29.1.3 / Docker Compose 2.40.3 (amd64)에서 확인했습니다.

- `docker compose up -d --build` 성공 (BuildKit으로 전체 재빌드)
  - ROS 키 교체 후 `apt-get update`에 `EXPKEYSIG` / `NO_PUBKEY` 경고 없음
  - `/opt/sim_ws` catkin_make 100% 완료
  - 컨테이너 `f1tenth-melodic` 기동, `0.0.0.0:6080->80/tcp`
- 컨테이너 안 `~/f1tenth_ws`에서 `catkin_make` 성공, `rospack find conf_speed`가
  `/home/ubuntu/f1tenth_ws/src/conf_speed`로 잡힘
- `roslaunch f1tenth_simulator simulator.launch` 실행 후 토픽 확인

  | 토픽 | 타입 |
  | --- | --- |
  | `/scan` | `sensor_msgs/LaserScan` |
  | `/odom` | `nav_msgs/Odometry` |
  | `/drive` | `ackermann_msgs/AckermannDriveStamped` |

- `/scan`, `/odom` 모두 약 1000Hz로 발행 (시뮬레이터 기본 `update_pose_rate: 0.001`)
- http://localhost:6080 noVNC 응답 200

### 알려진 로그 메시지

조이스틱을 연결하지 않으면 시뮬레이터 로그에 아래 에러가 1초마다 반복됩니다.
동작에는 문제가 없고, 키보드(`k`) 조작이나 토픽 발행은 정상입니다.

```
[ERROR] Couldn't open joystick /dev/input/js0. Will retry every second.
```
