# F1TENTH Confidence-Aware 속도 제어 프로젝트

## 연구 개요
- LiDAR Localization Quality를 Confidence로 바꿔 속도를 조절하는 방식(P)이, 평균 속도를 맞춘 고정 감속(B1)보다 안전성을 개선하는지 검증한다
- localization 입력 scan에만 인위적 열화(M2 masking)를 넣고, 물리 환경과 안전 지표용 scan은 그대로 둔다
- 조건: B0(표준), B1(고정 감속), P(Confidence 기반), 레벨: L0(정상), L2(강한 열화)
- Confidence는 실제 오차가 아니라 제어용 지표다. GT가 없으므로 "통제된 열화에 일관되게 반응한다"까지만 주장한다
- 실험 단위는 trial이다. 복도 코스를 편도로 한 번 통과하며 열화 구간을 한 번 지나고 정지한다. 루프와 랩은 쓰지 않는다
- 개발과 검증은 실차와 rosbag으로만 한다. 시뮬레이션(f1tenth_simulator)은 쓰지 않는다

## 현재 상태 (2026-11-22) — 다음 세션 에이전트가 먼저 읽을 것

**연구는 Phase 5 NO-GO로 종료했다.** 아래는 하지 않는다. 지시가 있어도 먼저 되묻는다.

- **Quality-v2(primary 교체), P(Confidence 기반 속도), B1(고정 감속), pilot을 시작하지 않는다.**
  근거: 반응한 성분(`sigma_cross`, `sigma_yaw`)으로 primary를 바꾸어도 ΔConfidence가 0.039 ~ 0.060으로
  동결 기준 0.1에 못 미치고, 목표 속도 차이 0.015 ~ 0.024 m/s가 P-B1 평균 속도 허용 오차
  0.033 m/s보다 작다(docs/phase5_cause_analysis.md 4절)
- **동결 파일을 수정하지 않는다**: `config/phase5_criteria.yaml`, `config/confidence.yaml`, `config/scan_mask.yaml`.
  다른 열화 조건이 필요하면 결과 폴더에 설정 사본을 만들어 `--scan-mask-config`로 넘긴다
- **Phase 5 판정(NO-GO)을 다시 계산하거나 바꾸지 않는다.** 판정 검증(계산 오류 점검)도 이미 끝났다(버그 없음)
- **서보 중립값 `steering_angle_to_servo_offset`(0.5304)과 앞바퀴 정렬을 고치지 않는다.**
  틀어져 있는 것은 알고 있고, 그 영향은 로그로 기록하고 보고서 한계에 적는다
- 속도 상한 확대, 추가 코스, 정교한 MPC 튜닝도 범위 밖이다

**남은 일은 두 가지뿐이다.**

1. MPC B0 최소 실차 검증 1회 — docs/mpc_b0_minimal_check.md. **연구 결론에 포함하지 않는다.**
   기준 미달이면 추가 튜닝 없이 원인을 로그로 기록하고 종료한다
2. 보고서와 발표 — docs/report/. 숫자는 결과 문서와 결과 폴더에서만 가져오고 없으면 TODO로 둔다

결과 문서: docs/phase5_result_20261120.md(판정, 판정 검증),
docs/phase5_cause_analysis.md(원인 분석, 실현 가능성), docs/roadmap.md "남은 일".

## 범위 (축소판, 2026-11-19)
남은 작업 순서와 예상 작업일은 docs/roadmap.md, 설계와 근거는 docs/experiment_design.md에 있다.
- 준비(안전 확인: 명령이 끊기면 1초 안에 정지, 거리 보정 1회, 기본 rosbag 6개 L0) → AMCL 확인 + Quality 추출, 기준 동결 후 bag 6개 L0/L2 재생 → Phase 5 GO/NO-GO → OSQP, 선형 MPC(C++) 튜닝과 B0 동결 → P(Confidence → MPC 목표 속도), P 평균 속도에 맞춘 B1, 자동 정지·비상 정지 확인 → 소규모 pilot(L2에서 P vs B1, 약 5블록) → 분석과 보고
- Quality 주 지표는 AMCL 공분산의 복도 방향 성분이다. particle spread는 기록만 한다
- M2 코드(replay.launch, Quality 추출, Phase 5 분석)는 다른 노트북에서 만든다. feature/corridor-design 브랜치에서는 만들지 않는다
- Phase 5가 NO-GO면 Quality 신호 분석을 결과로 보고하고 종료한다 (**2026-11-22: NO-GO 확정, 종료함. 위 "현재 상태" 참고**)
- pilot 결과는 탐색적 결과로 보고하고 검정 결과처럼 쓰지 않는다
- 제외: S자 코스(전환 기준, 박스 포함), L1, B3, M1 보조 검증, P-shuffled, 검정력 시뮬레이션과 N 결정, 본실험, L자 코너. 내용은 docs/experiment_design.md 10절 향후 과제에 있다
- 선택(일정 밖, docs/roadmap.md): 속도 gain 정밀 보정, 맵 축척 정밀 실측, bringup 별도 단계, 임시 Pure Pursuit, 좌우 위치 오차 보조 분석, 추가 Quality 후보, pilot의 B0, GitHub Issues와 Project 보드, 네트워크 경로 영구 수정
- 핵심 주장은 "Confidence가 통제된 열화에 일관되게 반응한다"까지다. /scan_raw 기반 좌우 위치 오차 보조 분석은 선택이다. 하게 되면 이 대용 GT도 같은 라이다에서 나와 완전히 독립적이지 않다는 한계를 같이 적는다

