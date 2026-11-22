# MPC B0 최소 실차 검증 (1회 세션)

> **이 검증은 연구 결론에 포함하지 않는다.** 연구는 Phase 5 NO-GO로 끝났다
> ([phase5_result_20261120.md](phase5_result_20261120.md), [phase5_cause_analysis.md](phase5_cause_analysis.md)).
> 여기서 보는 것은 "이미 구현한 선형 MPC가 실차에서 B0로 한 번 돈다"까지다. 엔지니어링 확인이다.

> 범위: **1회 세션, 저속 바닥 주행 3회.** 정교한 튜닝, 속도 상한 확대, 추가 코스는 하지 않는다.
> 기준 미달이면 **추가 튜닝 없이** 원인을 로그로 기록하고 종료한다.
> **서보 중립값(`steering_angle_to_servo_offset` 0.5304)과 앞바퀴 정렬은 수정하지 않는다.**
> 모터·서보를 움직이는 명령은 사람이 직접 낸다(AGENTS.md). 아래는 절차만 적는다.

전체 튜닝 절차는 [mpc_tuning.md](mpc_tuning.md)에 있다. 이 문서는 그중 **최소한만** 골라낸 것이고,
`mpc.yaml`의 `status`를 `FROZEN`으로 바꾸지 않는다(동결은 튜닝을 전제로 한 단계였고 그 단계는 하지 않는다).

## 0. 속도 값 (2026-11-23 결정, 확정)

`speed_to_erpm_gain`이 7630으로 바뀌어서 실제 속도 범위가 **0.26 ~ 0.66 m/s**다
(모터 기동 하한 2000 ERPM / 7630 = 0.262, 상한 5000 ERPM / 7630 = 0.655).
기존 설정값(2.0 / 1.0)은 모두 이 범위 **밖**이었다.

**B0 목표 속도를 0.45 m/s로 확정했다.** 적용할 값은 아래 표가 전부다.

| 파일 | 항목 | 이전 | **확정값** | 근거 |
|---|---|---|---|---|
| `v_ref.yaml` | `v_base` | 2.0 | **0.45** | B0는 이 값을 그대로 쓴다. 상한 0.655와 하한 0.262 사이 |
| `v_ref.yaml` | `v_min` | 1.0 | **0.30** | 기동 하한 0.262에 여유. 주행 중에만 적용된다 |
| `v_ref.yaml` | `v_max` | 2.0 | **0.60** | 상한 0.655에 약 10% 여유 |
| `mpc.yaml` | `limits.v_max` | 2.0 | **0.60** | `v_ref.yaml`과 같게 |
| `mpc.yaml` | `limits.v_min` | 1.0 | **0.30** | `v_ref.yaml`과 같게 |
| `mpc.yaml` | `mpc.v_lin_min` | 0.3 | **0.30 유지** | 선형화 기준 속도 하한. `v_min`과 같다 |
| `mpc.yaml` | `failsafe.speed` | 1.0 | **0.30** | `v_min` 이상이어야 모터가 돈다 |

### 적용 상태: 완료 (2026-11-23)

PR #4(`feature/m3-mpc`)가 merge된 뒤 `feature/b0-speeds` 브랜치에서 적용했다.
각 값의 주석에 "B0 최소 검증용, 2026-11-23 결정, 연구 결과와 무관"을 적어 두었다.

| 파일 | 항목 | 적용 |
|---|---|---|
| `src/conf_speed/config/v_ref.yaml` | `v_base`, `v_min`, `v_max` | 완료 |
| `src/conf_speed/config/mpc.yaml` | `limits.v_max`, `limits.v_min`, `failsafe.speed` | 완료 |

`controller.yaml`(`v_nominal` 2.0, `v_min` 1.0, `v_max` 2.0)은 **그대로 둔다.**
구 제어기(`speed_controller_node.py`)의 값이고 B0 검증은 MPC로 하므로 쓰이지 않는다.
TODO 주석만 달려 있다.

### 부수 영향 (확인했다)

- 가속 구간 길이(`course.yaml` accel 6.87 m)는 2.0 m/s 설계다. 0.45 m/s면 훨씬 짧게 끝난다. 문제 없다
- 정지 구간(station 17.57 ~ 22.05)은 거리 기반 정지라 속도와 무관하다
- `estop.yaml`의 전방 구역은 속도에 비례한다. 0.45 m/s에서 `x` 0.16 ~ 0.46 m로 짧아진다.
  사람이 앞에 서는 시험에서는 **차가 사람 앞 약 0.5 m까지 가서 선다.** 미리 알고 한다
