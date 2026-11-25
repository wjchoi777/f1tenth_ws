f1tenth_system (~/catkin_ws/src/f1tenth_system) Jetson 패치 묶음 — 2026-11-24 작성

0001, 0002 *.patch
  - 우리 브랜치 inharobo-fw6 의 커밋 2개 (git format-patch melodic..inharobo-fw6)
    c3ad71e vesc_driver: COMM_GET_VALUES FW 6.x 오프셋 파싱
    0c01e43 vesc_ackermann: max_steering_angle(기본 0.21 rad) 조향 클램프
  - 기준: 로컬 melodic 브랜치 43dc275 (2022-08-09)
  - 적용: git checkout melodic && git checkout -b inharobo-fw6 && git am 000*.patch

uncommitted.diff / uncommitted_status.txt
  - git diff HEAD --binary (inharobo-fw6 @ 0c01e43 기준, 추적 파일만) 와 git status
  - 주의: 이 커밋 안 된 변경은 대부분 "이전 사용자"가 남긴 것이다.
    우리가 만든 변경이 아니며, 내용 검토/승인 없이 그대로 쓰지 말 것.
    (hokuyo_node 삭제, racecar config/launch 수정, vesc_driver_node.cpp 수정 등 29파일)
    우리 변경은 위 0001/0002 커밋에만 들어 있다.

untracked_small.tar.gz
  - 추적되지 않는 작은 파일들(역시 이전 사용자 것으로 추정): disp.py, urg_node/,
    racecar/.../closed_map.launch, basic.py, disp.py, run_in_closed_map.py
  - 제외: opencv/ (719 MB, opencv 4.4.0 소스+zip, 공개 소스라 재다운로드 가능),
          vesc/vesc_ackermann/src/.vesc_to_odom_nodelet.cpp.swp (vim 임시파일)
