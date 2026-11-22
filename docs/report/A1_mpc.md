# 부록 A1. MPC 구현

> **이 부록은 연구 결론에 쓰이지 않는다.** Phase 5가 NO-GO라 제어 실험으로 가지 않았다.
> 엔지니어링 기록이다. 브랜치 `feature/m3-mpc`(PR #4), `feature/estop`(PR #5).

출처: `docs/mpc_tuning.md`, `src/conf_speed/config/mpc.yaml`, `config/v_ref.yaml`,
`src/conf_speed/src/mpc/`.

## A1.1 구조

| 항목 | 값 |
|---|---|
| 모델 | kinematic bicycle (뒷바퀴 축 기준). 상태 [x, y, yaw, v], 입력 [조향 δ, 가속 a] |
| 풀이 | 기준 경로·기준 속도 주위에서 선형화한 LTV MPC를 QP로. 솔버 **OSQP**. 비선형 MPC는 쓰지 않는다 |
| 구현 | C++14 노드(`src/mpc/mpc_node.cpp`, `mpc_core.cpp`, `ref_path.cpp`). Melodic, GCC 7.5 |
| 주기 | 20 Hz (`mpc.rate`), `mpc.dt`와 같게 둔다 |
| 예측 | N = 20, dt = 0.05 s (1.0 s) |
| pose 입력 | tf(map→base_link) 기본, `amcl_pose`도 가능. 속도는 `/odom`(VESC) |
| 경로 | 열린 직선 편도 `config/paths/course_straight.csv` (점 간격 0.05 m) |

## A1.2 제약과 가중치

| 항목 | 값 | 출처 |
|---|---|---|
| 조향 | ±0.21 rad (`course.yaml vehicle.max_steering`) | `mpc.yaml` 주석 |
| 조향 변화율 | 1.5 rad/s | `mpc.limits.max_steering_rate` |
| 가속 | −2.0 ~ 1.5 m/s² | `mpc.limits.a_min/a_max` |
| 속도 | 0 <= v <= `v_max`. 주행 중에만 `v_min` 이상 | `mpc.limits` |
| 횡오차 소프트 제약 | e_y 한계 = 복도 반폭 1.4375 − 차 반폭 0.135 − `lateral_margin` 0.30 | `mpc.lateral_margin` |
| slack 페널티 | `w_quad` 1000, `w_lin` 1000 | `mpc.slack` |
| 가중치 | q_y 10, q_psi 5, q_v 1, r_delta 1, r_ddelta 20, r_a 0.5, r_da 2, 종단 ×5 | `mpc.weights` |
| 선형화 속도 하한 | `v_lin_min` 0.3 m/s (0에서 선형화하면 조향이 모델에서 사라진다) | `mpc.v_lin_min` |
| 지연 보상 | 0.08 s (임시값) | `mpc.delay_compensation` |

**속도 값은 gain 7630 반영 후 범위 밖이었다.** 이전 값 `v_max` 2.0, `v_min` 1.0인데 실제 범위는
0.26 ~ 0.66 m/s다. 2026-11-23에 **B0 목표 속도 0.45 m/s로 확정하고 적용했다**
(`v_ref.yaml` `v_base` 0.45 / `v_min` 0.30 / `v_max` 0.60,
`mpc.yaml` `limits.v_max` **0.60** / `limits.v_min` **0.30** / `failsafe.speed` **0.30**).
각 값의 주석에 "B0 최소 검증용, 2026-11-23 결정, 연구 결과와 무관"을 적었다.
**이 값은 Phase 5 판정과 원인 분석에 쓰이지 않는다.** 근거는 `docs/mpc_b0_minimal_check.md` 0절.

## A1.3 조건 간 차이는 목표 속도 하나뿐

```
/confidence ──> v_ref_node.py ──> /mpc/v_ref ──> mpc_node
```

| 조건 | 목표 속도 |
|---|---|
| B0 | `v_base` 고정 |
| B1 | 보정된 고정 속도 `v_b1` (`none`이면 시작 거부) |
| P | `v_min + (v_nominal − v_min) × f(C)` |

**비용 가중치와 제약은 세 조건에서 완전히 같다.** 구조로 지키려고 목표 속도를 별도 노드로 뗐다.
그래서 조건 간 차이를 `v_ref_node` 로그만 보고 확인할 수 있다.

`f(C)`(`v_ref.yaml f_of_c`)는 조각별 선형이고 **전부 임시값이다(TEMPORARY).**
Quality → Confidence 변환 숫자는 Phase 5 이후에 정하기로 했고, **Phase 5가 NO-GO라 정하지 않았다.**
변화율 제한(감속 2.0, 가속 0.5 m/s², 비대칭)과 히스테리시스(0.4 / 0.55, 0.5 s)도 임시값이다.

## A1.4 fail-safe

전부 "감속 또는 정지"만 하고 비용·제약은 건드리지 않는다. 자동 정지(정지 구간)와 비상 정지는 항상 이긴다.

| 조건 | 동작 |
|---|---|
| pose가 0.5 s보다 오래됨 | 정지 |
| `v_ref` 끊김 0.5 s | 목표 속도 0으로 감속 |
| Confidence 끊김 / 낮음 / 급락 | 감속 (`confidence_min` 0.2, `confidence_drop` 0.4 / 0.3 s 창, 1.0 s 유지). **임시값** |
| QP 연속 3회 실패 | 정지. 그 전까지 조향 유지 + 감속 |
| estop 노드 1.0 s 조용 | `estop_lost` 모드로 정지 |
| `require_confidence` | **false** (Phase 5 전이라 Confidence 없이도 주행한다) |

## A1.5 풀이 시간

| 환경 | p50 | p99 | 출처 |
|---|---|---|---|
| 노트북 컨테이너 (N=20, dt=0.05, 2026-11-20) | 0.17 ms | 0.19 ms | `mpc_tuning.md` 4.2 |
| **Jetson Nano** | **TODO** | **TODO** | B0 최소 검증 세션(부록 A3) |

판정 기준은 Jetson 기준 p99 < 15 ms이고 2026-11-20에 미리 정했다.
노트북 테스트의 상한(50 ms)은 판정에 쓰지 않는다.

빌드는 `catkin_make -DCMAKE_BUILD_TYPE=Release -Dosqp_DIR=...`다.
Release를 빼면 풀이 시간이 몇 배가 된다. OSQP 설치는 `docs/osqp_jetson.md`.

## A1.6 검증 상태

| 항목 | 상태 |
|---|---|
| C++ 단위 테스트 (`test_mpc_core`) | 통과 (노트북) |
| Python 단위 테스트 (`test_mpc_speed.py`) | 통과 |
| 합성/재생 점검 (`tools/mpc_replay_bag.py`) | TODO (어디까지 돌렸는지 확인해 적는다) |
| 실차 바퀴 띄움 | **미실행** |
| 실차 바닥 주행 | **미실행** (B0 최소 검증 세션, 부록 A3) |
| `mpc.yaml status` | **DRAFT.** 동결하지 않는다(동결은 튜닝 단계를 전제했고 그 단계는 하지 않는다) |
