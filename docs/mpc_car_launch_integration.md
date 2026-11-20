# car.launch에 MPC를 붙이는 수정안 (제안, 아직 적용하지 않았다)

> 상태: `car.launch` 수정은 **아직 하지 않았다**(2026-11-20). 운영은 아래 1절의 "두 launch" 조합으로 한다.
> `trial.yaml`의 `record_topics`는 M2가 merge된 뒤 넣었다(2.2절).
>
> M2(`feature/m2-quality`)는 2026-11-20에 merge됐다(75f022b). 두 launch를 같이 띄워 노드 이름과
> 토픽 충돌이 없는 것은 확인했다(1절). `car.launch` 자체를 고치는 일은 실차 점검 전에 서로의 변경이
> 겹치지 않게 따로 다룬다.

## 왜 car.launch를 아직 안 고쳤는가

M3 작업 시점에 `car.launch`, `course.yaml`, `scan_mask` 관련 파일은 M2 쪽에서 쓰고 있었다.
그래서 M3는 **새 파일만** 만들었다.

| 새로 만든 것 | 기존 파일 수정 |
|---|---|
| `launch/mpc.launch`, `config/mpc.yaml`, `config/v_ref.yaml` | 없음 |
| `src/mpc/*`, `scripts/v_ref_node.py`, `src/conf_speed/mpc_speed.py` | 없음 |
| `msg/MpcDebug.msg`, `tests/test_mpc_speed.py`, `tools/mpc_replay_bag.py` | 없음 |
| — | `CMakeLists.txt`, `package.xml` (MPC 시작/끝 주석으로 구역을 묶어 둠) |

`car.launch`와 `course.yaml`은 한 줄도 고치지 않았다. M2가 merge되면서 `CMakeLists.txt`는
`Quality.msg`와 `MpcDebug.msg`가 나란히 들어가고, `package.xml`은 `tf2_msgs`(M2)와 `roscpp`,
`eigen`(M3)이 같이 들어갔다.

### M2와 같이 띄웠을 때 (확인, 2026-11-20)

`car.launch mask_mode:=segment controller:=false` + `mpc.launch condition:=P`로 같이 띄워
확인했다.

- 노드 이름 중복 없음: `trial_distance`, `map_server`, `scan_mask`, `distance_trigger`, `amcl`,
  `quality`, `confidence`, `d_min` (car.launch) / `mpc`, `v_ref` (mpc.launch)
- 발행자가 2개 이상인 토픽 없음. `/ackermann_cmd`는 `controller:=false`일 때 `mpc`만 발행한다
- `/trial/distance`는 `distance_trigger`(열화 구간 판정)와 `mpc`(정지 구간 판정)가 같이 구독한다.
  둘 다 읽기만 하고 경계는 `course.yaml` 한 곳에서 읽으므로 서로 어긋나지 않는다
- `/speed_control/enable`은 `mpc`와 `v_ref`가 같이 구독한다. 출발은 사람이 한 번 내면 된다
- M2의 `quality` 노드는 `/quality`만 내고 제어기는 구독하지 않는다. MPC와 겹치지 않는다

## 1. 지금 쓰는 방법 (두 launch)

```bash
rosnode list   # 먼저 확인한다. 같은 이름 노드가 뜨면 기존 노드가 꺼진다

roslaunch conf_speed car.launch \
  map:=$(rospack find conf_speed)/maps/corridor_20261119_204017.yaml \
  path_file:=$(rospack find conf_speed)/config/paths/course_straight.csv \
  controller:=false

roslaunch conf_speed mpc.launch condition:=B0
```

`controller:=false`가 반드시 필요하다. `speed_controller_node.py`(기존 pure pursuit)와 `mpc_node`는
둘 다 `/ackermann_cmd`에 발행한다. 같이 뜨면 두 제어기의 명령이 번갈아 나가고, 로그의 명령값과
실제 명령이 달라져 분석이 틀어진다.

이 조합의 단점은 `controller:=false`를 빠뜨리면 조용히 섞인다는 것이다. 그래서 아래 2절로 합치는
것이 맞다.

## 2. 합칠 때의 수정안

### 2.1 car.launch

`controller` 인자를 문자열로 바꿔 한 번에 하나만 뜨게 한다. 기본값은 `mpc`로 둔다.
`speed_controller`는 기록용으로 남기고 결과에는 쓰지 않는다(AGENTS.md: 결과는 MPC로만 낸다).

```xml
  <!-- 주행 제어기: mpc(기본) | pure_pursuit | none.
       한 번에 하나만 뜬다. 둘 다 /ackermann_cmd에 발행하므로 같이 뜨면 명령이 섞인다. -->
  <arg name="controller" default="mpc"/>
  <arg name="mpc_config" default="$(find conf_speed)/config/mpc.yaml"/>
  <arg name="v_ref_config" default="$(find conf_speed)/config/v_ref.yaml"/>
```

