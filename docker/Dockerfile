FROM ros:melodic-ros-base

ARG SIM_COMMIT=6b8adede93f00e1f56d924d998024ee5f2b51e13
ARG USER_UID=1000
ARG USER_GID=1000

SHELL ["/bin/bash", "-c"]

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