- `mpc.yaml status`는 `DRAFT`로 둔다. 이 변경은 튜닝이 아니라 범위 밖 값을 범위 안으로 옮기는 것이다

## 1. 절차

### 1.1 저장소와 빌드 (Jetson)

```bash
cd ~/f1tenth_ws && git fetch && git checkout <merge된 브랜치> && git pull
# robo 저장소도 같이 맞춘다: gain 7630, wheelbase 0.33 (docs/JETSON_VALIDATION.md 0.1절)
grep -n "speed_to_erpm_gain\|wheelbase" ~/catkin_ws/src/robo/config/vesc.yaml
```

OSQP를 먼저 설치한다([osqp_jetson.md](osqp_jetson.md)). 그다음 빌드한다.

```bash
cd ~/conf_ws
catkin_make -DCMAKE_BUILD_TYPE=Release -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
source devel/setup.bash
```

- `catkin_make`만 쓴다(`catkin build` 금지).
- `-DCMAKE_BUILD_TYPE=Release`를 빼면 풀이 시간이 몇 배가 되어 측정이 의미를 잃는다.

### 1.2 Jetson 풀이 시간 측정 (차를 움직이지 않는다)

```bash
cd ~/conf_ws
catkin_make run_tests_conf_speed -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
./devel/lib/conf_speed/test_mpc_core --gtest_filter=SolveTime.*
```

`p50`, `p99`를 기록한다. 노트북 참고값(2026-11-20, N=20, dt=0.05): p50 0.17 ms, p99 0.19 ms.
**여기서 p99가 15 ms를 넘으면 바닥 주행으로 가지 않는다.** 설계를 먼저 본다.

### 1.3 gain 확인 주행 1회 (gain 적용 전)

`speed_to_erpm_gain`을 적용하기 **전에** 지금 설정으로 저속 직선 약 10 m를 사람이 조이스틱으로 몰고,
`/trial/distance`와 줄자를 비교한다.

```bash
roslaunch conf_speed car.launch     # controller 기본값 false
rosservice call /trial/reset_distance
# 주행 후
rostopic echo -n1 /trial/distance
```

- 비율(줄자 / `/trial/distance`)이 **7630 / 현재 gain**과 **3% 안에서** 맞으면 통과다.
- 맞지 않으면 그 자리에서 멈추고 숫자를 기록한다. 아래 단계로 가지 않는다.

### 1.4 gain 적용과 bringup 재기동

`car_vesc.yaml`과 robo의 `vesc.yaml`을 7630으로 맞춘 뒤 bringup을 **완전히 내리고 다시 띄운다.**
파라미터는 노드가 뜰 때만 읽는다.

```bash
rosnode list          # 먼저 확인한다. 같은 이름 노드가 뜨면 기존 노드가 꺼진다
# 모든 launch 종료 후
roslaunch conf_speed car.launch
rosparam get /speed_to_erpm_gain      # 7630인지 확인
```

### 1.5 비상 정지 확인 (바퀴 띄움)

차를 받침대에 올려 바퀴가 바닥에 닿지 않게 한다. 자세한 표는 [estop.md](estop.md) 6.1에 있다.
**최소한 아래 네 가지는 반드시 본다.**

| # | 할 일 | 봐야 할 것 |
|---|---|---|
| 1 | 띄운 직후 `rostopic echo /safety/estop_state` | `latched: True`(`startup` 또는 `scan_lost`). 스스로 풀리지 않는다 |
| 2 | `rosservice call /safety/estop_reset` | `success: True`, `latched: False` |
| 3 | 손바닥을 차 앞 약 0.3 m에 댄다 | `latched: True`, `reason: obstacle`. **손을 떼도 풀리지 않는다** |
| 4 | 상자를 차 **옆** 0.4 m에 놓는다 | `latched: False` (구역 반폭 0.235 m 밖) |

`zone.front_offset`은 0.16 m(실측)다. 정지 상태 구역은 `x` 0.16 ~ 0.41 m다.

### 1.6 MPC 바퀴 띄운 시험

```bash
roslaunch conf_speed mpc.launch condition:=B0
rosservice call /safety/estop_reset
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
rostopic echo /mpc/debug/mode
```

