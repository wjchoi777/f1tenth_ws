#!/usr/bin/env bash
# 제출용 zip을 만든다. bag(용량)은 빼고 jetson/(실차 코드·환경)은 넣는다.
#
#   bash scripts/make_submission_zip.sh [출력경로.zip]
#
# git이 추적하는 파일만 담는다(git archive). 그래서 .gitignore에 있는 bags/, build/, devel/,
# *.pyc는 자동으로 빠진다. "커밋하지 않은 변경은 들어가지 않는다"는 뜻이기도 하므로,
# 커밋되지 않은 파일이 있으면 먼저 경고하고 계속할지 묻는다.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

STAMP="$(date +%Y%m%d_%H%M%S)"
OUT="${1:-$HOME/f1tenth_submission_${STAMP}.zip}"
PREFIX="f1tenth_ws/"

command -v git >/dev/null || { echo "git이 필요하다"; exit 1; }
command -v zip >/dev/null || { echo "zip이 필요하다 (sudo apt-get install zip)"; exit 1; }

# 1) 커밋되지 않은 변경 확인 — zip에는 커밋된 내용만 들어간다
if [ -n "$(git status --porcelain)" ]; then
  echo "경고: 커밋되지 않은 변경이 있다. 아래 파일은 zip에 들어가지 않는다."
  git status --short
  echo
  read -r -p "그래도 계속할까? [y/N] " answer
  case "$answer" in
    y|Y) ;;
    *) echo "중단했다. 먼저 커밋한다."; exit 1 ;;
  esac
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
COMMIT="$(git rev-parse HEAD)"
echo "브랜치 $BRANCH / 커밋 ${COMMIT:0:8} 기준으로 만든다"

# 2) 제출 정보 파일을 임시로 만들어 같이 넣는다(재현에 필요한 최소 정보)
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/SUBMISSION_INFO.txt" <<EOF
F1TENTH Confidence-Aware 속도 제어 — 제출 묶음
만든 날짜 : $(date '+%Y-%m-%d %H:%M:%S %Z')
브랜치    : $BRANCH
커밋      : $COMMIT
동결 태그 : $(git tag -l 'phase5-criteria-v1' | head -1)

들어 있는 것
  src/conf_speed/   연구 코드(ROS 패키지, Python 2 노드 + C++14 MPC)
  jetson/           실차 전용 코드와 환경 기록(robo 패키지, f1tenth_system 패치, 로그)
  docs/             결과 문서, 보고서·발표 초안, 그림 8종, 표 8종
  scripts/          이 스크립트

들어 있지 않은 것
  bags/             실차 rosbag과 재생 결과 (용량 때문. 별도 전달 또는 GitHub Release)
  build/, devel/    빌드 산출물

재현 방법은 README.md 5절을 본다.
EOF

# 3) git archive로 추적 파일만 담는다 (bags/는 gitignore라 자동 제외)
git archive --format=zip --prefix="$PREFIX" -o "$OUT" HEAD

# 4) 제출 정보 파일 추가
( cd "$TMP" && mkdir -p "$PREFIX" && mv SUBMISSION_INFO.txt "$PREFIX" \
  && zip -q "$OUT" "${PREFIX}SUBMISSION_INFO.txt" )

# 5) 확인: bag이 섞여 들어가지 않았는지 반드시 본다
if unzip -l "$OUT" | grep -qE '\.bag( |$)|/bags/'; then
  echo "오류: zip에 bag이 들어갔다. 중단한다."
  unzip -l "$OUT" | grep -E '\.bag( |$)|/bags/' | head
  rm -f "$OUT"
  exit 1
fi

COUNT="$(unzip -l "$OUT" | tail -1 | awk '{print $2}')"
SIZE="$(du -h "$OUT" | cut -f1)"
echo
echo "만들었다: $OUT"
echo "  파일 $COUNT개, $SIZE"
echo "  jetson/ 포함: $(unzip -l "$OUT" | grep -c "${PREFIX}jetson/")개"
echo "  docs/final/ 포함: $(unzip -l "$OUT" | grep -c "${PREFIX}docs/final/")개"
echo "  bag 포함: 0개 (확인함)"
