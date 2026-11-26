#!/usr/bin/env bash
# 제출용 소스코드 zip을 만든다. bag(용량)과 제출 문서(pptx/docx)는 빼고 jetson/(실차 코드·환경)은 넣는다.
#
#   bash scripts/make_submission_zip.sh [출력경로.zip] [--yes]
#
# 기본 출력: docs/final/F1x-It_소스코드.zip
# git이 추적하는 파일만 담는다(git archive). 그래서 .gitignore에 있는 bags/, build/, devel/,
# *.pyc는 자동으로 빠진다. "커밋하지 않은 변경은 들어가지 않는다"는 뜻이기도 하므로,
# 커밋되지 않은 파일이 있으면 먼저 경고한다(--yes 또는 비대화형이면 경고만 하고 계속한다).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

OUT=""
ASSUME_YES=0
for arg in "$@"; do
  case "$arg" in
    --yes|-y) ASSUME_YES=1 ;;
    *) OUT="$arg" ;;
  esac
done
OUT="${OUT:-$REPO/docs/final/F1x-It_소스코드.zip}"
PREFIX="f1tenth_ws/"

command -v git >/dev/null || { echo "git이 필요하다"; exit 1; }
command -v zip >/dev/null || { echo "zip이 필요하다 (sudo apt-get install zip)"; exit 1; }

# 1) 커밋되지 않은 변경 확인 — zip에는 커밋된 내용만 들어간다
if [ -n "$(git status --porcelain)" ]; then
  echo "경고: 커밋되지 않은 변경이 있다. 아래 파일은 zip에 들어가지 않는다."
  git status --short
  echo
  if [ "$ASSUME_YES" = "0" ] && [ -t 0 ]; then
    read -r -p "그래도 계속할까? [y/N] " answer
    case "$answer" in
      y|Y) ;;
      *) echo "중단했다. 먼저 커밋한다."; exit 1 ;;
    esac
  else
    echo "(--yes 또는 비대화형이라 계속한다)"
  fi
fi

BRANCH="$(git rev-parse --abbrev-ref HEAD)"
COMMIT="$(git rev-parse HEAD)"
echo "브랜치 $BRANCH / 커밋 ${COMMIT:0:8} 기준으로 만든다"

# 2) 제출 정보 파일을 임시로 만들어 같이 넣는다(재현에 필요한 최소 정보)
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/SUBMISSION_INFO.txt" <<INFO
F1x-It — LiDAR 기반 Localization Confidence-Aware MPC를 이용한 F1TENTH 적응형 주행제어
제출용 소스코드 묶음

만든 날짜 : $(date '+%Y-%m-%d %H:%M:%S %Z')
브랜치    : $BRANCH
커밋      : $COMMIT
동결 태그 : $(git tag -l 'phase5-criteria-v1' | head -1)

들어 있는 것
  README.md         전체 파일과 연결 구조, 빌드(3절)와 재현(5절) 방법
  src/conf_speed/   연구 코드(ROS 패키지, Python 2 노드 8개 + C++14 MPC)
  jetson/           실차 전용 코드와 환경 기록(robo 패키지, f1tenth_system 패치, 로그)
  docs/             결과 문서, 보고서·발표 원고, 그림 8종, 표 8종
  scripts/          이 스크립트

들어 있지 않은 것
  bags/             실차 rosbag과 재생 결과 (용량 때문. private Release bags-20261126)
  *.pptx, *.docx    제출 문서는 따로 낸다 (결과발표자료_F1x-It.pptx, 결과보고서_F1x-It.docx)
  build/, devel/    빌드 산출물
  사진·영상         실차 사진과 발표 영상은 제출물에 직접 넣는다

빌드와 재현은 README.md 3절과 5절을 본다.
INFO

# 3) git archive로 추적 파일만 담는다 (bags/는 gitignore라 자동 제외)
rm -f "$OUT"
mkdir -p "$(dirname "$OUT")"
git archive --format=zip --prefix="$PREFIX" -o "$OUT" HEAD

# 4) 제출 문서(용량이 큰 바이너리)는 소스 zip에서 뺀다
zip -q -d "$OUT" "${PREFIX}docs/final/*.pptx" "${PREFIX}docs/final/*.docx" \
                 "${PREFIX}docs/templates/*" >/dev/null 2>&1 || true

# 5) 제출 정보 파일 추가
( cd "$TMP" && mkdir -p "$PREFIX" && mv SUBMISSION_INFO.txt "$PREFIX" \
  && zip -q "$OUT" "${PREFIX}SUBMISSION_INFO.txt" )

# 6) 확인: bag·사진·영상·민감 정보가 섞여 들어가지 않았는지 반드시 본다
fail=0
if unzip -l "$OUT" | grep -qE '\.bag( |$)|/bags/'; then
  echo "오류: zip에 bag이 들어갔다."; unzip -l "$OUT" | grep -E '\.bag( |$)|/bags/' | head; fail=1
fi
if unzip -l "$OUT" | grep -qiE '\.(mp4|mov|avi|mkv|jpg|jpeg|heic)$'; then
  echo "오류: zip에 사진·영상이 들어갔다."; unzip -l "$OUT" | grep -iE '\.(mp4|mov|avi|mkv|jpg|jpeg|heic)$' | head; fail=1
fi
SECRET_SCAN="$(unzip -p "$OUT" 2>/dev/null | grep -aoE '(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|xox[baprs]-[A-Za-z0-9-]{10,})' | sort -u | head || true)"
if [ -n "$SECRET_SCAN" ]; then
  echo "오류: 토큰·키로 보이는 문자열이 있다."; echo "$SECRET_SCAN"; fail=1
fi
if [ "$fail" = "1" ]; then rm -f "$OUT"; exit 1; fi

COUNT="$(unzip -l "$OUT" | tail -1 | awk '{print $2}')"
SIZE="$(du -h "$OUT" | cut -f1)"
echo
echo "만들었다: $OUT"
echo "  파일 ${COUNT}개, $SIZE"
echo "  README.md 포함: $(unzip -l "$OUT" | grep -c "${PREFIX}README.md")개"
echo "  jetson/ 포함: $(unzip -l "$OUT" | grep -c "${PREFIX}jetson/")개"
echo "  docs/final/ 포함: $(unzip -l "$OUT" | grep -c "${PREFIX}docs/final/")개"
echo "  bag·사진·영상·토큰: 0개 (확인함)"