| # | 봐야 할 것 |
|---|---|
| 1 | `mode`가 `drive`가 된다. `/ackermann_cmd`의 `speed`가 0보다 크다 |
| 2 | **조향 부호**: 차를 왼쪽으로 기울여(또는 초기 위치를 경로 왼쪽으로 줘) `steering_cmd`가 경로로 되돌아오는 방향인지 본다. 좌우가 뒤집혀 있으면 바닥에 내리지 않는다 |
| 3 | **속도 부호**: 바퀴가 앞으로 도는지 본다. 뒤로 돌면 `forward_sign`(ERPM 부호)이 틀린 것이다. 바닥에 내리지 않는다 |
| 4 | 손을 차 앞에 댄다 → `mode`가 `estop`, `speed`가 **정확히 0**. 손을 떼도 `estop` 그대로 |
| 5 | `rosnode kill /estop` → 1초 뒤 `mode`가 `estop_lost`, 속도 0 |
| 6 | 끝내고 `/speed_control/enable false`를 낸 뒤 launch를 끈다. `car.launch`를 다시 띄워 estop 노드를 살린다 |

2와 3은 **부호 확인**이다. 바닥 주행 전에 반드시 통과해야 한다.

### 1.7 휠 상태 사진

앞바퀴 정렬이 틀어져 있다(고치지 않는다). 바닥에 내리기 전에 **사진으로 남긴다.**

- 차 앞에서 정면 사진 1장 (좌우 바퀴 각도 차이가 보이게)
- 위에서 내려본 사진 1장
- `rostopic echo -n1 /commands/servo/position`을 함께 찍거나 숫자를 메모한다
  (조향 명령 0일 때의 서보 값. `steering_angle_to_servo_offset` 0.5304여야 한다)

사진과 숫자를 세션 기록에 넣는다. 나중에 횡오차가 한쪽으로 쌓인 것을 설명할 유일한 증거다.

### 1.8 저속 B0 바닥 주행 3회

사람이 차 옆에서 따라가며 언제든 물리 차단할 수 있는 상태로 한다.

```bash
# 세션
roslaunch conf_speed car.launch controller:=false      # bringup + localization + 안전
roslaunch conf_speed mpc.launch condition:=B0          # 다른 터미널

# trial마다: 차를 출발 마커(맵 x -1.77)에 놓고
python src/conf_speed/tools/start_trial.py --condition B0 --level L0 --trial <n> --placement "marker ok"
# 출발은 사람이
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
# 정지 후
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: false"
```

- **3회만 한다.** 숫자를 보고 설정을 바꿔서 다시 돌리지 않는다.
- 비상 정지가 걸린 trial은 실패로 기록하고 그대로 둔다(지우지 않는다).
- 정지 구간(station 17.57 ~ 22.05) 안에서 서는지 본다.

### 1.9 종료

```bash
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: false"
# launch 전부 종료, bag을 노트북으로 복사
scp -r <jetson>:~/conf_speed_trials ~/f1tenth_ws/bags/
```

## 2. B0 통과 기준

**측정 전에 정한다. 결과를 본 뒤 바꾸지 않는다.**

| # | 기준 | 어디서 보는가 |
|---|---|---|
| 1 | **3 / 3 완주.** 비상 정지나 사람 개입 없이 정지 구간(station 17.57 ~ 22.05) 안에서 정지 | `/safety/estop`이 한 번도 true가 아니고, `/trial/distance` 최종값이 구간 안 |
| 2 | **QP 실패 0회.** 그 trial의 모든 주기에서 `solved == true` | `/mpc/debug`의 `solved`, `tools/b0_check.py`의 `solve_fail` |
| 3 | **지속적 조향 포화 없음** (정의는 2.1) | `tools/b0_check.py`의 `saturation.sustained`가 세 trial 모두 `false` |
| 4 | **비상 정지 정상 동작.** 1.5의 4항목과 1.6의 4, 5항목 모두 통과 | 사람이 현장에서 확인 |
| 5 | **Jetson 풀이 시간 p99 < 15 ms** | 1.2의 `test_mpc_core` 값과, trial 중 Jetson이 기록한 `/mpc/debug`의 `solve_time_ms` |

기준 5의 15 ms는 [mpc_tuning.md](mpc_tuning.md) 3절에서 2026-11-20에 미리 정한 값을 그대로 쓴다.

### 2.1 "지속적 조향 포화"의 정의 (2026-11-23 결정, 측정 전에 정했다)

> **열화 구간(station 7.87 ~ 14.07)에서 `|steering_cmd| >= 0.20 rad`가 1.0초 이상 연속으로 유지되면
> "지속적 조향 포화"다.** 세 trial 중 하나라도 해당하면 기준 3 불통과다.

