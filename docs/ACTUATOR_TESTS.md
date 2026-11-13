# 실차 조향·스로틀 테스트 명령 모음

Jetson Nano / Ubuntu 18.04 / ROS Melodic / `~/catkin_ws` 기준이다.
이 문서는 사람이 실행하는 점검 절차다. 작성 과정에서 실차 구동 명령을 실행하지 않았다.
시뮬레이션은 쓰지 않는다(2026-11-13). trial 운영은 [experiment_design.md](experiment_design.md)를 본다.

## 1. 과거 점검 상태와 실행 전 조건

이전 `F1TENTH pub 주행확인`, `F1TENTH pub 주행확인 (1)`,
`F1TENTH pub 주행확인 (2)` 대화에서 `/commands/motor/speed`, `/sensors/core`를 사용했다.
당시 전압 0, 변동하는 fault_code, 모터 무반응을 보고한 기록이 있다.
**해결됐다는 확인은 찾지 못했다.** 현재도 같은 상태라면 구동 테스트를 진행하지 말고
전원·펌웨어와 드라이버의 데이터 해석부터 확인한다. USB 연결 성공만으로 구동부 정상을 판정하지 않는다.

차량을 지지대에 고정하고 구동 바퀴를 띄운다. 조향 링크와 바퀴에서 손을 떼고
물리 전원 차단 수단을 준비한다. 다른 주행 명령 발행자와 VESC Tool은 종료한다.
명령 발행을 끝내는 것과 모터 정지는 다르므로 정지 명령도 별도로 준비한다.

## 2. 환경과 드라이버 확인 — 읽기 명령

Jetson의 각 터미널에서:

```bash
source /opt/ros/melodic/setup.bash
source ~/catkin_ws/devel/setup.bash
rosnode list
rostopic list
```

기존 드라이버가 떠 있으면 중복 launch를 띄우지 않는다.
실차 드라이버의 launch 파일은 이 저장소에 없으므로 이름을 임의로 정하지 않는다.
없다면 Jetson의 기존 차량 bringup 절차를 사용한다. 패키지 위치 확인:

```bash
rospack find vesc_driver
rospack find vesc_ackermann
```

아래 이름은 기존 대화와 일반적인 ROS1 VESC 구성 기준이다.
실차가 `/vesc/...` 같은 namespace를 사용하면 모든 명령의 토픽을 실제 이름으로 바꾼다.

```bash
rostopic info /commands/motor/speed
rostopic type /commands/motor/speed
rostopic info /commands/servo/position
rostopic type /commands/servo/position
rostopic type /sensors/core
rostopic echo -n 1 /sensors/core
rosparam list
```

- motor/speed와 servo/position의 예상 타입: `std_msgs/Float64`
- sensors/core의 예상 타입: `vesc_msgs/VescStateStamped`
- 명령 토픽의 Subscribers에 실제 VESC 드라이버가 있어야 한다.
- 직접 VESC 토픽을 시험할 때 ackermann 변환기, joystick 등 다른 Publishers가
  동시에 덮어쓰지 않도록 해당 발행자를 먼저 종료한다.
- 상태의 전압·회전수·fault 정보가 타당한지 확인한다. 비정상 값이면 테스트를 멈춘다.

## 3. 정지 명령 — 별도 터미널에 준비

아래 명령은 실제 모터 명령이다. 실행자가 위 조건을 확인한 뒤 사용한다.

```bash
rostopic pub -1 /commands/motor/speed std_msgs/Float64 'data: 0.0'
```

0 ERPM 명령은 능동 제동이나 즉시 정지를 보장하지 않는다.
`Ctrl+C`만으로 정지를 기대하지 않는다. 응답하지 않으면 준비한 물리 차단 수단을 사용한다.

## 4. 조향 서보 단독 점검

모터 명령을 0으로 유지하고 조향만 확인한다.
프로젝트 기록상 서보 중앙은 0.53, 허용 범위는 0.27~0.80이다.
아래는 중앙 부근의 작은 변화 예시이며 기계적 좌/우 방향은 현장에서 확인한다.
한 줄씩 실행하고 다음 명령 전에 움직임과 간섭을 확인한다.

중앙:

```bash
rostopic pub -1 /commands/servo/position std_msgs/Float64 'data: 0.53'
```

중앙에서 한쪽으로 조금:

