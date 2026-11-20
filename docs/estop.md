# 전방 비상 정지 (roadmap 3.3)

> 상태: 코드와 단위 테스트는 끝났다. **실차에서는 아직 확인하지 않았다**(2026-11-20).
> 숫자는 `src/conf_speed/config/estop.yaml`에만 둔다. 이 문서에 다시 적지 않는다.
> 규칙은 [AGENTS.md](../AGENTS.md), 설계 근거는 [experiment_design.md 6.1](experiment_design.md#61-구간-판정과-정지).

## 1. 왜 d_min을 쓸 수 없는가

기존 `d_min_node.py`는 270도 전체의 최소 거리(`/safety/d_min`)를 낸다. 복도 반폭이 약 1.44 m라
**측면 벽이 항상 가까워서 그 값을 비상 정지 기준으로 쓰면 계속 걸린다.**

`d_min`은 안전 지표(분석용, experiment_design 6.3)로 그대로 둔다. 비상 정지는 전방 직사각형
구역만 보는 `estop_node.py`가 따로 한다. **`d_min_node.py`는 고치지 않았다.**

## 2. 구역

laser frame 기준 직사각형이다. `x`가 전방, `y`가 왼쪽이다.

| 항목 | 값 |
|---|---|
| `x` 시작 | `zone.front_offset` (라이다 원점 → 차체 앞끝) |
| `x` 끝 | `front_offset + 반응거리 + 제동거리 + 고정여유` |
| 반폭 | `course.yaml`의 `vehicle.width / 2` + `zone.lateral_margin` |

- **길이가 속도에 비례한다.** 2.0 m/s에서 `x` 0.21 ~ 1.76 m, 정지 상태에서 0.21 ~ 0.46 m다.
  고정 여유가 0이 아니라서 정지 상태에서도 구역이 0이 되지 않는다. 코 앞에 물체가 있는데
  속도가 0이라서 해제되는 일을 막는다.
- **조향을 따라 휘게 하지 않는다.** 조향 명령이 틀렸을 때 구역도 같이 틀려서 안전망이 같이
  무너지면 안 된다.
- 입력은 **반드시 `/scan_raw`**(masking 안 된 원본)다. `/scan_loc`을 쓰면 열화로 지워진 빔 때문에
  장애물이 안 보여서 열화 조건에서만 안전망이 약해진다. 비상 정지는 실험 조건과 무관해야 한다.
- 무반사(`inf`/`nan`)와 센서 범위 밖 값은 장애물로 보지 않는다. 무반사는 "멀다"는 뜻이다.

복도 기하로 확인한 여유(단위 테스트 `test_estop.py`):

| 상황 | 측면 거리 | 구역 반폭 0.235 m 대비 |
|---|---|---|
| 중심선 주행, 복도 벽 | 1.44 m | 안 걸림 |
| 중심선에서 0.5 m 벗어남 | 0.94 m | 안 걸림 |
| 벽에서 0.4 m 돌출한 기둥 | 1.04 m | 안 걸림 |

## 3. 래치

- **걸리는 조건**(하나라도): 구역 안 유효 빔이 `latch.min_beams`개 이상, scan이 `scan_timeout`보다
  오래 안 옴. 라이다를 한 번도 못 받은 상태(`startup`)에서도 걸린 채로 시작한다.
  센서를 모르는 채로 달리지 않는다.
- **해제 조건**(전부 맞아야): `hold_s`가 지났고, 장애물이 없고, scan이 살아 있고,
  속도가 `release_speed` 아래다.
- **속도 조건을 두는 이유**: 달리는 중에 장애물이 시야에서 사라졌다고 바로 풀면(빔이 잠깐 튀었을 때)
  그대로 다시 가속한다. 사람이 상황을 확인할 수 있도록 **멈춘 뒤에만** 푼다.
- 원인이 계속 있는 동안은 유지 시간을 다시 센다. 사라진 뒤 `hold_s`를 또 기다린다.
- 빔 한두 개는 무시한다(`min_beams`). 노이즈로 멈추면 trial을 못 돈다.

## 4. MPC와의 연결

```
estop_node.py --/safety/estop (Bool, latch)--> mpc_node
```

- `mpc_node`는 이 토픽이 true면 **다른 어떤 계산보다 먼저** 속도 0, 조향 0을 낸다.
- **래치와 해제는 이 노드만 한다.** `mpc_node`는 받은 값을 그대로 쓴다. 해제 조건이 한 곳에만
  있어야 두 노드가 서로 다른 판단을 하지 않는다.
- `latch=true` 발행이라 늦게 뜬 제어기도 현재 상태를 바로 받는다.
- **이 노드가 죽으면** `mpc_node`가 `failsafe.estop_timeout`(1.0 s) 뒤에 `estop_lost` 모드로 정지한다.
  마지막 `false`가 남아 보호가 조용히 사라지는 것을 막는다. 한 번도 받지 않았으면 검사하지 않으므로
  `mpc.launch`만 띄우는 점검에는 영향이 없다.

## 5. 기록

`/safety/estop_state`(`conf_speed/EstopState`)에 걸린 이유(`''`/`startup`/`obstacle`/`scan_lost`),
구역 안 최소 거리와 빔 수, 그때 쓴 구역(`zone_x_min`, `zone_x_max`, `zone_half_width`), 속도,
scan 나이를 남긴다. 구역이 속도에 비례하므로 속도와 구역을 같이 봐야 판정을 재현할 수 있다.

`trial.yaml`의 `record_topics`에 `/safety/estop`과 `/safety/estop_state`가 들어 있다.

## 6. 실차 확인 절차

> 모터와 서보를 움직이는 명령은 사람이 직접 낸다. 아래는 절차만 제시한다(AGENTS.md).
> **6.1을 건너뛰고 바닥에서 시작하지 않는다.**

### 6.1 바퀴 띄움 — 구역과 래치 확인

차를 받침대에 올려 바퀴가 바닥에 닿지 않게 한다. `/odom` 속도가 0이므로 구역은 가장 짧은
상태(약 0.21 ~ 0.46 m)다.

```bash
rosnode list   # 먼저 확인한다

roslaunch conf_speed car.launch \
  map:=$(rospack find conf_speed)/maps/corridor_20261119_204017.yaml \
  path_file:=$(rospack find conf_speed)/config/paths/course_straight.csv \
  controller:=false

# 다른 터미널
rostopic echo /safety/estop_state
```

| # | 할 일 | 봐야 할 것 |
|---|---|---|
| 1 | 띄운 직후 | `reason`이 `startup` → scan이 들어오면 1초쯤 뒤 `latched: False` |
| 2 | 복도에 그냥 둔다 | `latched: False`, `beams_in_zone: 0`. **벽 때문에 걸리면 `lateral_margin`을 줄이거나 차가 복도 중앙인지 본다** |
| 3 | 손바닥을 차 앞 약 0.3 m에 댄다 | `latched: True`, `reason: obstacle`, `min_range`가 손까지 거리와 맞는지 |
| 4 | 손을 뗀다 | 약 1초(`hold_s`) 뒤 `latched: False` |
| 5 | 상자를 차 앞 0.3 m에 놓는다 | `latched: True`. 상자를 치우면 1초 뒤 해제 |
| 6 | 상자를 차 **옆** 0.4 m에 놓는다 | `latched: False` (구역 반폭 0.235 m 밖) |
| 7 | 라이다 USB를 뺀다 | 0.3 s 뒤 `reason: scan_lost`, `latched: True`. 다시 꽂으면 해제 |

6, 7은 구역이 좁고 넓은 양쪽을 다 보는 것이다. 7은 `urg_node`가 다시 뜨는지도 같이 확인한다.

### 6.2 바퀴 띄움 — MPC가 실제로 멈추는지

```bash
roslaunch conf_speed mpc.launch condition:=B0
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
rostopic echo /mpc/debug/mode
```

| # | 할 일 | 봐야 할 것 |
|---|---|---|
| 1 | 손을 차 앞에 댄다 | `/mpc/debug`의 `mode`가 `estop`, `/ackermann_cmd`의 `speed`가 **정확히 0**. 바퀴가 선다 |
| 2 | 손을 뗀다 | 1초 뒤 `mode`가 `drive`로 돌아온다 |
| 3 | `rosnode kill /estop` | 1초(`estop_timeout`) 뒤 `mode`가 `estop_lost`, 속도 0 |
| 4 | 끝내고 | `/speed_control/enable false`를 낸 뒤 launch를 끈다 |

3을 한 뒤에는 `car.launch`를 다시 띄워 `estop` 노드를 살린다.

### 6.3 바닥 저속

사람이 차 옆에서 따라가며 언제든 물리 차단할 수 있는 상태로 한다. `mpc.yaml`의
`limits.v_max`를 임시로 낮춘다(예: 1.0).

| # | 할 일 | 봐야 할 것 |
|---|---|---|
| 1 | 가속 구간만 저속 주행 | 복도 벽으로 걸리지 않는지. 걸리면 그 자리의 `estop_state`를 bag에서 본다 |
| 2 | 사람이 약 2 m 앞에 선다 | 차가 서는지. 정지 위치에서 사람까지 거리를 줄자로 재서 기록한다 |
| 3 | 사람이 비켜도 | 차가 멈춘 상태라 1초 뒤 해제되고 다시 출발한다. **이 재출발을 예상하고 있어야 한다** |

2에서 멈춘 거리가 너무 짧으면 `zone.reaction_time`이나 `zone.margin`을 올린다. 너무 길면
(복도 끝에서 일찍 서서 trial이 안 끝난다) 내린다. 한 번에 하나만 바꾸고 기록을 같이 남긴다.

### 6.4 끌 때

`car.launch estop:=false`로 끌 수 있다. **바퀴를 띄운 점검에서만 쓴다.** 바닥에서 주행하는
trial은 반드시 `estop:=true`(기본값)로 한다. 끈 상태로 돈 trial은 기록에 표시한다.

## 7. 동결

실차 확인이 끝나면 `estop.yaml`의 `status`를 `FROZEN`으로 바꾸고 커밋한다. pilot 중에 이 숫자를
바꾸면 조건 간 안전망이 달라져 d_min 비교가 틀어진다.

실측 후 확정할 값: `zone.front_offset`(라이다 → 차체 앞끝, 지금은 추정값),
`zone.reaction_time`, `zone.margin`, `latch.min_beams`.
