#!/usr/bin/env bash
# bag 재생 화면을 20초 이내 클립으로 녹화한다 (발표 6번 장, 16번 장용).
#
#   bash tools/record_bag_clip.sh mask        # L0 vs L2 재생 비교 (6번 장)
#   bash tools/record_bag_clip.sh plan        # MPC 계획/주행 재생 (16번 장)
#   bash tools/record_bag_clip.sh drive       # MPC B0 주행 (17번 장)
#   bash tools/record_bag_clip.sh estop       # 전방 비상 정지 204 (18번 장)
#
# 녹화 없이 애니메이션으로 대신하려면 tools/make_clips.py를 쓴다. 이 스크립트는
# 실제 Lichtblick 화면을 그대로 보여 주고 싶을 때만 쓴다.
#
# 전제
#  - 실차 roscore와 다른 master 포트에서 재생한다 (CLAUDE.md 실행 규칙)
#  - 재생은 use_sim_time을 켜고 한다
#  - 화면 녹화는 ffmpeg(x11grab)로 한다. 없으면: sudo apt-get install -y ffmpeg
#  - 작업이 끝나면 띄운 노드와 백그라운드 프로세스를 전부 끈다 (아래 cleanup)
set -euo pipefail

SCENE="${1:-}"
OUT_DIR="$(cd "$(dirname "$0")/.." && pwd)/docs/final/clips"
PORT=11411
DURATION=19                      # 20초 제한 안쪽
GEOMETRY="1280x720+0+0"          # 녹화할 화면 영역. Lichtblick 창을 여기에 맞춘다

case "$SCENE" in
  mask)  BAG="bags/corrected_replay/trial_002_B0_L0_corrected"; NAME="rec_lidar_mask" ;;
  plan)  BAG="bags/20261123/trial_202_B0_L0_215431";            NAME="rec_mpc_plan" ;;
  drive) BAG="bags/20261123/trial_202_B0_L0_215431";            NAME="rec_b0_drive" ;;
  estop) BAG="bags/20261123/trial_204_B0_L0_220050";            NAME="rec_estop" ;;
  *) echo "사용법: bash tools/record_bag_clip.sh {mask|plan|drive|estop}"; exit 2 ;;
esac

command -v ffmpeg >/dev/null || {
  echo "ffmpeg이 없다. 설치: sudo apt-get install -y ffmpeg"
  echo "설치가 어려우면 python3 tools/make_clips.py 로 애니메이션을 대신 쓴다."
  exit 1
}

mkdir -p "$OUT_DIR"
PIDS=()
cleanup() {
  for pid in "${PIDS[@]:-}"; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup EXIT

echo "1) roscore (포트 $PORT)"
ROS_MASTER_URI="http://127.0.0.1:$PORT" roscore -p "$PORT" >/dev/null 2>&1 &
PIDS+=($!)
until ROS_MASTER_URI="http://127.0.0.1:$PORT" rostopic list >/dev/null 2>&1; do sleep 0.5; done

export ROS_MASTER_URI="http://127.0.0.1:$PORT"
rosparam set /use_sim_time true

echo "2) foxglove_bridge -> Lichtblick(localhost:8080)에서 ws://localhost:8765 로 접속하고"
echo "   화면을 $GEOMETRY 에 맞춘 뒤 Enter를 누른다."
roslaunch foxglove_bridge foxglove_bridge.launch >/dev/null 2>&1 &
PIDS+=($!)
read -r _

echo "3) ${DURATION}초 녹화 + bag 재생"
ffmpeg -y -loglevel error -f x11grab -framerate 25 -video_size "${GEOMETRY%%+*}" \
       -i "${DISPLAY}+${GEOMETRY#*+}" -t "$DURATION" \
       -pix_fmt yuv420p "$OUT_DIR/$NAME.mp4" &
PIDS+=($!)
rosbag play --clock -d 1 "$BAG" >/dev/null 2>&1 || true
wait "${PIDS[-1]}" 2>/dev/null || true

echo "완료: docs/final/clips/$NAME.mp4 (${DURATION}s)"
echo "자막에 반드시 적을 것: 실차 bag 재생 화면이며 그 자리에서 촬영한 영상이 아니다."
echo "L0/L2 비교 클립은 같은 주행 데이터에 열화만 다르게 넣은 것이다(두 번 달린 것이 아니다)."
