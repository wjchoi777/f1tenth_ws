FROM ros:melodic-ros-base

ARG SIM_COMMIT=6b8adede93f00e1f56d924d998024ee5f2b51e13
ARG USER_UID=1000
ARG USER_GID=1000

SHELL ["/bin/bash", "-c"]

# apt 재시도·타임아웃을 먼저 넣는다. bionic은 지난 배포라 archive.ubuntu.com 미러가 자주 끊긴다.
# 2026-11-23: 300여 패킷 중 4~6개가 Connection failed로 떨어져 이미지 빌드가 두 번 실패했다
# (매번 다른 패킷). 기본 설정은 재시도를 하지 않아 그때마다 레이어 전체를 다시 받아야 한다.
# 패키지 목록과 버전은 바뀌지 않는다. 끊긴 요청만 다시 받는다.
RUN printf '%s\n' \
      'Acquire::Retries "5";' \
      'Acquire::http::Timeout "60";' \
      'Acquire::https::Timeout "60";' \
      > /etc/apt/apt.conf.d/80-retries

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
      -o /usr/share/keyrings/ros-archive-keyring.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://snapshots.ros.org/melodic/final/ubuntu bionic main" \
      > /etc/apt/sources.list.d/ros1-snapshots.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      build-essential \
      fonts-nanum \
      git \
      python-matplotlib \
      python-scipy \
      sudo \
      ros-melodic-ackermann-msgs \
      ros-melodic-amcl \
      ros-melodic-cv-bridge \
      ros-melodic-foxglove-bridge \
      ros-melodic-image-transport \
      ros-melodic-interactive-markers \
      ros-melodic-joy \
      ros-melodic-map-server \
      ros-melodic-robot-state-publisher \
      ros-melodic-rviz \
      ros-melodic-tf2-geometry-msgs \
      ros-melodic-topic-tools \
      ros-melodic-xacro \
 && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/sim_ws/src \
 && git clone https://github.com/f1tenth/f1tenth_simulator.git /opt/sim_ws/src/f1tenth_simulator \
 && git -C /opt/sim_ws/src/f1tenth_simulator checkout "$SIM_COMMIT" \
 && source /opt/ros/melodic/setup.bash \
 && cd /opt/sim_ws \
 && catkin_make -DCMAKE_BUILD_TYPE=Release \
 && chmod -R a+rX /opt/sim_ws

# --- MPC 시작: OSQP (docs/osqp_jetson.md와 같은 버전) ---
# Jetson(aarch64, CMake 3.10, GCC 7.5)과 같은 조건으로 고정한다. 노트북과 실차의 솔버 버전이 다르면
# 풀이 시간과 수렴이 달라져서 튜닝값을 그대로 옮길 수 없다.
# 0.6.x만 쓴다. 1.0 이후는 C API가 바뀌어 CMake 3.10 / C++14 조합에서 맞추기 어렵다.
# C++ 래퍼(osqp-eigen)는 쓰지 않고 MPC 노드가 C API를 직접 부른다(의존성 축소, docs/osqp_jetson.md).
ARG OSQP_VERSION=v0.6.3

# Eigen3(3.3.4)은 위 apt 목록의 ros-melodic-robot-state-publisher가 이미 끌어온다. Jetson과 같은 버전이라
# 따로 설치하지 않는다. 여기서 apt를 다시 쓰면 ros 스냅샷 저장소 서명 문제로 빌드가 멈춘다(2026-11-20 확인).
RUN git clone --recursive --branch "$OSQP_VERSION" --depth 1 https://github.com/osqp/osqp.git /tmp/osqp \
 && mkdir -p /tmp/osqp/build \
 && cd /tmp/osqp/build \
 && cmake -G "Unix Makefiles" \
      -DCMAKE_BUILD_TYPE=Release \
      -DCMAKE_INSTALL_PREFIX=/opt/osqp \
      -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
      -DUNITTESTS=OFF \
      .. \
 && make -j"$(nproc)" \
 && make install \
 && cd / \
 && rm -rf /tmp/osqp

# find_package(osqp)가 플래그 없이 찾도록 한다. 실차는 ~/opt/osqp라서 경로가 다르고,
# 그래서 CMakeLists.txt에는 경로를 박지 않는다(catkin_make -Dosqp_DIR=... 로 넘긴다).
ENV osqp_DIR=/opt/osqp/lib/cmake/osqp
# --- MPC 끝 ---

RUN groupadd --gid "$USER_GID" ubuntu \
 && useradd --uid "$USER_UID" --gid "$USER_GID" --create-home --shell /bin/bash ubuntu \
 && echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu \
 && chmod 0440 /etc/sudoers.d/ubuntu \
 && mkdir -p /home/ubuntu/f1tenth_ws \
 && printf '%s\n' \
      'source /opt/ros/melodic/setup.bash' \
      'source /opt/sim_ws/devel/setup.bash' \
      'if [ -f /home/ubuntu/f1tenth_ws/devel/setup.bash ]; then' \
      '  source /home/ubuntu/f1tenth_ws/devel/setup.bash' \
      'fi' \
      >> /home/ubuntu/.bashrc \
 && chown -R "$USER_UID:$USER_GID" /home/ubuntu

USER ubuntu
WORKDIR /home/ubuntu/f1tenth_ws
