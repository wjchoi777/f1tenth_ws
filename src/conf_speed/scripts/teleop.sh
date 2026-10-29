#!/usr/bin/env bash
set -euo pipefail

if ! rostopic list >/dev/null 2>&1; then
  echo "ERROR: cannot reach the ROS master." >&2
  echo "start the simulator first: roslaunch conf_speed sim.launch" >&2
  exit 1
fi

if [ ! -t 0 ]; then
  echo "ERROR: stdin is not a terminal, keys cannot be read." >&2
  echo "run this from an interactive shell: docker exec -it -u ubuntu f1tenth-melodic bash" >&2
  exit 1
fi

(
  sleep 1
  cat <<'KEYS'
---------------------------------------------
 f1tenth keyboard teleop
---------------------------------------------
  k        keyboard control ON (press first)
  w / s    forward / reverse
  a / d    steer left / right
  space    stop
  r        random walk mode
  b        emergency brake
  n        nav mode
---------------------------------------------
 one press keeps going, space to stop
 collided? press space, then reset the pose
 from the 3D panel publish tool in Lichtblick
 Ctrl-C to quit
---------------------------------------------
KEYS
) &

exec rosrun f1tenth_simulator keyboard _keyboard_topic:=/key
