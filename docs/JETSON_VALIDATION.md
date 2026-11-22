# Jetson 검증 절차 (8단계 실차 부분)

> **2026-11-13:** 실차 bringup은 이제 `car.launch`가 포함한다(`car_bringup.launch`). trial 운영은
> [experiment_design.md](experiment_design.md) 4절과 README "실차 bringup과 trial 운영" 절을 따른다.

> **상태: 미실행.** 이 문서는 사람이 수행하는 절차다. 작성 과정에서 Jetson이나 실차에서
> 아무것도 실행하지 않았다. 모터·서보를 움직이는 단계는 [ACTUATOR_TESTS.md](ACTUATOR_TESTS.md)의
> 안전 조건(지지대, 물리 차단 수단)을 먼저 만족해야 한다.
> 노트북 측정값을 Jetson 성능으로 대신 쓰지 않는다.

## 0. 준비

- 차량 bringup이 `/scan`(Hokuyo 40Hz), `/odom`, TF `odom→base_link`, `base_link→laser`를 내는지 확인
- 실차 트랙 맵(`map.yaml`)과 그 맵 기준 경로 CSV가 필요하다. 경로는 `tools/make_path.py`와
  트랙에 맞는 `path_*.yaml`로 만든다. levine 경로를 실차에 쓰지 않는다.
- `speed_to_erpm_gain` 보정 전에는 v_min(1.0m/s = 2000 ERPM 가정)을 확정값으로 쓰지 않는다

### 0.1 robo 저장소(Jetson `~/catkin_ws/src/robo`)도 같이 맞춘다 — 사람이 직접 한다

`conf_speed`의 `config/car_vesc.yaml`은 robo의 `config/vesc.yaml`(`inha.launch`가 읽는다)과 **같은 값이어야
한다.** 같은 roscore에서 둘을 같이 띄우면 나중에 뜬 쪽이 루트 파라미터를 덮어쓰기 때문이다. 2026-11-22에
`conf_speed` 쪽만 고쳤으므로, 실차 세션 전에 robo 쪽을 사람이 직접 아래와 같이 맞춘다. **이 저장소에서는
robo를 수정할 수 없다(별도 저장소다). 여기 적는 것은 절차뿐이다.**

| 파라미터 | robo 현재 | 맞출 값 | 근거 |
|---|---|---|---|
| `speed_to_erpm_gain` | 2000 | **7630** | 맵 정합 7629, 줄자 기둥 간격 교차 확인 7627 ± 16 (`car_vesc.yaml` 주석) |
| `wheelbase` | 0.25 | **0.33** | 2026-11-13 차량 실측 (`course.yaml vehicle.wheelbase`) |

```bash
# Jetson에서 사람이 실행한다. 바꾸기 전 값을 먼저 적어 둔다.
grep -n "speed_to_erpm_gain\|wheelbase" ~/catkin_ws/src/robo/config/vesc.yaml
# 수정 후 bringup을 다시 띄우고, 한 번은 바퀴를 띄운 상태로 확인한다.
```

바꾼 뒤 확인: 저속 주행 1회에서 `/trial/distance`와 줄자 거리가 3% 안에 들어오는지
([mpc_b0_minimal_check.md](mpc_b0_minimal_check.md)의 gain 확인 주행). 안 맞으면 그 자리에서 멈추고 기록한다.

## 1. 설치와 오프라인 테스트 (구동 없음)

```bash
cp -r /media/<USB>/conf_speed ~/catkin_ws/src/
cd ~/catkin_ws && catkin_make && source devel/setup.bash
python src/conf_speed/tests/test_logic.py      # ROS master 불필요
```

## 2. 읽기 전용 점검

```bash
rosnode list                      # 같은 이름 노드(amcl, map_server 등)가 이미 있으면 띄우지 않는다
rostopic hz /scan
rosrun tf tf_echo odom base_link
rosrun tf tf_echo base_link laser
```

## 3. 처리 성능 측정 (구동 없음)

제어기 없이 띄워서 localization 파이프라인만 측정한다.

```bash
# map, path_file, controller는 기본값(course.yaml 코스, controller:=false)을 쓴다
roslaunch conf_speed car.launch scan_mask_level:=L2
```

다른 터미널에서 각 60초 이상:

```bash
rostopic hz /scan_raw /scan_loc          # 목표 약 40Hz
rostopic hz /confidence                  # 목표 40Hz
rostopic delay /scan_loc                 # header 대비 지연
rostopic echo /scan_mask/state           # last_scan.processing_ms
rostopic hz /amcl_pose                   # 차를 손으로 밀 때만 갱신된다
top -b -n 1 | head -20                   # amcl, scan_mask CPU
```

L0과 L2를 각각 기록한다. 기록할 항목: 날짜, 커밋, Jetson 전원 모드(`nvpmodel -q`),
각 토픽 주기 평균/최소, processing_ms 평균/최대, CPU 사용률.
판정 기준(제안): `/scan_loc` 38Hz 이상, processing_ms 최대 25ms 미만.

## 4. 정지 상태 localization 점검 (모터 전원 차단 상태)

차를 손으로 밀면서 Lichtblick에서 `/amcl_pose`와 `/confidence`가 맵과 맞게 움직이는지 본다.
시작 위치는 `/initialpose`로 준다. L2로 바꿨을 때 Confidence가 내려가는지도 본다.

## 5. 제어 명령 경로 점검 (바퀴를 띄운 상태, 사람이 실행)

1. `controller:=true condition:=B0`으로 띄운다. 이 시점에 제어기는 0 명령만 낸다.
2. `rostopic echo /speed_control/state`에서 `mode: disabled`를 확인한다.
3. 실행자가 준비되면 `rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"`
4. `/ackermann_cmd`(또는 실제 drive 토픽)의 speed/steering과 `/commands/motor/speed`,
   `/commands/servo/position`을 비교한다. **하위 노드가 값을 다시 자르거나 바꾸는지** 확인한다
   (ERPM = gain × speed + offset 외의 변경이 있으면 기록하고 멈춘다).
5. 정지: `rostopic pub -1 /speed_control/enable std_msgs/Bool "data: false"` 후 모터 0 명령 확인.

## 6. 실차 주행 (팀 결정 후)

실차 주행 실험은 다음이 정해진 뒤에만 한다: gain 보정과 v_min, 실차 열화 구간 트리거 방식,
비상정지 절차, 트랙 경로. 이 저장소에는 아직 실차 실험 러너가 없다.
