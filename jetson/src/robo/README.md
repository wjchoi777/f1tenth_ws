# robo

F1TENTH 실차(Jetson Nano, ROS Melodic, VESC FW 6.2) 기본 구동 패키지.

## 실행

```
roslaunch robo inha.launch
```

- `config/vesc.yaml`을 루트 네임스페이스에 로드 (`ackermann_to_vesc`는 public 네임스페이스에서 파라미터를 읽음)
- `vesc_driver_node`: `/dev/ttyACM0`, speed ±5000 ERPM, servo 0.27~0.80
- `ackermann_to_vesc_node`: `/ackermann_cmd` → `/commands/motor/speed`, `/commands/servo/position`, 조향각 ±`max_steering_angle`(0.21 rad)로 제한

## 실측값 (2026-11-06)

| 항목 | 값 |
|---|---|
| 배터리 | 11.4 V (3S) |
| 서보 중앙 | 0.53 |
| 서보 좌 한계 / 우 한계 | 0.27 / 0.80 (0.82부터 서보 소리) |
| 최대 조향각 | ±0.21 rad (`servo = -1.2135 * angle + 0.5304`) |
| 모터 저속 | 1000 ERPM 멈칫거림, 2000 ERPM부터 부드러움 (센서리스) |
| 최소 명령 속도 | gain 2000 기준 1.0 m/s(명령값). 실제 m/s는 gain 보정 필요 |

## 경고: KORA_K3 drive_main.py 서보 범위

`~/KORA_K3/src/kora_k3/src/path_tracking/drive_main.py`는 이 패키지의 제한을 거치지 않고
`/commands/servo/position`에 직접 발행한다.

- 128행: 조향 명령을 `clip(-0.5, 0.5)`
- 95행: `servo = -(steer - 0.5)` → 서보 0.0 ~ 1.0, 중앙 0.5
- 실측 허용 범위 0.27 ~ 0.80, 실측 중앙 0.53과 맞지 않음
  - 0.27 미만, 0.80 초과 명령은 서보 기계 한계를 넘음 (`inha.launch`의 vesc_driver가 잘라주지만,
    KORA 쪽 `vesc_driver_node.launch`로 띄우면 제한 없음)
  - 중앙 0.5는 실측 0.53과 0.03 차이 → 직진 시 한쪽으로 쏠림
- 속도: 45행 `speed_cmd_limits`가 약 7692 ~ 23077 ERPM(1000 ERPM = 0.13 m/s 가정)이라
  `inha.launch`의 ±5000 제한에 걸림
- `speed_to_erpm_gain`이 코드마다 다름: robo 2000, upstream 4614, KORA 약 7692

KORA 코드를 실차에서 돌리기 전에 서보 변환을 `-1.2135 * angle + 0.5304`, 조향 제한 ±0.21 rad로
맞추고 PID를 다시 튜닝할 것.

## 도구

- `python tools/vesc_raw.py /dev/ttyACM0` : 드라이버를 끈 상태에서 COMM_GET_VALUES만 요청해 입력 전압, fault 등 원시값 출력 (python2, 명령 전송 없음)

## 관련 변경

- `~/catkin_ws/src/f1tenth_system` 브랜치 `inharobo-fw6`
  - `vesc_driver`: COMM_GET_VALUES를 FW 6.x 위치로 파싱 (v_in, fault_code, tachometer 등)
  - `vesc_ackermann`: `max_steering_angle` 조향 제한
- 전체 백업: `~/backup_ws_20261106.tar.gz`