| 항목 | 값 | 근거 |
|---|---|---|
| 임계 조향 | **0.20 rad** | 조향 한계는 0.21 rad(`course.yaml vehicle.max_steering`)다. 명령이 한계에 붙은 상태를 수 ms 지터 없이 세려고 조금 낮췄다 |
| 지속 시간 | **1.0 s** | 0.45 m/s에서 약 0.45 m를 한쪽 한계로 달린다는 뜻이다. 복도 반폭 여유(약 1.0 m)를 그 사이에 상당히 쓴다 |
| 보는 구간 | **열화 구간만** | 가속·정지 구간의 과도 응답을 세지 않으려는 것이다 |

숫자는 `config/b0_check.yaml`의 `saturation_abs_rad`, `sustained_s`, `zone`에 있다.
`tools/b0_check.py`가 `saturation.sustained`(true/false)와 함께
`saturation.frac`(포화 주기 비율), `saturation.longest_s`(최장 연속), `saturation.positive` /
`saturation.negative`(한쪽으로만 붙는지)를 낸다.
주행 구간 전체 값은 `saturation_drive`에 따로 나오고 **판정에 쓰지 않는다.**

연속 길이는 포화 시작 시각부터 **해제된 시각**까지로 센다. 마지막 포화 샘플까지로 재는 것보다
한 주기(20 Hz면 0.05 s) 길게 나오는데, 그쪽이 기준을 조금 더 엄하게 만들어 안전 쪽이다.

### 2.2 횡오차는 기록만 한다 (2026-11-23 확정)

> **횡오차에는 상한을 두지 않는다. 기록만 한다.** 이것이 최종 결정이고 TODO가 아니다.
> `|e_y|`의 평균·최대·RMS와 `|e_psi|`의 평균·최대를 숫자로 남기되 **통과 기준 1 ~ 5에 넣지 않는다.**

이렇게 정한 이유:

- **새 상한을 만들지 않는다.** 만들면 결과를 본 뒤 정한 기준이 되고, 이 프로젝트가 지켜 온
  "숫자는 측정 전에 동결한다"는 원칙을 깬다
- **`mpc_tuning.md` 3절의 기존 상한(RMS <= 5 cm, 최대 <= 15 cm, 10회 연속)도 적용하지 않는다.**
  그 기준은 **"튜닝해서 B0를 동결한다"는 단계**(roadmap 3.4)를 전제로 미리 정한 것이고,
  그 단계는 하지 않기로 했다. 전제가 사라진 기준을 3회 주행에 끌어다 쓰면 통과든 불통과든 의미가 없다
- **`e_y`는 참값이 아니다.** MPC가 자기 입력(AMCL pose)으로 계산한 제어 수렴 지표다.
  AMCL이 틀리면 `e_y`가 0이어도 차는 중심선에서 벗어나 있다
- **앞바퀴 정렬이 틀어진 상태이고 고치지 않는다.** 서보 중립값(0.5304)도 그대로 둔다.
  그래서 횡오차가 한쪽으로 쌓이는 것은 제어기 성능이 아니라 기계 상태를 반영할 수 있다

위 두 사실(참값 아님, 정렬 틀어짐)은 보고서 한계 절에 적는다. 측정값은 부록 A3 표에 그대로 넣는다.
`b0_check.py`의 `abs_e_y`, `abs_e_psi`, `e_y_signed_mean`이 그 숫자다.

## 3. 기록할 항목과 뽑는 방법

`config/trial.yaml`의 `record_topics`에 `/mpc/debug`, `/mpc/v_ref`, `/safety/estop`,
`/safety/estop_state`가 들어 있다. bag에서 아래 숫자를 뽑는다.

```bash
# 노트북 컨테이너에서
python src/conf_speed/tools/b0_check.py ~/f1tenth_ws/bags/<trial>.bag --out /tmp/b0_<n>.json
# 3개를 한 번에
python src/conf_speed/tools/b0_check.py ~/f1tenth_ws/bags/*.bag --out /tmp/b0_all.json
```

| 항목 | 출력 키 | 쓰는 곳 |
|---|---|---|
| 모드별 주기 수 | `modes` | 완주 확인, `estop`/`estop_lost`가 섞였는지 |
| QP 실패 수 | `solve_fail` | 기준 2 |
| 풀이 시간 p50/p95/p99/max | `solve_time_ms` | 기준 5 (단, Jetson이 기록한 bag이어야 한다) |
| 횡오차 평균·최대·RMS | `abs_e_y` | 기록만 (2.2절) |
| heading 오차 평균·최대 | `abs_e_psi` | 기록만 |
| 횡오차 부호 평균 | `e_y_signed_mean` | 한쪽으로 쌓이는지(정렬 증거) |
| 조향 명령 평균 / 절대 평균 / 범위 | `steering_mean`, `steering_abs_mean`, `steering_min`, `steering_max` | 평균 조향 과다 여부(정렬 증거) |
| 지속적 조향 포화 여부 | `saturation.sustained` | **기준 3 (통과/불통과)** |
| 조향 포화 비율 / 최장 연속 / 구간 수 / 좌우 개수 (열화 구간) | `saturation.{frac, longest_s, runs, positive, negative}` | 기준 3의 근거, 정렬 증거 |
| (참고) 주행 전체 포화 | `saturation_drive` | 기록만 |
| 속도 평균·최대 | `speed`, `speed_cmd` | 설정한 저속으로 돌았는지 |
| 주행 거리 최대 | `distance_max` | 기준 1(정지 구간 안) |
| slack 사용 주기 수 | `slack_cycles` | 불합격 사유는 아니다. 기록만 |

