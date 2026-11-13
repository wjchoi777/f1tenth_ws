# F1TENTH Confidence-Aware 속도 제어 프로젝트

## 연구 개요
- LiDAR Localization Quality를 Confidence로 바꿔 속도를 조절하는 방식(P)이, 평균 속도를 맞춘 고정 감속(B1)보다 안전성을 개선하는지 검증한다
- localization 입력 scan에만 인위적 열화(M2 masking)를 넣고, 물리 환경과 안전 지표용 scan은 그대로 둔다
- 조건: B0(표준), B1(고정 감속), P(Confidence 기반), 레벨: L0(정상), L2(강한 열화)
- Confidence는 실제 오차가 아니라 제어용 지표다. GT가 없으므로 "통제된 열화에 일관되게 반응한다"까지만 주장한다
- 실험 단위는 trial이다. 복도 코스를 편도로 한 번 통과하며 열화 구간을 한 번 지나고 정지한다. 루프와 랩은 쓰지 않는다
- 개발과 검증은 실차와 rosbag으로만 한다. 시뮬레이션(f1tenth_simulator)은 쓰지 않는다

## 실험 구조
자세한 설계와 계획서 변경 항목은 docs/experiment_design.md에 있다. 코스 기하(출발점, 구간 경계, 박스)는 config/course.yaml 한 곳에만 두고 "실측 후 확정"으로 표시한다. trial 운영 설정은 config/trial.yaml에 둔다.
- 코스: 맵 track_20261113_160423의 위쪽 가로 복도(폭 약 2.9m)를 서쪽으로 편도 주행한다
- 측정 구간에 박스 2개를 좌우로 엇갈리게 놓아 S자(시케인)를 만든다. 순수 직선은 속도에 따른 d_min 차이가 작아 P와 B1 비교가 어려울 수 있어서다. 박스는 localization 특징과 M1(구조물 변경) 보조 검증에도 쓴다. course.yaml의 boxes.count를 0으로 하면 직선, 2면 S자다
- 구간 (앞에서부터, 출발점 기준 경로 길이 s): 출발 구역 → 가속 → 진입 → 열화(S자 포함) → 회복 → 감속/정지
- trial 1회: 출발점에서 출발해 열화 구간을 한 번 통과하고 정지한다
- 수동 재배치: 복도에서 U턴할 수 없으므로(최소 회전 반경 = wheelbase / tan 0.21) 매 trial 후 사람이 차를 들어 출발점에 같은 위치, 같은 방향으로 다시 놓는다. 배치 확인 결과를 trial 기록에 남긴다
- 박스: 바닥 표시에 맞춰 놓고 고정한다. 매 trial 전에 위치를 확인하고, 충돌로 밀리면 그 trial은 실패로 기록한 뒤 표시에 다시 맞춘다(docs/experiment_design.md 5절)
- AMCL 맵에는 실제로 놓인 박스가 들어 있어야 한다. S자로 가면 박스를 놓은 상태로 맵을 다시 딴다. 맵 이미지에 박스를 그려 넣지 않는다
- 열화 구간 판정은 localization pose가 아니라 출발점 기준 주행 거리(VESC 오도메트리 누적 거리)로 한다. masking이 판정 입력을 바꾸는 순환을 피하기 위해서다. 거리는 trial 시작 때 0으로 리셋한다
- 정지는 localization에 의존하지 않는다. 주행 거리 기반 정지와 /scan_raw 전방 거리 기반 비상 정지를 쓴다
- 지표 변경: 랩타임 → 측정 구간 통과 시간, 첫 실패 랩 → trial별 실패 여부. primary 지표(열화 구간 d_min, 실패 trial은 0)는 그대로다

## 환경
- 실차: Jetson Nano, Ubuntu 18.04, ROS Melodic, ~/catkin_ws (이 저장소는 ~/conf_ws/src/conf_speed로 링크해 빌드)
- 개발: 노트북 Docker 컨테이너 f1tenth-melodic (Ubuntu 18.04, ROS Melodic, Python 2). 실차에서 받은 rosbag 재생, 분석, 코드 점검에 쓴다
- 빌드는 catkin_make만 사용 (catkin build 금지)
- 컨테이너 안에서 실행: docker exec -it -u ubuntu f1tenth-melodic bash
- 시각화: Lichtblick (localhost:8080), 브리지 foxglove_bridge (8765)

## 코드 규칙
- 코드에는 한국어 주석을 단다. 무엇을 하는지보다 왜 그렇게 하는지 위주로
- Python은 Python 2에서 동작해야 한다 (f-string 금지, print는 괄호 사용, 스크립트 첫 줄 #!/usr/bin/env python)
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
- 모터: 2000 ERPM 미만은 기동이 불안정하므로 제어 코드에서 최저 속도를 제한한다
- 속도 gain(speed_to_erpm_gain)은 아직 보정 전이다 (현재 2000)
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