```xml
  <!-- 기존 블록의 조건을 바꾼다 -->
  <node pkg="conf_speed" name="speed_controller" type="speed_controller_node.py" output="screen"
        if="$(eval arg('controller') == 'pure_pursuit')">
    ... (내용 그대로) ...
  </node>

  <!-- 새 블록. mpc.launch의 내용을 그대로 들여온다 -->
  <group if="$(eval arg('controller') == 'mpc')">
    <node pkg="conf_speed" name="mpc" type="mpc_node" output="screen">
      <rosparam command="load" file="$(arg mpc_config)" subst_value="true"/>
      <rosparam command="load" file="$(arg course_config)" ns="course"/>
      <param name="drive_topic" value="$(arg drive_topic)"/>
    </node>
    <node pkg="conf_speed" name="v_ref" type="v_ref_node.py" output="screen">
      <rosparam command="load" file="$(arg v_ref_config)"/>
      <param name="condition" value="$(arg condition)"/>
      <param name="v_b1" value="$(arg b1_speed)"/>
    </node>
  </group>
```

주의할 점:

- `car.launch`의 기존 `condition`, `b1_speed`, `drive_topic` 인자를 그대로 쓴다. MPC 쪽에 같은
  뜻의 인자를 또 만들지 않는다.
- `controller:=false`/`true`를 쓰는 기존 절차와 호출부(`tools/start_trial.py`, 문서)를 같이 고쳐야
  한다. 문자열로 바꾸면 `false`는 더 이상 유효한 값이 아니다. 과도기에는 `false`와 `none`,
  `true`와 `pure_pursuit`를 모두 받는 쪽이 안전하다.
- `car.launch`의 머리말 주석 중 "현재 제어기 경로(path.py)는 닫힌 루프 전용이다"는 MPC에는
  해당하지 않는다. MPC는 열린 경로(`src/mpc/ref_path.h`)를 쓴다. 합칠 때 주석을 고친다.
- `mpc.launch`는 지우지 않고 남긴다. bag 열린 루프 점검 도구(`tools/mpc_replay_bag.py`)가
  `pose_source`와 `drive_topic`을 덮어쓰며 이 launch를 쓴다.

### 2.2 trial.yaml (record_topics) — 완료

M2가 merge된 뒤 넣었다(2026-11-20). MPC 기록이 bag에 없으면 사후 분석을 할 수 없다.

```yaml
  - /mpc/debug
  - /mpc/v_ref
  - /mpc/v_ref_state
```

`/mpc/debug`는 예측 궤적을 담아 20 Hz에서 한 trial에 수 MB다. 용량이 문제가 되면 예측 궤적을 뺀
토픽을 따로 두는 쪽을 검토한다.

### 2.3 start_trial.py

`tools.controller_state_topic`이 `/speed_control/state`로 되어 있다. MPC는 그 토픽을 내지 않고
`/mpc/debug`를 낸다. 시작 전 확인(조건이 맞는지, 아직 disabled인지)을 MPC에서도 하려면 제어기에
따라 보는 토픽을 바꿔야 한다. `trial.yaml`에 `mpc_state_topic: /mpc/debug`를 더하는 쪽이 간단하다.

## 3. roadmap 3.3 (채워졌다)

| 항목 | 담당 |
|---|---|
| 거리 기반 열화 트리거 | M2 `distance_trigger_node.py` (car.launch `mask_mode:=segment`) |
| 거리 기반 정지 | `mpc_node` 안 (experiment_design 6.1이 "제어기 안"을 권장) |
| `/scan_raw` 전방 비상 정지 | `estop_node.py` → `/safety/estop` ([estop.md](estop.md)) |

`estop_node.py`는 `car.launch`에 들어 있다(`estop:=true` 기본). 기존 `d_min_node.py`는 안전 지표용으로
그대로 두었다. 셋 다 **실차 확인 전**이다.

`mpc_node`는 `/safety/estop`이 true면 다른 어떤 계산보다 먼저 속도 0을 낸다. 비상 정지 노드가
죽으면 `failsafe.estop_timeout` 뒤에 `estop_lost` 모드로 정지한다.

## 4. Confidence 토픽 (M2와 확정 전)

MPC와 v_ref 노드는 `/confidence`를 `conf_speed/Confidence` 타입으로 구독하고 `confidence` 필드
(`[0, 1]`)와 `stale`, `header.stamp`만 쓴다. 기존 `confidence_node.py`가 내는 타입 그대로다.
M2 merge 후에도 `confidence_node.py`와 `Confidence.msg`는 바뀌지 않았다.

- 토픽 이름은 `mpc.yaml`의 `confidence_topic`, `v_ref.yaml`의 `confidence_topic`으로 바꿀 수 있다.
- **Quality → Confidence 변환 숫자는 Phase 5(M2) 이후에 정한다.** `v_ref.yaml`의 `f_of_c`와
  `mpc.yaml`의 `failsafe.confidence_*`는 전부 임시값이고 파일에 표시해 두었다.
- M2가 타입을 바꾸기로 하면 두 파일의 토픽 이름과 구독 타입을 같이 고친다.
