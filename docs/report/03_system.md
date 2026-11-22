# 3. 시스템 구성

숫자는 모두 `src/conf_speed/config/`에서 가져왔다. 코드에 상수로 박지 않는다는 규칙을 따른다.

## 3.1 차량과 센서

| 항목 | 값 | 출처 |
|---|---|---|
| 플랫폼 | F1TENTH (Jetson Nano, Ubuntu 18.04, ROS Melodic) | — |
| wheelbase | 0.33 m (2026-11-13 실측) | `course.yaml vehicle.wheelbase` |
| 차 폭 | 0.27 m (실측) | `course.yaml vehicle.width` |
| base_link → laser x | 0.24 m | `car_bringup.yaml laser_static_tf` |
| 라이다 | Hokuyo UST-10LX, 270°, 1081빔, 약 40 Hz | `scan_mask.yaml`, bag 확인 |
| 조향 한계 | ±0.21 rad (서보 0.27 ~ 0.80, 중앙 0.5304) | `course.yaml`, `car_vesc.yaml` |
| `speed_to_erpm_gain` | **7630** (맵 정합 7629, 줄자 기둥 간격 교차 확인 7627 ± 16) | `car_vesc.yaml`, `bag_correction_20261120.md` |
| 속도 범위 | 상한 5000 ERPM / 7630 = 약 **0.66 m/s**, 모터 기동 하한 2000 / 7630 = 약 **0.26 m/s** | 위에서 계산 |

**앞바퀴 정렬이 틀어져 있고 이 연구에서 고치지 않았다.** 서보 중립값 0.5304도 그대로 두었다
(10절 한계).

## 3.2 코스

맵 `corridor_20261119_204017`(2026-11-19 hector 매핑)의 위쪽 가로 복도를 서쪽으로 편도 주행한다.

| 항목 | 값 | 출처 |
|---|---|---|
| 복도 폭 | 2.875 m (두 벽 직선 맞춤) | `course.yaml corridor.width` |
| 복도 방향 | 맵 +x, heading 0.00167 rad (0.096°) | `course.yaml corridor.heading` |
| 출발 마커 | 맵 x −1.77 (줄자 실측: 마커 → 첫째 기둥 가까운 면 550 cm) | `course.yaml start_pose` |
| 구간(station) | 가속 0 ~ 6.87, 진입 6.87 ~ 7.87, **열화 7.87 ~ 14.07**, 회복 14.07 ~ 17.57, 정지 17.57 ~ 22.05 | `course.yaml zone_presets.straight_remapped` |
| 열화 구간 위치 | 맵 x 6.1 ~ 12.3. 특징 없는 구간(5.6 ~ 12.8) 안에 양쪽 0.5 m 여유 | `course.yaml` 주석 |
| 북쪽 기둥(벽에서 0.4 m 돌출) | 맵 x 3.73 ~ 4.63, 12.78 ~ 13.68, 21.9 ~ 22.8 | `course.yaml` 주석, 줄자 기둥 간격 900 cm = 맵 9.05 m |

열화 구간은 **설계상 특징이 없다.** 이 선택이 결과를 지배한다(7절).

구간 판정과 정지는 **localization이 아니라 VESC 주행 거리**(`/trial/distance`)로 한다.
masking이 판정 입력을 바꾸는 순환을 피하기 위해서다.

## 3.3 노드 구성

```
/scan (urg_node, 40Hz)
  └ scan_mask_node ──> /scan_raw  (열화 없음: 안전 지표, 분석 기준)
                   └─> /scan_loc  (열화 적용: localization 입력)
/scan_loc ──> amcl ──> /amcl_pose ──> quality_node   ──> /quality
                                  └─> confidence_node ──> /confidence
/odom (vesc_to_odom) ──> trial_distance_node ──> /trial/distance
                                              └─> distance_trigger_node ──> 열화 구간에서만 레벨 변경
/scan_raw ──> d_min_node   ──> /safety/d_min      (안전 지표, 분석용)
         └──> estop_node   ──> /safety/estop      (전방 비상 정지, 수동 해제)
/confidence ──> v_ref_node ──> /mpc/v_ref ──> mpc_node ──> /ackermann_cmd
```

- 열화는 `/scan_loc`에만 들어간다. `/scan_raw`는 레벨과 무관하다
- `/scan_raw`를 쓰는 안전망과 분석 기준은 실험 조건에 영향받지 않는다
- 제어기(MPC)는 C++14 노드다. 자세한 것은 부록 A1

## 3.4 제어기 (요약, 상세는 부록 A1)

| 항목 | 값 | 출처 |
|---|---|---|
| 모델 | 선형화 kinematic bicycle (LTV MPC), QP는 OSQP | `mpc_tuning.md` |
| 예측 | N = 20, dt = 0.05 s (1.0 s) | `mpc.yaml` |
| 제약 | 조향 ±0.21 rad, 조향 변화율, 가속 범위, v >= 0 | `mpc.yaml` |
| 조건 간 차이 | **목표 속도 함수 하나뿐.** 비용 가중치와 제약은 B0/B1/P에서 같다 | `experiment_design.md` 1.3 |
| 풀이 시간(노트북 참고값, N=20 dt=0.05) | p50 0.17 ms, p99 0.19 ms | `mpc_tuning.md` 4.2 |
| 실차 풀이 시간 | **TODO** (B0 최소 검증 세션 후, 부록 A3) |

**MPC는 이 보고서의 결과에 쓰이지 않았다.** Phase 5가 NO-GO라 제어 실험으로 가지 않았다.
구현과 최소 검증은 엔지니어링 기록으로 부록에 넣는다.
