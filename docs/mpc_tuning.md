# MPC 실차 튜닝과 B0 동결 (roadmap 3.4)

> 상태: 절차만 정리했다. 아직 실차에서 돌리지 않았다(2026-11-20).
> 설계 근거는 [experiment_design.md 1.3](experiment_design.md#13-제어기-mpc), 규칙은 [AGENTS.md](../AGENTS.md).
> 숫자는 `src/conf_speed/config/mpc.yaml`과 `config/v_ref.yaml`에만 둔다. 이 문서에 다시 적지 않는다.

> **2026-11-23 숫자 정정.** 이 문서의 구간 숫자는 출발 마커가 맵 원점이던 때의 값(가속 끝 5.1,
> 회복 끝 15.8, 정지 끝 20.3)이었다. 2026-11-20에 마커를 맵 x -1.77로 옮겨 station이 +1.75됐으므로
> 현재 값(6.87 / 17.57 / 22.05, `course.yaml zone_presets.straight_remapped`)으로 고쳤다.
> 맵 x 위치는 바뀌지 않았다.

## 0. 범위와 전제

- 대상은 B0다. B0는 MPC 튜닝 기준이고 pilot에는 넣지 않는다(AGENTS.md).
- roadmap은 M3를 Phase 5 GO 이후로 둔다. 일정 때문에 M2와 병행해 코드를 먼저 만들었고,
  **Phase 5가 NO-GO면 이 절차는 수행하지 않는다.**
- 모터와 서보를 움직이는 명령은 사람이 직접 낸다. 이 문서는 절차만 제시한다(AGENTS.md).
- 선행 조건: roadmap 1.1(안전 확인, 명령 끊기면 1초 안에 정지)과 1.2(거리 보정)가 끝나 있어야 한다.
  `speed_to_erpm_gain`이 보정되지 않으면 `v_min`(2000 ERPM 한계)과 주행 거리 기준 정지가 둘 다 어긋난다.

## 1. 노드 구성과 띄우는 방법

MPC는 `car.launch`에 들어 있지 않다. M2 작업과 충돌을 피하려고 `car.launch`를 고치지 않았다.
합치는 방안은 [mpc_car_launch_integration.md](mpc_car_launch_integration.md)에 있고, M2와 정리한 뒤에 합친다.

```bash
# 띄우기 전에 반드시 확인한다. 같은 이름 노드가 뜨면 기존 노드가 꺼진다(AGENTS.md)
rosnode list

# 1) bringup + localization + 안전 지표. 제어기는 끈다
roslaunch conf_speed car.launch \
  map:=$(rospack find conf_speed)/maps/corridor_20261119_204017.yaml \
  path_file:=$(rospack find conf_speed)/config/paths/course_straight.csv \
  controller:=false

# 2) MPC + 목표 속도
roslaunch conf_speed mpc.launch condition:=B0
```

`controller:=false`가 꼭 필요하다. `speed_controller_node.py`와 `mpc_node`는 같은 `/ackermann_cmd`에
발행하므로 둘이 같이 뜨면 명령이 섞인다. 뜬 직후에는 두 노드 모두 0 명령만 낸다.

출발은 사람이 낸다.

```bash
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
# 멈출 때
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: false"
```

보는 토픽:

| 토픽 | 내용 |
|---|---|
| `/mpc/debug` (`conf_speed/MpcDebug`) | 모드, 오차, 목표 속도, 명령, 풀이 시간, slack, 예측 궤적 |
| `/mpc/v_ref` (`std_msgs/Float64`) | 목표 속도. B0/B1/P가 갈리는 유일한 값 |
| `/mpc/v_ref_state` | 조건, 쓰인 f(C), 히스테리시스 래치 여부 |
| `/ackermann_cmd` | 실제로 낸 명령 |

## 2. 순서 (바퀴 띄움 → 바닥 저속 → 목표 속도)

이 순서를 건너뛰지 않는다. 바퀴를 띄운 상태에서 부호가 틀린 것을 못 잡으면 바닥에서 벽으로 간다.

### 2.1 바퀴 띄움

차를 받침대에 올려 바퀴가 바닥에 닿지 않게 한다.

1. `controller:=false`로 car.launch를 띄우고 `/amcl_pose`가 출발점 근처로 수렴하는지 본다
   (`tools/set_initial_pose.py`).
2. mpc.launch를 띄우고 `/mpc/debug`의 `mode`가 `disabled`인지, `speed_cmd`와 `steering_cmd`가 0인지 본다.
3. enable을 켜고 `mode`가 `drive`가 되는지, `solved`가 true인지, `solve_time_ms`를 본다.
4. **부호 확인.** 차를 손으로 들어 복도 중심선 왼쪽(맵 +y, 진행 방향 왼쪽)으로 옮기면
   `e_y`가 +가 되고 `steering_cmd`가 −(오른쪽)여야 한다. 반대면 경로나 좌표계가 틀렸다. 멈춘다.
5. enable을 끄고 `speed_cmd`가 0으로 가는지 본다.

### 2.2 바닥 저속

사람이 차 옆에서 따라가며 언제든 물리 차단할 수 있는 상태로 한다.

1. `mpc.yaml`의 `limits.v_max`를 임시로 낮춰(예: 1.0) 저속만 나오게 한다.
2. 출발 → 가속 구간(station 0~6.87 m)만 지나고 enable을 끈다.
3. `/mpc/debug`에서 `e_y`, `steering_cmd`, `solve_time_ms`, `slack_used`를 본다.
4. 좌우로 흔들리면(진동) 순서대로 본다.
   - `delay_compensation`이 실제 지연보다 작은지 (가장 흔한 원인)
   - `weights.r_ddelta`가 작아 조향 명령이 주기마다 튀는지
   - `weights.q_y`가 커서 과하게 반응하는지
5. 반응이 느려 오차가 안 줄면 `q_y`를 올리거나 `r_delta`를 내린다. 한 번에 하나만 바꾼다.

### 2.3 목표 속도까지

`v_max`를 설계값으로 되돌리고 코스를 끝까지 간다(정지 구간 station 17.57~22.05 m에서 섬).

1. 정지 구간에 들어가면 `mode`가 `stop_zone`이 되고 `v_ref_used`가 0인지 본다.
2. station 22.05 m를 넘으면 `mode`가 `stop_hard`가 되고 `speed_cmd`가 정확히 0인지 본다.
3. 정지 위치를 줄자로 재서 기록한다. 오도메트리 오차만큼 밀린다.
4. 매 trial 후 사람이 출발 마커에 다시 놓는다(수동 재배치).

### 2.4 숫자를 바꿀 때 규칙

- 한 번에 하나만 바꾸고, 바꾼 값과 그때의 `/mpc/debug` 기록을 같이 남긴다.
- 결과를 본 뒤 기준을 고치지 않는다. 아래 3절 합격 기준은 **측정 전에** 정했다.
- 튜닝이 끝나면 `mpc.yaml`의 `status`를 `FROZEN`으로 바꾸고 커밋한다. 그 커밋 이후 숫자를 바꾸면
  B0가 다른 제어기가 되므로 pilot 결과와 함께 쓸 수 없다.

## 3. B0 합격 기준 (측정 전에 정했다, 2026-11-20)

10회 연속 통과해야 한다. 한 번이라도 못 넘으면 10회를 처음부터 다시 센다.

| # | 기준 | 측정 |
|---|---|---|
| 1 | 횡오차 RMS ≤ 5 cm | `/mpc/debug`의 `e_y`, 가속 끝(station 6.87 m) ~ 회복 끝(station 17.57 m) 구간 |
| 2 | 횡오차 최대 ≤ 15 cm | 같은 구간의 `max abs(e_y)` |
| 3 | 풀이 성공 100% | 그 trial에서 QP를 돌린 모든 주기에 `solved == true` |
| 4 | Jetson 풀이 시간 p99 < 15 ms | 같은 trial의 `solve_time_ms` (4절) |
| 5 | 10회 연속 통과 | 위 네 가지를 모두 만족한 trial이 연속 10회 |

### 기준 1, 2의 한계 (중요)

**이 횡오차는 AMCL pose로 계산한 제어 수렴 지표이고, 절대 위치 오차가 아니다.**

- 이 프로젝트에 위치 참값(GT)은 없다(AGENTS.md). `e_y`는 MPC가 자기 입력(AMCL)으로 계산한 값이라,
  AMCL이 틀리면 `e_y`가 0이어도 차는 중심선에서 벗어나 있을 수 있다.
- 그래서 이 기준은 **"제어기가 자기 입력을 기준으로 경로에 붙는다"**까지만 보증한다. 차가 복도
  중앙에 있다는 보증이 아니다.
- 기준 1, 2는 **L0(정상)에서만** 측정한다. L2에서는 AMCL이 흔들리는 것이 실험 조건이라 이 값으로
  제어기를 판정할 수 없다.
- 보고서에도 이 한계를 적는다. 궤적과 벽 여유는 실차의 `/scan_raw` 기반 d_min으로만 본다
  (experiment_design.md 6.3, 6.5).

### QP 풀이 실패와 slack

- 기준 3은 풀이 실패가 0이라는 뜻이다. `solve_fail`이 한 번이라도 나오면 그 trial은 불합격이다.
  원인은 `/mpc/debug`의 `solver_status`와 `iterations`로 본다.
- `slack_used`는 불합격 사유가 아니다. 소프트 제약은 벽에 붙는 상황에서 QP가 실패해 정지하는 것보다
  페널티를 물고 계속 푸는 쪽을 택한 설계다. 다만 **slack이 쓰인 trial은 기록에 표시한다.** 자주
  쓰이면 `lateral_margin`이나 `q_y`를 다시 본다.

## 4. Jetson에서 빌드하고 풀이 시간 재기

### 4.1 빌드

OSQP 설치가 먼저다([osqp_jetson.md](osqp_jetson.md)). 설치 위치가 컨테이너와 달라서 경로를 넘겨야 한다.

```bash
cd ~/conf_ws            # 이 저장소를 ~/conf_ws/src/conf_speed로 링크한 워크스페이스
catkin_make -DCMAKE_BUILD_TYPE=Release -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
source devel/setup.bash
```

- `catkin_make`만 쓴다(`catkin build` 금지, AGENTS.md).
- `-DCMAKE_BUILD_TYPE=Release`를 빼면 풀이 시간이 몇 배로 늘어난다. 측정값이 의미를 잃는다.
- `osqp_DIR` 경로는 워크스페이스마다 한 번만 주면 CMake 캐시에 남는다.
- 빌드가 막히면 [osqp_jetson.md의 "주의"](osqp_jetson.md)를 먼저 본다(`#include <osqp.h>`,
  `${CMAKE_DL_LIBS} m` 링크).

### 4.2 노드 없이 먼저 재기 (권장)

실차를 움직이기 전에 Jetson에서 풀이 시간만 본다. 단위 테스트가 닫힌 루프를 돌리며 분위수를 찍는다.

```bash
cd ~/conf_ws
catkin_make run_tests_conf_speed -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
# 또는 빌드된 실행 파일을 직접
./devel/lib/conf_speed/test_mpc_core --gtest_filter=SolveTime.*
```

`[풀이 시간, 노트북 참고용] ... p50=... p99=...` 줄이 나온다. 이 테스트의 상한(50 ms)은 노트북
기준이라 **합격 판정에 쓰지 않는다.** Jetson 기준은 위 기준 4(p99 < 15 ms)이고, 아래 4.3의 실차
측정으로 판정한다. 테스트 값이 15 ms를 넘으면 실차에서는 더 느리므로 설계를 먼저 고친다.

참고(2026-11-20, 노트북 컨테이너, N=20, dt=0.05): p50 0.17 ms, p99 0.19 ms.

### 4.3 실차 측정 (판정용)

```bash
# trial 중 기록한 bag에서 본다. /mpc/debug가 record_topics에 들어가야 한다(아래 5절)
python src/conf_speed/tools/mpc_replay_bag.py <bag> --out /tmp/mpc_check --condition B0
```

이 도구는 **노트북에서** bag을 다시 돌리므로 그 출력의 풀이 시간은 노트북 값이다. Jetson 값은
trial 중 Jetson이 직접 기록한 `/mpc/debug`의 `solve_time_ms`를 봐야 한다.

```bash
# Jetson에서 찍은 bag의 solve_time_ms 분위수
rostopic echo -b <bag> -p /mpc/debug/solve_time_ms > /tmp/solve.csv
```

- `solve_time_ms`는 OSQP의 `info->run_time`이다. 노드의 나머지 계산(경로 탐색, QP 조립, 발행)은
  포함되지 않는다. 주기를 못 맞추는지는 `/mpc/debug` 헤더 시각 간격으로 따로 본다
  (목표 20 Hz, 간격 0.05 s).
- p99가 15 ms에 가까우면 순서대로 본다: `-DCMAKE_BUILD_TYPE=Release` 여부 → `solver.polish`를
  false로 → `solver.max_iter` 낮추기 → `horizon` 줄이기.
  `horizon`을 줄이면 제어기가 달라지므로 그 전 튜닝 결과를 다시 확인한다.

## 5. 기록

`config/trial.yaml`의 `record_topics`에 MPC 토픽이 들어 있다(2026-11-20, M2 merge 후 추가).

```yaml
  - /mpc/debug
  - /mpc/v_ref
  - /mpc/v_ref_state
```

`/mpc/debug`는 예측 궤적(상태 21개, 입력 20개)을 담아서 20 Hz 기준 한 trial(약 20초)에 수 MB다.
용량이 문제가 되면 예측 궤적을 뺀 토픽을 따로 두는 쪽을 검토한다. rosbag은 커밋하지 않는다.

## 6. 바꾸면 안 되는 것

- Confidence는 목표 속도만 바꾼다. 비용 가중치와 제약은 B0/B1/P와 Confidence에 따라 바꾸지 않는다.
  구조로 지키려고 목표 속도를 별도 노드(`v_ref_node.py`)로 뗐다.
- 최저 속도 제한은 주행 중에만 적용한다. 정지 구간, 비상 정지, disabled는 반드시 0을 허용한다.
- 정지와 열화 구간 판정은 `/trial/distance`(오도메트리)로 한다. localization pose로 바꾸지 않는다.
- 전방 비상 정지(`estop_node.py`)는 바닥 주행 trial에서 끄지 않는다([estop.md](estop.md)).
- 클리핑과 최저 속도 제한은 이 제어 코드에서만 한다. 하위 노드가 명령값을 바꾸지 않게 한다.