횡오차, heading 오차, **조향 포화 판정**은 **열화 구간(`b0_check.yaml`의 `zone`)** 샘플만 묶는다.
조향 평균과 속도는 `mode == drive`인 모든 주기를 쓴다.

## 4. 기준 미달이면

**추가 튜닝을 하지 않는다. 서보 중립값과 휠 정렬도 수정하지 않는다.**
아래를 로그로 기록하고 종료한다.

| 증거 | 무엇을 적는가 |
|---|---|
| 한쪽 조향 한계 반복 | `saturation.positive` vs `saturation.negative`, `saturation.longest_s`, 그때의 `path_s` |
| 평균 조향 과다 | `steering_mean`(부호 포함), `steering_abs_mean`, 1.7의 휠 사진과 서보 값 |
| 횡오차 한쪽 누적 | `e_y_signed_mean`, `abs_e_y.max`, s에 따른 `e_y` 그래프 |
| QP 실패 | `solver_status`, `iterations`, 실패 직전 `v`와 `e_y` |
| 풀이 시간 초과 | `solve_time_ms` 분위수, `-DCMAKE_BUILD_TYPE=Release` 여부 |
| 정지 구간 밖 정지 | `distance_max`, `/trial/distance_state`, 멈춘 자리를 줄자로 재서 함께 |

기록할 곳: 세션 메모 + `tools/b0_check.py` JSON + bag. 보고서 부록 "B0 최소 검증"에 그대로 넣는다.
**원인을 고치려는 다음 세션을 계획하지 않는다.** 범위는 1회 세션이다.

## 5. 세션 체크리스트 (한 페이지)

```
[ ] 0  (적용 완료) 속도 값 확인만: rosparam get /v_ref/v_base -> 0.45,
       /mpc/limits/v_max -> 0.60, /mpc/limits/v_min -> 0.30 (다르면 브랜치를 확인하고 멈춤)
[ ] 0  (결정 완료) 지속적 조향 포화 = 열화 구간 |조향| >= 0.20rad 1.0초 이상 연속 — 2.1절
[ ] 0  (결정 완료) 횡오차는 상한 없이 기록만 — 2.2절
[ ] 1  Jetson pull, OSQP 설치 확인, catkin_make -DCMAKE_BUILD_TYPE=Release
[ ] 1  robo vesc.yaml: gain 7630, wheelbase 0.33 확인
[ ] 2  test_mpc_core SolveTime p50/p99 기록  → p99 >= 15ms면 중단
[ ] 3  gain 확인 주행 1회(약 10m): /trial/distance vs 줄자, 3% 안  → 벗어나면 중단
[ ] 4  car_vesc.yaml + robo vesc.yaml 7630 적용, bringup 완전 재기동, rosparam get 확인
[ ] 5  바퀴 띄움: estop startup 래치 / reset / 손 0.3m / 손 떼도 유지 / 옆 상자 0.4m
[ ] 6  바퀴 띄움 MPC: mode drive / 조향 부호 / 속도 부호 / 손 대면 speed 0 / estop_lost
[ ] 7  휠 사진 2장 + 조향 0일 때 서보 값 메모
[ ] 8  바닥 저속 B0 주행 1회차  (start_trial, enable, 정지, disable)
[ ] 8  바닥 저속 B0 주행 2회차
[ ] 8  바닥 저속 B0 주행 3회차
[ ] 9  enable false, launch 전부 종료, bag을 노트북으로 복사
[ ] 9  b0_check.py 3개 실행, 2절 기준 1~5 표로 정리
[ ] 9  미달 항목은 4절 표대로 증거만 기록하고 종료 (추가 튜닝 없음)
```

안전: 물리 차단 수단(무선 스위치 또는 배터리 분리)을 손에 들고 한다. 바닥 주행은 사람이 옆에서 따라간다.
