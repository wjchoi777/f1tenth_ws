# 5. 실험 방법

## 5.1 설계 순서 (동결이 먼저다)

1. 코스, 열화 강도, Confidence 매핑을 **결과를 보기 전에** config에 넣고 동결했다
2. Phase 5 판정 기준을 **결과를 보기 전에** 커밋하고 git 태그로 동결했다 (`phase5-criteria-v1`,
   2026-11-20). 묶은 파일은 `phase5_criteria.yaml`, `confidence.yaml`, `scan_mask.yaml` 셋이다
3. 기본 bag 6개를 기록했다
4. 재생해서 판정했다
5. 판정 후 기준을 **바꾸지 않았다**

판정 전에 "결과와 상관없이 공식으로 받아들인다"고 정해 두었다.

## 5.2 Phase 5 판정 기준 (동결, `phase5_criteria.yaml`)

| # | 조건 | 값 |
|---|---|---|
| primary 지표 | `sigma_along`, 열화 구간 샘플 **평균**, 클수록 나쁘다 | — |
| 1 | **방향 일치**: L2가 L0보다 나빠진 블록 수 | 6 / 6 필요 |
| 2 | **primary CI**: 블록별 차이의 Hodges-Lehmann 정확 CI가 0을 제외 | 신뢰수준 0.95 요구 (6블록이면 실제 96.9%) |
| 3 | **dynamic range**: ΔConfidence(L0 − L2) 블록별 차이의 HL 추정 | >= 0.1 |

조건 3의 0.1 근거(파일 주석, 2026-11-20): P 목표 속도 차이 = (v_nominal − v_min) × ΔC이고,
P와 B1의 평균 속도 일치 허용 오차 5% × v_nominal 2.0 = 0.1 m/s보다 작은 감속은 두 조건을 구분하지 못한다.
(v_nominal − v_min) = 1.0이므로 ΔC >= 0.1이다.

블록 = 기본 bag 하나. 블록 값 = 같은 블록·같은 레벨 재생 값들의 평균(반복은 AMCL 난수 변동을 줄이려는
것이고 표본이 아니다).

보조 신호(`sigma_xy`, `sigma_cross`, `sigma_yaw`, `confidence`, `e_lat_abs`)는 같은 계산을 보여 주기만 하고
**판정에 쓰지 않는다**(`secondary`, 파일에 탐색적이라고 적혀 있다).

## 5.3 데이터: 2026-11-20 기본 bag 6개 (사후 보정)

> **사후 보정 데이터다. 한계 3종을 이 보고서에서 결과를 인용하는 모든 곳에 같이 쓴다.**
> (1) gain은 같은 bag의 맵 정합으로 추정, (2) 출발 전 정지 규칙 위반, (3) 녹화 시작 위치는 추정.

그날 기록한 bag 6개는 `speed_to_erpm_gain` 설정이 2000(실제 약 7630)이어서 오도메트리가 약 3.81배
부풀었고, `check_bags.py`가 6개 모두 FAIL(출발 전 정지 규칙 위반)로 판정했다. 원본을 그대로 두고
ERPM과 서보 명령에서 궤적을 다시 적분한 보정 bag으로 재생했다(`bag_correction_20261120.md`).

교차 확인: 기둥 간격(줄자 900 cm = 맵 9.05 m)으로 추정한 gain **7627 ± 16 (CV 0.2%, 범위 7599 ~ 7642)**.
보정에 쓴 7630과 0.04% 차이다.

bag마다 녹화 전 이동 거리가 달라서 시작 위치와 구간 경계가 다르다. `replay_overrides.yaml`로 넘겼다.

| 항목 | 값 |
|---|---|
| bag 수 | 6 (= 블록 6) |
| bag 길이 | 약 101 ~ 111 s |
| scan / odom 주기 | 약 40 Hz / 50 Hz (6개 모두 기준 통과) |
| 보정 후 최대 주행 거리 | 48.1 ~ 49.6 m |

## 5.4 재생 (rosbag replay)

차는 움직이지 않는다. 같은 bag을 masking 레벨만 바꿔 재생하면서 AMCL을 새로 돌리고
Quality·Confidence를 다시 계산한다.

```
입력 bag (/scan_raw, /odom, /tf, /tf_static)
  └ replay_bags.py ── 레벨 × 반복마다 replay.launch를 새로 띄움 (master 11313, use_sim_time)
       ├ tf_filter         bag /tf에서 실차 AMCL의 map->odom을 뺀다
       ├ trial_distance    bag /odom으로 주행 거리 s를 다시 계산
       ├ distance_trigger  s가 열화 구간에 있을 때만 레벨 적용
       ├ scan_mask -> amcl(/scan_loc) -> quality, confidence
       └ rosbag record ── replay.bag + manifest.json + config 사본
```

| 항목 | 값 |
|---|---|
| 레벨 | L0, L2 |
| 반복 | bag당 3회 |
| 재생 속도 | 1.0배 |
| masking 방식 | `segment` (열화 구간에서만 레벨 적용, 실차와 같다) |
| seed | 42 (반복 사이 바꾸지 않는다) |
| 실행 수 | 6 × 2 × 3 = **36회, 36회 모두 completed** |
| L2 열화 구간 masking 켜짐 비율 | **모두 1** |

재생 전 AMCL 연결 확인(L0 18회): 주행 거리 1 / 5 / 10 m에서 AMCL x 오차 최대 0.141 m(평균 0.044 m),
열화 구간 전체 최대 0.218 m. 허용 ±0.3 m 안이라 L2로 진행했다.

**재생으로 볼 수 있는 것은 masking, Quality, Confidence까지다.** 궤적, d_min, 충돌은 실차만 본다.

## 5.5 원인 분석에서 추가로 한 것 (7절)

판정 후에 한 **탐색적** 분석이다. Phase 5 판정과 동결 파일은 바꾸지 않았다.

- 판정 기준을 분석 **전에** 따로 고정하고 커밋했다(`phase5_cause_analysis.md` 0절)
- `/scan_raw`로 masking과 무관한 기준을 만들었다. 좌우·방향은 양쪽 벽 직선 맞춤,
  앞뒤는 열화 구간 양쪽 기둥을 닻으로 삼은 주행 거리
- 열화를 두 성분으로 쪼개 같은 조건으로 추가 재생했다. 동결된 `scan_mask.yaml`을 고치지 않고
  결과 폴더의 설정 사본을 재생 인자로 넘겼다

| 조건 | 지우는 빔 | 실행 수 |
|---|---|---|
| L2F (front_only) | 각도 367만 | 6 × 3 = 18, 전부 completed, masking 켜짐 1 |
| L2R (random_only) | 무작위 324만 | 6 × 3 = 18, 전부 completed, masking 켜짐 1 |

`scan_mask_node`의 규칙 때문에 L2R의 무작위 성분(324빔)이 L2의 무작위 성분(214빔)보다 **강하다.**
이 비대칭은 "무작위 성분이 영향을 주지 않는다"는 결론 쪽으로 보수적이다.

합쳐서 재생 **72회**(4조건 × 6블록 × 3회)를 분석했다. 기존 L0·L2 결과는 다시 돌리지 않고 재사용했다.
