# OSQP 설치: Jetson Nano (aarch64, Ubuntu 18.04, ROS Melodic)

> 상태: 노트북 컨테이너는 설치 완료(2026-11-20, `docker/Dockerfile`). Jetson은 절차만 정리했고 아직 설치하지 않았다.
> 2026-11-13 Jetson 확인값: aarch64, Ubuntu 18.04.6, CMake 3.10.2, GCC 7.5.0(C++14 지원), libeigen3-dev 3.3.4, OSQP 미설치,
> 메모리 3.9 GB, 디스크 여유 32 GB.

## 버전 선택

| 항목 | 선택 | 이유 |
|---|---|---|
| OSQP | **v0.6.3 (C 라이브러리)** | 0.6.x는 C API가 오래 안정적이고 CMake 3.10에서 빌드된다. 1.0 이후는 API가 바뀌었다 |
| C++ 연결 | OSQP C API를 MPC 노드에서 직접 호출 | 의존성을 하나 줄인다. Eigen 희소 행렬 → CSC 변환만 직접 한다 |
| (선택) osqp-eigen | OSQP 0.6.x와 맞는 버전(0.8.x 계열)을 고른다 | 쓰려면 설치 후 빌드로 호환을 확인한다 |
| 링크 | 정적 라이브러리 `osqpstatic` | 실행할 때 `LD_LIBRARY_PATH`를 신경 쓰지 않아도 된다 |
| 설치 위치 | `~/opt/osqp` (sudo 불필요) | 지우기 쉽고, 다른 ROS 워크스페이스와 섞이지 않는다 |

ROS Melodic apt 저장소에는 OSQP 패키지가 없다(`ros-melodic-osqp` 없음). 소스로 빌드한다.

## A. git으로 설치 (Jetson에 인터넷이 있을 때)

```bash
mkdir -p ~/third_party && cd ~/third_party
git clone --recursive --branch v0.6.3 --depth 1 https://github.com/osqp/osqp.git
cd osqp
git submodule status
mkdir -p build && cd build
cmake -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=$HOME/opt/osqp ..
make -j2
make install
```

- `--recursive`가 필요하다. 선형 시스템 솔버 QDLDL이 하위 모듈이다. `git submodule status`에 qdldl이 보여야 한다.
- Jetson Nano 메모리가 작으니 `make -j2`로 빌드한다(몇 분 걸린다).
- 설치되면 `~/opt/osqp/include/osqp/`, `~/opt/osqp/lib/libosqp.a`, `~/opt/osqp/lib/libosqp.so`, `~/opt/osqp/lib/cmake/osqp/`가 생긴다.

## B. 오프라인 설치 (Jetson에 인터넷이 없을 때)

인터넷이 되는 PC(운영체제 무관)에서 소스를 하위 모듈까지 받아 묶는다.

```bash
git clone --recursive --branch v0.6.3 --depth 1 https://github.com/osqp/osqp.git
cd osqp && git submodule status && cd ..
tar czf osqp-v0.6.3-src.tar.gz osqp
sha256sum osqp-v0.6.3-src.tar.gz > osqp-v0.6.3-src.tar.gz.sha256
```

USB로 Jetson에 옮긴 뒤:

```bash
cd ~/third_party
sha256sum -c /media/<USB>/osqp-v0.6.3-src.tar.gz.sha256
tar xzf /media/<USB>/osqp-v0.6.3-src.tar.gz
cd osqp && mkdir -p build && cd build
cmake -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=$HOME/opt/osqp ..
make -j2 && make install
```

소스를 옮겨 Jetson에서 직접 빌드하는 쪽이 가장 단순하다. 바이너리를 다른 곳에서 만들려면 aarch64 환경이 필요하다
(예: `docker run --platform linux/arm64`, 이 저장소의 `jetson/fetch_bridge_debs.sh`처럼 QEMU 사용). 빌드가 짧아서 권장하지 않는다.

## 설치 확인

```bash
ls ~/opt/osqp/lib ~/opt/osqp/include/osqp
ls ~/opt/osqp/lib/cmake/osqp
cd ~/third_party/osqp/build && ls out
./out/osqp_demo
```

`osqp_demo`가 예제 QP를 풀고 `status: solved`를 출력하면 정상이다(빌드 설정에 따라 데모가 없으면 이 단계는 건너뛴다).

## catkin 패키지에서 쓰기 (MPC 노드, C++14)

MPC 노드는 별도 패키지가 아니라 기존 `conf_speed` 패키지에 넣는다(M2와 충돌을 줄이려고 CMakeLists.txt 끝의
"MPC 시작/끝" 구역에 모아 둔다). 실제로 들어간 줄은 `src/conf_speed/CMakeLists.txt`를 보면 된다.

