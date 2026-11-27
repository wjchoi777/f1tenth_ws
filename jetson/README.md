# Jetson 전용 코드와 환경 (실차 Jetson Nano)

이 폴더는 **노트북에서 빌드되지 않는 실차 쪽 자료**를 모아 둔 것이다. 연구 코드(`src/conf_speed`)와
달리 Jetson의 다른 워크스페이스(`~/catkin_ws`)에 있거나, 환경을 기록한 파일이다.
2026-11-23 B0 최소 검증 세션 시점의 상태이고, 2026-11-24에 Jetson에서 받아 왔다.

| 경로 | 무엇인가 |
|---|---|
| `src/robo/` | 실차 기본 구동 패키지(VESC 드라이버 + ackermann 변환 + teleop). `~/catkin_ws/src/robo`의 사본 |
| `patches/f1tenth_system/` | upstream `f1tenth_system`에 올린 커밋 2개와 현장 상태 기록 |
| `env/` | OS·ROS·OSQP 버전, 설치 패키지 목록, 네트워크 설정, 11/23 실행 로그, Jetson 풀이 시간 측정 |
| `tools/odom_diag/` | 2026-11-20 오도메트리·gain 진단 스크립트 11개(5절). bag을 **읽기만** 한다 |
| `robo_with_git_history.tar.gz` | `src/robo`와 같은 패키지를 `.git`까지 묶은 것(커밋 9개, 86 KB). robo는 원격 저장소가 없어 이 묶음이 유일한 이력이다 |
| `debs/`, `fetch_bridge_debs.sh`, `install_bridge.sh` | foxglove_bridge 설치용 arm64 deb와 설치 스크립트(기존 파일) |

실차 환경 요약: Jetson Nano(t210, R32.6.1), Ubuntu 18.04, ROS Melodic, Python 2.7, GCC 7.5,
워크스페이스 `~/conf_ws`(이 저장소를 `src/conf_speed`로 링크) + `~/catkin_ws`(robo, f1tenth_system).

**워크스페이스 체인 (2026-11-24에 각 `devel/_setup_util.py`로 확인)**

| 워크스페이스 | 빌드 때 underlay |
|---|---|
| `~/catkin_ws` | `/opt/ros/melodic` |
| `~/conf_ws` | `~/catkin_ws/devel` → `/opt/ros/melodic` |
| `~/KORA_K3` (이전 사용자 overlay, 이 저장소에 포함하지 않음) | `~/catkin_ws/devel` → `/opt/ros/melodic` |

`conf_ws`와 `KORA_K3`는 둘 다 `catkin_ws` 위에 따로 얹혀 있고 한 줄로 이어져 있지 않다.
2026-11-23 실차 mpc 실행 때의 환경도 `CMAKE_PREFIX_PATH=~/conf_ws/devel:~/catkin_ws/devel:/opt/ros/melodic`
였다(ROS 로그의 roslaunch 환경 기록).

---

## 1. `src/robo` — 실차 기본 구동 패키지

`roslaunch robo inha.launch` 하나로 VESC 드라이버와 `ackermann_to_vesc`를 띄운다.
`conf_speed`의 `car.launch`가 bringup으로 이것을 쓴다(`docs/mpc_car_launch_integration.md`).

적용 방법 (Jetson):

```bash
cp -r jetson/src/robo ~/catkin_ws/src/robo      # 이미 있으면 config/vesc.yaml만 비교한다
cd ~/catkin_ws && catkin_make                   # catkin build 금지
source devel/setup.bash
```

`config/vesc.yaml`에서 **실험에 직접 영향을 주는 값**은 아래 세 개다. 이 값이 다르면
bag의 명령값과 실제 거동이 달라져 분석이 틀어진다.

| 항목 | 값 | 비고 |
|---|---|---|
| `speed_to_erpm_gain` | **7630** | 2026-11-23 줄자 보정으로 확인(줄자 1025 cm, 비율 1.006) |
| `steering_angle_to_servo_offset` | **0.5304** | 서보 중립값. 틀어져 있는 것을 알고도 **고치지 않았다**(보고서 한계) |
| `wheelbase` | **0.33 m** | 줄자 실측 |

`inha.launch`가 드라이버에 거는 제한: speed ±5000 ERPM, servo 0.27 ~ 0.80.
`robo/README.md`에 `KORA_K3/drive_main.py`가 이 제한을 우회해 `/commands/servo/position`에
직접 발행한다는 경고가 있다. **그 launch는 실험에 쓰지 않는다.**

`src/`와 `scripts/`의 다른 파일(`wall_follow.py`, `disp*.py`, `aeb.py` 등)은 이전 수업·실습에서
쓰던 것이고 이 연구에서는 쓰지 않았다. 지우지 않고 받은 상태로 둔다.

## 2. `patches/f1tenth_system` — upstream 패치 2개

Jetson의 `~/catkin_ws/src/f1tenth_system`에서 우리가 만든 변경은 **커밋 2개뿐**이다.

