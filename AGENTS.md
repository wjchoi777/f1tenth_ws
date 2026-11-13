# F1TENTH Confidence-Aware 속도 제어 프로젝트

## 연구 개요
- LiDAR Localization Quality를 Confidence로 바꿔 속도를 조절하는 방식(P)이, 평균 속도를 맞춘 고정 감속(B1)보다 안전성을 개선하는지 검증한다
- localization 입력 scan에만 인위적 열화(M2 masking)를 넣고, 물리 환경과 안전 지표용 scan은 그대로 둔다
- 조건: B0(표준), B1(고정 감속), P(Confidence 기반), 레벨: L0(정상), L2(강한 열화)
- Confidence는 실제 오차가 아니라 제어용 지표다. GT가 없으므로 "통제된 열화에 일관되게 반응한다"까지만 주장한다
- 실험 단위는 trial이다. 복도 직선 경로를 편도로 한 번 통과하며 열화 구간을 한 번 지나고 정지한다. 루프와 랩은 쓰지 않는다

## 실험 구조
자세한 설계와 계획서 변경 항목은 docs/experiment_design.md에 있다. 숫자(길이, 폭, 구간 경계)는 전부 config/trial.yaml에 두고 "측정 후 확정"으로 표시한다.
- trial 1회: 출발점에서 출발해 열화 구간을 한 번 통과하고 정지한다
- 복도 구간 (앞에서부터): 출발 구역 → 가속 구간 → 측정 구간(열화 구간 포함) → 감속/정지 구간
- 수동 재배치: 복도에서 U턴할 수 없으므로(최소 회전 반경 = wheelbase / tan 0.21) 매 trial 후 사람이 차를 들어 출발점에 같은 위치, 같은 방향으로 다시 놓는다. 배치 확인 결과를 trial 기록에 남긴다
- 열화 구간 판정은 localization pose가 아니라 출발점 기준 주행 거리(VESC 오도메트리 누적 거리)로 한다. masking이 판정 입력을 바꾸는 순환을 피하기 위해서다. 거리는 trial 시작 때 0으로 리셋한다
- 정지는 localization에 의존하지 않는다. 주행 거리 기반 정지와 /scan_raw 전방 거리 기반 비상 정지를 쓴다
- 지표 변경: 랩타임 → 측정 구간 통과 시간, 첫 실패 랩 → trial별 실패 여부. primary 지표(열화 구간 d_min, 실패 trial은 0)는 그대로다

## 환경
- 개발: 노트북 Docker 컨테이너 f1tenth-melodic (Ubuntu 18.04, ROS Melodic, Python 2)
- 실차: Jetson Nano, Ubuntu 18.04, ROS Melodic, ~/catkin_ws
- 빌드는 catkin_make만 사용 (catkin build 금지)
- 컨테이너 안에서 실행: docker exec -it -u ubuntu f1tenth-melodic bash
- 시각화: Lichtblick (localhost:8080), 브리지 foxglove_bridge (8765)

## 코드 규칙
- 코드에는 한국어 주석을 단다. 무엇을 하는지보다 왜 그렇게 하는지 위주로
- Python은 Python 2에서 동작해야 한다 (f-string 금지, print는 괄호 사용, 스크립트 첫 줄 #!/usr/bin/env python)
- 토픽 이름은 코드에 박지 말고 launch에서 remap하거나 파라미터로 받는다
- 파라미터와 숫자는 config yaml에 두고, 코드에 상수로 박지 않는다
- 시뮬 전용 토픽(/gt_pose, /sim/scan_full)은 제어 로직에 쓰지 않는다. 분석이나 검증용으로만 쓴다

## 토픽 약속
- /scan: 라이다 입력 40Hz (시뮬은 /sim/scan_full 1000Hz를 40Hz로 줄인 것)
- /scan_raw: masking 안 된 원본. 안전 지표(d_min) 계산용
- /scan_loc: masking이 적용된 scan. localization 입력용
- /ackermann_cmd: 주행 명령 (speed m/s, steering_angle rad)
- /trial/distance: 출발점 기준 주행 거리 s (m, VESC 오도메트리). /trial/reset_distance 서비스로 0으로 리셋한다
- /trial/info: trial 태그(조건, 레벨, 번호, 시각, 배터리 전압). latch되어 rosbag에 같이 기록된다

## 실차 제한값
- 조향: ±0.21 rad (서보 0.27~0.80, 중앙 0.53)
- 모터: 2000 ERPM 미만은 기동이 불안정하므로 제어 코드에서 최저 속도를 제한한다
- 속도 gain(speed_to_erpm_gain)은 아직 보정 전이다 (현재 2000)
- 최저 속도 제한, 클리핑은 우리 제어 코드에서 하고, 하위 노드(ackermann_to_vesc 등)에서 명령값을 몰래 바꾸지 않는다. 로그의 명령값과 실제 명령이 달라지면 분석이 틀어진다

## 실행 규칙
- launch를 띄우기 전에 rosnode list로 이미 떠 있는 것이 있는지 확인한다. 같은 이름 노드가 뜨면 기존 노드가 꺼진다
- sim.launch는 항상 하나만 띄운다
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
