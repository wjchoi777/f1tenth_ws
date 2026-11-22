# 4. Localization과 Quality

## 4.1 AMCL 설정

`src/conf_speed/config/amcl.yaml`에서 가져온다.

| 항목 | 값 |
|---|---|
| laser model | `likelihood_field` (`/rosout`에 `Done initializing likelihood field model.` 확인) |
| `laser_max_range` | −1.0 (scan의 `range_max` 30.0 m를 쓴다) |
| `min_particles` | 500 |
| `odom_alpha*` | TODO (`amcl.yaml` 값 그대로 인용. 시뮬 오도메트리 오차 모델에서 정했다는 사실도 같이 적는다) |

최대 거리 이상의 측정은 우도 계산에서 **완전히 제외**된다(upstream `amcl_laser.cpp:257-259`,
`// This model ignores max range readings`). 열화로 지운 빔에는 `inf`가 들어가므로
(`scan_mask.yaml no_return: inf`) 지운 빔은 계산에 들어가지 않는다.

## 4.2 Quality 후보

`quality_node.py`가 `/amcl_pose`와 `/particlecloud`에서 뽑는다. 계산은 `src/conf_speed/quality.py`에 있다.

| 후보 | 정의 |
|---|---|
| `sigma_along` | 위치 2×2 공분산을 **복도 방향**으로 투영한 표준편차 (m) |
| `sigma_cross` | 같은 공분산을 복도 **가로** 방향으로 투영한 표준편차 (m) |
| `sigma_xy` | 위치 2×2 공분산의 **최대 고유값** 제곱근 (m) |
| `sigma_yaw` | yaw 표준편차 (rad) |
| `spread_along/cross/yaw` | `/particlecloud` 균등 가중 분포의 축별 표준편차 (기록만) |
| `lateral` | AMCL pose의 복도 중심선 기준 좌우 위치 (m, 분석용) |

복도 축으로 나누는 이유: 직선 복도에서 AMCL은 좌우는 잘 맞히고 앞뒤를 잘 틀린다.
x/y로 보면 그 차이가 섞인다.

축 매핑은 검증했다(합성 공분산 투입 시험, `phase5_result_20261120.md` 판정 검증 1절):
x 분산만 큰 경우 `sigma_along` 0.5000 / `sigma_cross` 0.1000, y만 큰 경우 그 반대.

## 4.3 Quality → Confidence

`confidence.yaml`(동결, 태그 `phase5-criteria-v1`). 경계값은 2026-11-13에 **결과를 보기 전에**
물리적 의미로 정했다.

| 항목 | 값 | 근거(파일 주석) |
|---|---|---|
| `sigma_xy_good` | 0.05 m | 복도 폭과 차폭에서 무시할 수 있는 수준 |
| `sigma_xy_bad` | 0.30 m | 경로-벽 최소 여유(0.43 m)의 대부분을 잃는 수준 |
| `sigma_yaw_good` | 0.03 rad | lookahead 1 m에서 약 3 cm 측면 오차 |
| `sigma_yaw_bad` | 0.15 rad | 같은 기준 약 15 cm |
| 필터 | 1차, `filter_tau` 0.3 s |

`Confidence = min(score_xy, score_yaw)`이고 각 score는 good → 1, bad → 0 선형이다
(`src/conf_speed/logic.py`). 위치와 방향 중 **나쁜 쪽**을 따른다.

**주의:** `sigma_xy`는 최대 고유값이고, 이 복도에서 `sigma_along`(0.075 ~ 0.108)이
`sigma_cross`(0.025 ~ 0.038)의 약 3배다. 따라서 **최대 고유값은 항상 복도 방향 쪽이고
`sigma_xy` ≈ `sigma_along`이다.** Confidence가 사실상 복도 방향 성분을 따라간다는 뜻이고,
이것이 6절·7절 결과를 이해하는 핵심이다.

## 4.4 열화 (M2 masking)

`scan_mask.yaml`(동결). 각도는 laser frame rad, 양 끝 포함.

| 레벨 | `angle_intervals` | `random_drop_ratio` | 1081빔 중 지우는 수 |
|---|---|---|---|
| L0 | [] | 0.0 | 0 |
| L1 (미사용) | [[−0.35, 0.35]] | 0.1 | — |
| **L2** | [[−0.8, 0.8]] | 0.3 | **581 (각도 367 + 무작위 214) = 53.7%** |

무작위 드롭은 **각도 구간 밖** 빔에만 적용한다(`count = int(밖 빔수 × ratio)`).
seed 42이고 레벨 진입마다 난수열을 다시 시작한다.

열화 강도는 약하지 않았다(판정 검증 4절):

- L0 열화 구간에서 ±0.8 rad 안 빔의 **86.2%가 유효 반사**였다. 실제 정보가 제거된다
- AMCL이 실제로 쓰는 샘플 빔(`step = 18`, 61개) 기준으로 **유효 빔이 약 57개 → 약 27개(52% 감소)**