| 파일 | 커밋 | 내용 |
|---|---|---|
| `0001-vesc_driver-parse-COMM_GET_VALUES-with-FW-6.x-offset.patch` | `c3ad71e` | VESC FW 6.2의 `COMM_GET_VALUES` 바이트 오프셋에 맞춰 파싱. 안 고치면 `/sensors/core`의 ERPM·전압이 엉뚱한 값이 된다 |
| `0002-vesc_ackermann-clamp-steering-angle-to-max_steering_.patch` | `0c01e43` | `ackermann_to_vesc`에서 조향각을 `max_steering_angle`(기본 0.21 rad)로 클램프. 하위 노드가 서보 기계 한계를 넘지 않게 한다 |

적용 방법 (Jetson, `~/catkin_ws/src/f1tenth_system`):

```bash
cd ~/catkin_ws/src/f1tenth_system
git checkout melodic                 # 기준: 로컬 melodic 브랜치 43dc275 (2022-08-09)
git checkout -b inharobo-fw6
git am /path/to/jetson/patches/f1tenth_system/0001-*.patch \
       /path/to/jetson/patches/f1tenth_system/0002-*.patch
cd ~/catkin_ws && catkin_make
```

| 그 밖의 파일 | 무엇인가 |
|---|---|
| `uncommitted_status.txt`, `uncommitted.diff` | 2026-11-24 시점의 `git status`와 `git diff HEAD`(29파일). **대부분 이전 사용자가 남긴 변경이고 우리 것이 아니다.** 검토 없이 그대로 적용하지 않는다 |
| `untracked_small.tar.gz` | 추적되지 않는 작은 파일(`urg_node/`, `disp.py`, `closed_map.launch` 등). 역시 이전 사용자 것으로 추정 |
| `ORIGINAL_README.txt` | 묶음을 만들 때 적은 원본 메모 |

`opencv/`(719 MB, 공개 소스)와 vim 임시파일은 묶음에서 제외했다.

## 3. `env/` — 환경과 현장 로그

| 파일 | 내용 |
|---|---|
| `system.txt` | `uname`, `/etc/nv_tegra_release`(R32.6.1), `nvpmodel -q`(MAXN) |
| `osqp_version.txt` | OSQP **0.6.3**(`v0.6.3`, commit `0dd00a5`), 설치 경로 `~/opt/osqp` |
| `ros_packages.txt` | `dpkg -l ros-melodic-*` 239줄 |
| `bashrc` | Jetson `~/.bashrc`. `ROS_MASTER_URI=http://127.0.0.1:11311`, `KORA_K3/devel/setup.bash`를 source한다 |
| `interfaces` | `/etc/network/interfaces`. eth0 고정 192.168.0.15 (라이다 192.168.0.10과 같은 망) |
| `jetson_solvetime_20261123.txt` | **Jetson 풀이 시간 측정 원본**. `catkin_make run_tests_conf_speed` 전체 출력과 `test_mpc_core --gtest_filter=SolveTime.*` 결과, `CMAKE_BUILD_TYPE=Release` 확인, CPU governor |
| `mpc_warn_summary.txt` | 11/23 두 실행의 `/mpc` WARN 분류(비상 정지 입력 3814줄, QP 실패 12줄). 한글이 `?`로 깨진 이유와 복원 근거 |
| `mpc_logs_20261123/` | 두 실행(`45ef35d8` 20:50~21:01, `3f49d824` 21:09~22:14)의 `~/.ros/log` 사본. `mpc_lines_*.log.gz`는 `/mpc` 줄만 뽑은 것 |

`mpc_logs_20261123/`에서 **`master.log`와 `roslaunch-*.log`는 용량 때문에 지웠고**,
50 KB를 넘는 파일(`rosout.log`, `estop-14.log`, `mpc_lines_*.log`)은 gzip으로 두었다.
`zcat`으로 본다.

### Jetson 풀이 시간 (기준 5의 근거)

`jetson_solvetime_20261123.txt`의 `SolveTime.LaptopReference`(이름은 "노트북 참고용"이지만
**Jetson에서 돌린 것**이다. 경로가 `/home/inharobo/conf_ws`다):

| 실행 | N | dt | n | p50 | p99 | max |
|---|---|---|---|---|---|---|
| `catkin_make run_tests_conf_speed` 안에서 | 20 | 0.05 | 400 | **1.179 ms** | **1.269 ms** | 1.719 ms |
| `--gtest_filter=SolveTime.*` 단독 | 20 | 0.05 | 400 | **1.181 ms** | **1.345 ms** | 1.891 ms |

`CMAKE_BUILD_TYPE=Release`를 확인하고 측정했다. 14개 테스트 모두 통과했다.
이 값은 테스트 config(`v_max` 2.0, `v_ref` 2.0)로 400회 닫힌 루프를 돈 것이고,
B0 실제 값(0.60 / 0.45)과 다르다. 실제 주행 중 값은 bag의 `/mpc/debug.solve_time_ms`에 있다
(`docs/mpc_b0_result_20261123.md`).