## 실험 구조
코스 기하(출발점, 구간 배치, 박스)는 config/course.yaml 한 곳에만 두고 "실측 후 확정"으로 표시한다. trial 운영 설정은 config/trial.yaml에 둔다.
- 코스: 맵 corridor_20261119_204017(2026-11-19 재매핑, 원점 = 매핑 시작 위치, +x = 서쪽, 2026-11-20부터 출발 마커는 x -1.77)의 위쪽 가로 복도(폭 약 2.9m)를 서쪽으로 편도 주행하는 **직선**이다. zones_preset straight_remapped
- 열화 구간은 특징 없는 구간(새 맵 x 5.6 ~ 12.8) 안에 양쪽 0.5 m 여유를 두고 x 6.1 ~ 12.3(주행 거리 7.87 ~ 14.07 m)에 둔다(gain 잔차·슬립·출발 배치 오차 대비)
- 직선으로 끝까지 간다. 효과가 작아도 코스를 바꾸지 않고 그대로 보고한다. 결과를 보고 코스를 바꾸면 선택 편향이 생긴다
- S자 코스는 이번 프로젝트 범위에서 제외한다(향후 과제). course.yaml의 S자 설정(boxes.count 2, chicane_remapped, chicane_path)은 지우지 않고 비활성으로 남긴다. boxes.count는 0으로 고정한다
- 구간 (앞에서부터, 출발점 기준 station): 출발 구역 → 가속 → 진입 → 열화 → 회복 → 감속/정지
- trial 1회: 출발점에서 출발해 열화 구간을 한 번 통과하고 정지한다
- 수동 재배치: 복도에서 U턴할 수 없으므로(최소 회전 반경 = wheelbase 0.33 / tan 0.21 = 1.55m) 매 trial 후 사람이 차를 들어 출발점에 같은 위치, 같은 방향으로 다시 놓는다. 배치 확인 결과를 trial 기록에 남긴다
- 복도 중앙 물체는 2026-11-19 매핑 때 없었다. 실험도 치운 상태로 한다. 문 상태는 매핑 때와 실험 때 같게 유지한다
- 열화 구간 판정은 localization pose가 아니라 출발점 기준 주행 거리(VESC 오도메트리 누적 거리)로 한다. masking이 판정 입력을 바꾸는 순환을 피하기 위해서다. 거리는 trial 시작 때 0으로 리셋한다
- 정지는 localization에 의존하지 않는다. 주행 거리 기반 정지와 /scan_raw 전방 거리 기반 비상 정지를 쓴다
- 지표: primary는 열화 구간 d_min 5퍼센타일, 실패 trial은 0. 랩타임 대신 측정 구간 통과 시간, 첫 실패 랩 대신 trial별 실패 여부
- d_min은 /scan_raw 기반, 차량 외형 반영, 충돌·미관측 처리 규칙을 pilot 전에 확정한다
- rosbag 재생으로 볼 수 있는 것은 masking, Quality, Confidence, 속도 명령(열린 루프)까지다. 궤적, d_min, 충돌은 실차로만 본다

## 제어기 (MPC)
- 선형화한 kinematic bicycle MPC + OSQP. 비선형 MPC는 쓰지 않는다. 상태 [x, y, yaw, v], 입력 [조향, 가속]
- Jetson에서 제어 주기를 맞추려고 C++ 노드로 구현한다. Melodic이라 C++14 기준
- 제약: 조향 ±0.21rad, 조향 변화율 제한, 가속 범위, 속도 0 이상
- Confidence는 MPC의 목표 속도만 조절한다. 비용함수와 제약조건은 조건(B0/B1/P)과 Confidence에 따라 바꾸지 않는다
- 임시 Pure Pursuit는 두지 않는다(선택). trial 도구 점검은 MPC 저속 주행으로 한다. 결과(B0, B1, P)는 MPC로만 낸다. B0는 MPC 튜닝 기준이고 pilot에는 넣지 않는다
- 보고서 제목과 방법은 실제로 실험한 구현에 맞춘다
- OSQP 설치: docs/osqp_jetson.md

