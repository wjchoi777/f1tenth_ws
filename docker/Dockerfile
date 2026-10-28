FROM tiryoh/ros-desktop-vnc:melodic

ARG SIM_COMMIT=6b8adede93f00e1f56d924d998024ee5f2b51e13

USER root

RUN curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
      -o /usr/share/keyrings/ros-archive-keyring.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros/ubuntu bionic main" \
      > /etc/apt/sources.list.d/ros-latest.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
      git \
      ros-melodic-ackermann-msgs \
      ros-melodic-amcl \
      ros-melodic-joy \
      ros-melodic-map-server \
      ros-melodic-rviz \
      ros-melodic-tf2-geometry-msgs \
 && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/sim_ws/src \
 && git clone https://github.com/f1tenth/f1tenth_simulator.git /opt/sim_ws/src/f1tenth_simulator \
 && git -C /opt/sim_ws/src/f1tenth_simulator checkout "$SIM_COMMIT" \
 && source /opt/ros/melodic/setup.bash \
 && cd /opt/sim_ws \
 && catkin_make -DCMAKE_BUILD_TYPE=Release \
 && chmod -R a+rX /opt/sim_ws

RUN mkdir -p /home/ubuntu \
 && cp -rT /etc/skel /home/ubuntu \
 && printf '%s\n' \
      'source /opt/ros/melodic/setup.bash' \
      'source /opt/sim_ws/devel/setup.bash' \
      'if [ -f /home/ubuntu/f1tenth_ws/devel/setup.bash ]; then' \
      '  source /home/ubuntu/f1tenth_ws/devel/setup.bash' \
      'fi' \
      >> /home/ubuntu/.bashrc