## 4. 받아 온 원본 묶음 (저장소 밖)

| 노트북 경로 | 내용 |
|---|---|
| `~/jetson_src.tar.gz` | `robo` 패키지 원본(`.git` 포함) |
| `~/jetson_patches/` | 위 2절 파일의 원본 |
| `~/jetson_env/` | 위 3절 파일의 원본(로그 전체, 지우지 않은 상태) |
| `~/f1tenth_jetson_20261124.tar.gz` (+ `.md5`) | 11/24 Jetson 전체 묶음 190 MB. 저장소에 넣지 않는다 |

---

## 5. `tools/odom_diag` — 오도메트리·gain 진단 스크립트 (2026-11-20)

`speed_to_erpm_gain`이 틀린 것을 찾고 7630을 확정할 때 쓴 스크립트다. 모두 **읽기 전용**(bag을
읽기만 한다)이고 Python 2 + rosbag + numpy로 돈다. 결과 txt·csv는 저장소에 넣지 않았다.
보고서의 사후 보정(`docs/bag_correction_20261120.md`)과 B0 일탈 8(`docs/mpc_b0_result_20261123.md`)이
이 스크립트들을 가리킨다.

| 스크립트 | 용도 |
|---|---|
| `diag.py` | trial bag의 오도메트리 진단(`/odom` vs 명령 속도 등). 안에 `GAIN = 2000.0`이 고정되어 있다(당시 설정값) |
| `start1s.py` | bag 첫 1초의 ERPM, 명령 속도, odom vx (출발 직후 상태 확인) |
| `scan_motion.py` | 오도메트리 없이 `/scan_raw` 거리 변화로 움직임 확인 |
| `icp_motion.py` | `/scan_raw` scan-to-scan ICP로 이동 추정 |
| `icp2.py` | ICP + 진행 방향 관측성, 같은 구간 ERPM 적분 CSV. 복도 진행 방향을 과소 추정하므로 gain 결정에는 쓰지 않았다 |
| `mapmatch.py` | 첫·마지막 scan을 맵에 전역 매칭, 진행 방향 모호성 프로파일 |
| `mapseries.py` | 일정 간격으로 scan을 맵에 전역 매칭(`mapmatch.py` 사용) |
| `maptrack.py` | 오도메트리 없이 scan-to-map 추적 + ERPM 적분. **gain 진단의 주 도구**(bag 6개에서 7629 ± 24) |
| `aggregate.py` | `maptrack.py` 결과(`t00N_track.csv`)에서 bag별 gain 집계. `MAP_SCALE = 1.065`는 당시 미확인 값이고, 이후 맵 축척은 정상으로 확인됐다(기둥 간격 900 cm) |
| `amcl_at_s.py` | `/trial/distance`가 지정 station을 지날 때의 `/amcl_pose` x 확인(출발 x 기본 −1.77) |
| `calib.py` | bag 하나 + 줄자 거리(cm)로 gain 보정. `calib.py BAG TAPE_CM LATERAL_CM` |

**`calib.py` 알려진 버그 (고치지 않았다)**

- "still before"(출발 전 1초 정지) 계산: 첫 `|ERPM| > 300` 직전에 `50 < |ERPM| < 300`인 구간(서서히
  출발)이 있으면 정지 구간의 시작이 끝보다 늦어져 **음수**가 나오고 FAIL로 판정한다. 2026-11-23
  calib_01에서 `−0.40 s`로 나왔다. 원본 데이터는 출발 전 약 20.3 s 동안 ERPM 0, 명령 0이었고,
  사전 기준(비율 0.97 ~ 1.03, gain 7400 ~ 7860) 안이어서 사람 판단으로 채택했다(비율 1.006, gain 7629).
  **결과를 본 뒤 판정 도구를 고치면 판정이 흔들리므로 고치지 않았다.**
- 출력의 `/trial/distance` 줄은 gain 2000을 가정한 계산이 박혀 있다. gain 7630으로 달린 bag에는 맞지 않는다.

## 6. `robo_with_git_history.tar.gz` — robo 패키지의 git 이력

`src/robo/`는 커밋된 파일만 펼쳐 둔 사본이고, 이 묶음은 같은 패키지를 `.git`까지 포함해 받은 것이다
(86 KB, 커밋 9개, 마지막 `a25491f` "vesc.yaml: gain 7630, wheelbase 0.33"). robo는 **원격 저장소가 없어서**
이 파일이 유일한 이력이다. `.git/config`에 remote나 자격 정보는 없다.

```bash
tar xzf jetson/robo_with_git_history.tar.gz -C ~/catkin_ws/src   # robo/ 가 통째로 풀린다
git -C ~/catkin_ws/src/robo log --oneline
```
