#!/usr/bin/env bash
set -euo pipefail

ARCH="${ARCH:-$(dpkg --print-architecture)}"
HERE="$(cd "$(dirname "$0")" && pwd)"
DIR="$HERE/debs/$ARCH"

if ! ls "$DIR"/*.deb >/dev/null 2>&1; then
  echo "ERROR: no .deb files in $DIR" >&2
  echo "run fetch_bridge_debs.sh on an internet-connected machine first" >&2
  exit 1
fi

echo "installing from $DIR"
sudo dpkg -i "$DIR"/ros-melodic-ros-babel-fish_*.deb "$DIR"/ros-melodic-foxglove-bridge_*.deb || {
  echo >&2
  echo "dpkg reported unmet dependencies. install the extra packages in $DIR and retry:" >&2
  echo "  sudo dpkg -i $DIR/*.deb" >&2
  exit 1
}

source /opt/ros/melodic/setup.bash
echo
echo "installed at: $(rospack find foxglove_bridge)"
echo "start it with: roslaunch foxglove_bridge foxglove_bridge.launch port:=8765"