```cmake
add_compile_options(-std=c++14 -O2)
find_package(Eigen3 REQUIRED)
find_package(osqp REQUIRED)
include_directories(${EIGEN3_INCLUDE_DIR})
add_executable(mpc_node src/mpc/mpc_node.cpp ...)
# 정적 라이브러리는 dl, m을 직접 붙여야 한다(아래 주의 참고)
target_link_libraries(mpc_node ${catkin_LIBRARIES} osqp::osqpstatic ${CMAKE_DL_LIBS} m)
```

### 주의: 2026-11-20 컨테이너에서 확인한 두 가지

문서 초안의 예시로는 빌드가 되지 않았다. 둘 다 OSQP 0.6.3에서 실제로 걸린 문제다.

| 증상 | 원인 | 해결 |
|---|---|---|
| `fatal error: osqp/osqp.h: No such file or directory` | `osqp::osqpstatic`의 INTERFACE 포함 경로가 이미 `<prefix>/include/osqp`를 가리킨다. 디렉토리가 한 단계 겹친다 | 코드에서 `#include <osqp.h>`로 쓴다 (`<osqp/osqp.h>` 아님) |
| `undefined reference to 'dlerror'` 등 | 0.6.3의 `osqpstatic` 내보내기 대상이 `dl`, `m` 의존을 전달하지 않는다 | `target_link_libraries`에 `${CMAKE_DL_LIBS} m`을 같이 쓴다 |

Jetson도 같은 0.6.3이라 같은 문제가 생긴다. 실차 빌드 때 이 두 줄을 먼저 확인한다.

빌드할 때 설치 위치를 알려 준다(워크스페이스마다 한 번):

```bash
cd ~/conf_ws
catkin_make -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
```

- `find_package(osqp)`가 실패하면 `-Dosqp_DIR` 경로에 `osqp-config.cmake`나 `osqpConfig.cmake`가 있는지 본다.
- 정적 링크라 실행할 때 추가 환경 변수가 필요 없다. 공유 라이브러리로 링크하면 `LD_LIBRARY_PATH`에 `~/opt/osqp/lib`를 넣어야 한다.
- AGENTS.md 규칙대로 catkin_make만 쓴다.

## 개발 컨테이너 (노트북, 설치 완료)

팀 전체가 같은 솔버를 쓰도록 OSQP를 이미지에 넣었다(`docker/Dockerfile`, 2026-11-20). 연구 코드는 넣지 않고
환경만 넣는다(AGENTS.md). 솔버 버전이 노트북과 실차에서 다르면 풀이 시간과 수렴이 달라져 튜닝값을 옮길 수 없다.

| 항목 | 노트북 컨테이너 | Jetson |
|---|---|---|
| OSQP | v0.6.3 (이미지 안에서 소스 빌드) | v0.6.3 (위 A 또는 B 절차) |
| 설치 위치 | `/opt/osqp` | `~/opt/osqp` |
| `find_package` 경로 | `ENV osqp_DIR=/opt/osqp/lib/cmake/osqp` (플래그 불필요) | `catkin_make -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp` |
| Eigen3 | 3.3.4 (apt 목록의 `ros-melodic-robot-state-publisher`가 이미 끌어온다) | 3.3.4 (`libeigen3-dev`) |
| C++ 래퍼 | 없음. C API 직접 호출 | 없음 |

설치 위치가 다르므로 `CMakeLists.txt`에는 경로를 박지 않는다. 컨테이너는 `osqp_DIR` 환경 변수로, 실차는
`catkin_make -Dosqp_DIR=...`로 넘긴다.

이미지 빌드와 확인:

```bash
docker compose -f docker-compose.build.yml build ros
docker run --rm f1tenth_ws-ros bash -lc 'ls /opt/osqp/lib; echo $osqp_DIR'
```

`libosqp.a`, `libosqp.so`, `libqdldl.a`, `libqdldl.so`, `cmake/`가 보이면 정상이다.

주의: 이 이미지의 apt 저장소(`snapshots.ros.org`)는 현재 서명 키 검증이 깨져 있어서, 새로 추가하는 레이어에서
`apt-get update`를 하면 빌드가 멈춘다(2026-11-20 확인). OSQP 레이어는 apt를 쓰지 않는다. apt 패키지를 더 넣어야
하면 키 문제를 먼저 고쳐야 한다.

주의 2(2026-11-23): bionic은 지난 배포라 `archive.ubuntu.com` 미러가 자주 끊긴다. 재시도 설정 없이 이미지를
처음부터 빌드하면 300여 패킷 중 4~6개가 `Connection failed`로 떨어져 apt 레이어가 통째로 실패한다(두 번 재현).
Dockerfile 첫 레이어에 `/etc/apt/apt.conf.d/80-retries`(`Acquire::Retries "5"`, 타임아웃 60초)를 넣어 두었다.
그 뒤 전체 빌드가 한 번에 통과했다. 패키지 목록과 버전은 바뀌지 않는다.

## 지우기

```bash
rm -rf ~/opt/osqp ~/third_party/osqp
```
