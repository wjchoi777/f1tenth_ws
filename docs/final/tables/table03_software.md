# 표 3. 소프트웨어 구성

| 구분 | 항목 | 값 | 출처 |
|---|---|---|---|
| 실차 OS | Ubuntu 18.04 (L4T R32.6.1, aarch64) | — | `jetson/env/system.txt` |
| 실차 ROS | **ROS Melodic** (`ros-melodic-*` 239개 패키지) | — | `jetson/env/ros_packages.txt` |
| 언어 | Python **2.7**, C++**14** (GCC 7.5) | — | `CLAUDE.md` 코드 규칙 |
| 빌드 | `catkin_make` (**`catkin build` 금지**), `-DCMAKE_BUILD_TYPE=Release` | — | `docs/mpc_b0_minimal_check.md` 1.1 |
| QP 솔버 | **OSQP 0.6.3** (commit `0dd00a5`, `~/opt/osqp`) | — | `jetson/env/osqp_version.txt` |
| localization | `amcl` (`likelihood_field`, `min_particles` 500, `laser_max_range` −1.0) | — | `config/amcl.yaml`, 보고서 4.1절 |
| 워크스페이스 (실차) | `~/conf_ws` (이 저장소 → `src/conf_speed` 링크), `~/catkin_ws` (robo, f1tenth_system) | — | `CLAUDE.md` 환경 |
| 개발 환경 | Docker `f1tenth-melodic` (Ubuntu 18.04 + ROS Melodic + Python 2) | — | `docker/Dockerfile` |
| 시각화 | Lichtblick (localhost:8080) + `foxglove_bridge` (8765) | — | `jetson/install_bridge.sh` |
| 분석(그림·표) | 호스트 Python 3 + matplotlib (ROS 불필요) | — | `docs/final/figures/make_figures.py` |

## 우리가 만든 ROS 패키지 `conf_speed`

| 종류 | 이름 | 하는 일 |
|---|---|---|
| 노드 (Python) | `scan_mask_node` | 레벨에 따라 `/scan`의 빔을 지워 `/scan_loc`을 만든다. `/scan_raw`는 원본 그대로 |
| 노드 (Python) | `quality_node` | `/amcl_pose`·`/particlecloud` → `sigma_along/cross/xy/yaw`, particle spread |
| 노드 (Python) | `confidence_node` | Quality → Confidence (`min(score_xy, score_yaw)`) |
| 노드 (Python) | `trial_distance_node` | `/odom` 누적 → `/trial/distance`, `/trial/reset_distance` 서비스 |
| 노드 (Python) | `distance_trigger_node` | 주행 거리로 열화 구간에서만 레벨 적용 |
| 노드 (Python) | `d_min_node` | `/scan_raw` → `/safety/d_min` (안전 지표, 분석용) |
| 노드 (Python) | `estop_node` | `/scan_raw` 전방 직사각형 구역 → `/safety/estop` (래치, 사람만 해제) |
| 노드 (Python) | `v_ref_node` | 조건별 목표 속도 → `/mpc/v_ref`. **조건 간 차이는 여기 하나뿐** |
| 노드 (**C++14**) | `mpc_node` | 선형화 kinematic bicycle MPC(N=20, dt=0.05) + OSQP, 20 Hz → `/ackermann_cmd` |
| 메시지 | `Quality`, `Confidence`, `DMin`, `EstopState`, `MpcDebug` | 분석에 필요한 내부 상태를 bag에 남긴다 |
| 설정 | `config/*.yaml` 23개 | 숫자는 전부 여기 둔다. 코드에 상수로 박지 않는다 |
| 도구 | `tools/*.py` 15개 | trial 시작, bag 점검, 재생, 보정, 분석, `b0_check.py` |

## 동결 파일 (수정하지 않는다)

| 파일 | 무엇을 고정하는가 | 태그 |
|---|---|---|
| `config/phase5_criteria.yaml` | Phase 5 판정 기준 3조건 | `phase5-criteria-v1` |
| `config/confidence.yaml` | Quality → Confidence 매핑 경계 | 같음 |
| `config/scan_mask.yaml` | 열화(L0/L2) 강도 | 같음 |

다른 열화 조건이 필요하면 결과 폴더에 **사본**을 만들어 재생 인자로 넘긴다
(원인 분석의 `scan_mask_cause.yaml`).