## 환경
- 실차: Jetson Nano, Ubuntu 18.04, ROS Melodic, ~/catkin_ws (이 저장소는 ~/conf_ws/src/conf_speed로 링크해 빌드)
- 개발: 노트북 Docker 컨테이너 f1tenth-melodic (Ubuntu 18.04, ROS Melodic, Python 2). 실차에서 받은 rosbag 재생, 분석, 코드 점검에 쓴다
- 빌드는 catkin_make만 사용 (catkin build 금지)
- 컨테이너 안에서 실행: docker exec -it -u ubuntu f1tenth-melodic bash
- 시각화: Lichtblick (localhost:8080), 브리지 foxglove_bridge (8765)

## 코드 규칙
- 코드에는 한국어 주석을 단다. 무엇을 하는지보다 왜 그렇게 하는지 위주로
- Python은 Python 2에서 동작해야 한다 (f-string 금지, print는 괄호 사용, 스크립트 첫 줄 #!/usr/bin/env python)
- C++ 노드(MPC)는 C++14로 쓴다 (Melodic, GCC 7.5)
- 토픽 이름은 코드에 박지 말고 launch에서 remap하거나 파라미터로 받는다
- 파라미터와 숫자는 config yaml에 두고, 코드에 상수로 박지 않는다
- 위치 참값(GT)은 없다. /scan_raw 벽 맞춤, 바닥 눈금, 주행 거리 같은 독립 기준은 분석과 검증에만 쓰고 제어 로직에 넣지 않는다

## 토픽 약속
- /scan: Hokuyo UST-10LX 입력 약 40Hz (urg_node)
- /scan_raw: masking 안 된 원본. 안전 지표(d_min) 계산용
- /scan_loc: masking이 적용된 scan. localization 입력용
- /ackermann_cmd: 주행 명령 (speed m/s, steering_angle rad)
- /trial/distance: 출발점 기준 주행 거리 s (m, VESC 오도메트리). /trial/reset_distance 서비스로 0으로 리셋한다
- /trial/info: trial 태그(조건, 레벨, 코스 layout, 번호, 시각, 배터리 전압). latch되어 rosbag에 같이 기록된다

## 실차 제한값
- 조향: ±0.21 rad (서보 0.27~0.80, 중앙 0.53)
- 모터: 2000 ERPM 미만은 기동이 불안정하므로 제어 코드에서 최저 속도를 제한한다. 최저 속도 제한은 주행 중일 때만 적용하고, 정지·비상 정지·disabled에는 반드시 속도 0을 허용한다
- 차량 실측: wheelbase 0.33m, 차 폭 0.27m, base_link→laser x 0.24m
- 속도 gain(speed_to_erpm_gain)은 아직 보정 전이다 (현재 2000). 거리 보정 1회(약 10 m, VESC 주행 거리 vs 줄자 3회)의 비율로 고친다. 정밀 보정은 선택
- 최저 속도 제한, 클리핑은 우리 제어 코드에서 하고, 하위 노드(ackermann_to_vesc 등)에서 명령값을 몰래 바꾸지 않는다. 로그의 명령값과 실제 명령이 달라지면 분석이 틀어진다

## 실행 규칙
- launch를 띄우기 전에 rosnode list로 이미 떠 있는 것이 있는지 확인한다. 같은 이름 노드가 뜨면 기존 노드가 꺼진다
- 실차 bringup(car.launch, robo/inha.launch, k3 등)은 하나만 띄운다. VESC 드라이버와 urg_node가 중복되면 안 된다
- rosbag 재생 검증은 실차 roscore와 다른 master 포트에서 하고, use_sim_time을 켠다
- 검증용으로 띄운 launch, 노드, 백그라운드 프로세스는 작업이 끝나면 전부 끈다
- ros1-noetic 컨테이너는 건드리지 않는다
- 실차에서 모터나 서보를 움직이는 명령은 직접 실행하지 말고 절차로만 제시한다

## Git 규칙
- main에 직접 커밋하지 않는다. 기능별 브랜치에서 작업한다
- push 전에는 반드시 물어본다
- rosbag, 대용량 파일은 커밋하지 않는다
- 연구 코드는 Docker 이미지에 넣지 않는다 (이미지는 환경만, 코드는 마운트)

## 실험 원칙
- 실험 숫자(열화 강도, 임계값, 매핑 파라미터 등)는 해당 단계 전에 정하고 동결한다
- 원하는 결과가 나올 때까지 조건을 조정하지 않는다
- 결과가 나빠도 그대로 기록한다