```bash
rostopic pub -1 /commands/servo/position std_msgs/Float64 'data: 0.50'
```

반대쪽으로 조금:

```bash
rostopic pub -1 /commands/servo/position std_msgs/Float64 'data: 0.56'
```

중앙 복귀:

```bash
rostopic pub -1 /commands/servo/position std_msgs/Float64 'data: 0.53'
```

이 값은 rad가 아니라 드라이버의 서보 정규화 명령값이다.
0.27/0.80 끝값을 즉시 시험하지 않는다. 우리 제어기의 조향 제한은 ±0.21rad이다.
서보 gain/offset이 확인되기 전에는 rad와 서보 값을 임의로 대응시키지 않는다.

## 5. 스로틀 — ERPM 단독 점검

`/commands/motor/speed`는 m/s나 스로틀 비율이 아니라 **전기적 RPM(ERPM)** 명령이다.
과거 대화의 `data: 1` 또는 `1000`은 정상 기동 기준으로 사용하지 않는다.
프로젝트 기록상 2000 ERPM 미만은 기동이 불안정하다. 이는 무조건 2000을 보내도
된다는 뜻이 아니며 전원/텔레메트리와 드라이버 제한을 먼저 확인해야 한다.

상태와 명령을 별도 터미널에서 관찰:

```bash
rostopic echo /sensors/core
```

```bash
rostopic echo /commands/motor/speed
```

실행자가 조건을 확인한 경우에만 다음을 실행한다. 1초 동안 발행 후 0 명령을 보낸다.

```bash
timeout --signal=INT 1s rostopic pub -r 10 /commands/motor/speed std_msgs/Float64 'data: 2000.0'
rostopic pub -1 /commands/motor/speed std_msgs/Float64 'data: 0.0'
```

`timeout`은 발행 프로세스만 끝내므로 두 번째 줄의 정지 명령이 필요하다.
연결 지연으로 명령이 전달되지 않을 수도 있고, 프로세스 종료가 하드웨어 watchdog을
대체하지도 않는다. 무반응이면 값을 올리지 말고 Subscribers, 전원, 상태를 확인한다.
이 테스트로 실제 m/s나 speed_to_erpm_gain을 보정했다고 간주하지 않는다.

## 6. Ackermann 경로 확인

단독 점검 후에는 직접 VESC 발행을 중단하고 기존 변환기를 사용한다.

```bash
rostopic info /ackermann_cmd
rostopic type /ackermann_cmd
rostopic echo /commands/motor/speed
```

별도 터미널에서:

```bash
rostopic echo /commands/servo/position
```

예상 입력 타입은 `ackermann_msgs/AckermannDriveStamped`이다.
드라이버/변환기 실제 파라미터 경로를 `rosparam list`로 찾고 다음 값을 읽는다.

- speed_to_erpm_gain, speed_to_erpm_offset
- steering_angle_to_servo_gain, steering_angle_to_servo_offset
- VESC driver의 speed/servo 최소·최대 설정

일반적인 변환은 `ERPM = gain × speed[m/s] + offset`,
`servo = gain × steering_angle[rad] + offset`이다.
현재 프로젝트의 speed gain 2000은 보정 전이며 offset도 실제 설정을 확인해야 한다.
이 문서에서는 보정 전 m/s 구동값을 임의로 제시하지 않는다.
최저 속도 제한과 조향 클리핑은 우리 제어 코드에서 적용하고,
하위 노드의 추가 클리핑 여부도 확인하여 기록 명령과 실제 명령을 일치시킨다.

소스 확인 근거 (Jetson에 설치된 버전과 다를 수 있으므로 로컬 구성 우선):
[F1TENTH Ackermann 변환기](https://github.com/f1tenth/vesc/blob/master/vesc_ackermann/src/ackermann_to_vesc.cpp),
[VESC 드라이버](https://github.com/f1tenth/vesc/blob/master/vesc_driver/src/vesc_driver.cpp).

## 7. 종료와 기록

모터 0 명령과 서보 중앙 복귀 후 실제 정지를 확인한다.
이번 점검에서 띄운 노드·launch·echo 프로세스만 종료한다.
실행 날짜, 커밋, 실제 토픽/타입, 드라이버 버전, 설정, 발행값, 관측값,
정지 확인과 이상 여부를 기록한다. 테스트 성공 여부는 현장 확인 전까지 미검증이다.
