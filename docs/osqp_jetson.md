# OSQP 설치: Jetson Nano (aarch64, Ubuntu 18.04, ROS Melodic)

> 상태: 절차 정리만 했다. 아직 Jetson에 설치하지 않았다.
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

```cmake
cmake_minimum_required(VERSION 3.0.2)
project(conf_speed_mpc)
add_compile_options(-std=c++14 -O2)
find_package(catkin REQUIRED COMPONENTS roscpp std_msgs nav_msgs ackermann_msgs geometry_msgs tf2_ros)
find_package(Eigen3 REQUIRED)
find_package(osqp REQUIRED)
catkin_package()
include_directories(${catkin_INCLUDE_DIRS} ${EIGEN3_INCLUDE_DIR})
add_executable(mpc_node src/mpc_node.cpp)
target_link_libraries(mpc_node ${catkin_LIBRARIES} osqp::osqpstatic)
```

빌드할 때 설치 위치를 알려 준다(워크스페이스마다 한 번):

```bash
cd ~/conf_ws
catkin_make -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
```

- `find_package(osqp)`가 실패하면 `-Dosqp_DIR` 경로에 `osqp-config.cmake`나 `osqpConfig.cmake`가 있는지 본다.
- 정적 링크라 실행할 때 추가 환경 변수가 필요 없다. 공유 라이브러리로 링크하면 `LD_LIBRARY_PATH`에 `~/opt/osqp/lib`를 넣어야 한다.
- AGENTS.md 규칙대로 catkin_make만 쓴다.

## 개발 컨테이너

노트북 컨테이너(f1tenth-melodic)에서 MPC 노드를 빌드·점검하려면 같은 OSQP가 필요하다.
Dockerfile에 OSQP 빌드를 넣는 것은 이미지 환경 변경이므로 따로 PR로 올리고 팀 확인을 받는다.
그 전에는 컨테이너 안에서 위 A 절차로 `~/opt/osqp`에 설치해 쓴다.

## 지우기

```bash
rm -rf ~/opt/osqp ~/third_party/osqp
```
