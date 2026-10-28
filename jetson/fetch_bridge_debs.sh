#!/usr/bin/env bash
set -euo pipefail

ARCH="${ARCH:-arm64}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/debs/$ARCH"
ROS_BASE="http://snapshots.ros.org/melodic/final/ubuntu"
PORTS_BASE="http://ports.ubuntu.com/ubuntu-ports"
ARCHIVE_BASE="http://archive.ubuntu.com/ubuntu"

ROS_PKGS="ros-melodic-ros-babel-fish ros-melodic-foxglove-bridge"
SYS_PKGS="zlib1g-dev"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

if [ "$ARCH" = "amd64" ] || [ "$ARCH" = "i386" ]; then
  SYS_BASE="$ARCHIVE_BASE"
else
  SYS_BASE="$PORTS_BASE"
fi

echo "architecture: $ARCH"
echo "fetching package indexes"
curl -fsSL "$ROS_BASE/dists/bionic/main/binary-$ARCH/Packages.gz" | gunzip > "$work/ros.pkgs"
: > "$work/sys.pkgs"
for comp in main universe; do
  curl -fsSL "$SYS_BASE/dists/bionic/$comp/binary-$ARCH/Packages.gz" | gunzip >> "$work/sys.pkgs"
done

mkdir -p "$OUT"

fetch_one() {
  index="$1"
  base="$2"
  pkg="$3"
  fn="$(awk -v p="Package: $pkg" '$0==p{found=1} found && /^Filename: /{print $2; exit}' "$index")"
  if [ -z "$fn" ]; then
    echo "ERROR: $pkg not found in index for $ARCH" >&2
    return 1
  fi
  echo "  $pkg"
  curl -fsSL -o "$OUT/$(basename "$fn")" "$base/$fn"
}

echo "downloading ROS packages"
for p in $ROS_PKGS; do fetch_one "$work/ros.pkgs" "$ROS_BASE" "$p"; done

echo "downloading system packages"
for p in $SYS_PKGS; do fetch_one "$work/sys.pkgs" "$SYS_BASE" "$p"; done

echo
echo "saved to $OUT"
ls -la "$OUT"
