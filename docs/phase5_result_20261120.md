# Phase 5 판정 결과 (2026-11-20 기본 bag, 사후 보정)

> **사후 보정 데이터: gain은 같은 bag의 맵 정합으로 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치는 추정**
>
> 보정 절차와 교차 확인은 [bag_correction_20261120.md](bag_correction_20261120.md)에 있다.
> 이 판정은 데이터를 보기 전에 "결과와 상관없이 공식으로 받아들인다"고 정해 두고 돌린 것이다.

## 판정: **NO-GO**

기준: `config/phase5_criteria.yaml` (FROZEN, 태그 `phase5-criteria-v1`과 3개 파일 모두 일치 →
"임시"가 아닌 **확정 판정**). 결과를 본 뒤 기준을 바꾸지 않았다.

| 조건 | 기준 | 결과 | 통과 |
|---|---|---|---|
| 1. 방향 일치 | 6 / 6 블록에서 L2가 L0보다 나쁨 | **2 / 6** | ✗ |
| 2. primary CI | `sigma_along` 차이의 HL CI가 0을 제외 | HL **-0.0092**, CI [-0.0244, +0.0040] (0 포함) | ✗ |
| 3. dynamic range | ΔConfidence HL >= **0.1** | HL **-0.032** | ✗ |

세 조건 모두 불통과다. primary(`sigma_along`)는 방향이 오히려 **반대**다. L2가 L0보다 나빠진 블록이
2개뿐이고, 나머지 4개는 L2에서 공분산이 더 **작게**(= 더 자신 있게) 나왔다.

## 재생 실행

- 블록 6개(bag 1개 = 블록 1개) × 레벨 L0/L2 × 반복 3회 = **36회, 36회 모두 completed**
- L2 실행의 열화 구간 masking 켜짐 비율 **모두 1** → 거리 트리거와 bag별 보정 구간 경계가 의도대로 동작했다
- 재생 전 AMCL 연결 확인(L0 18회): 주행 거리 1 / 5 / 10 m에서 AMCL x 오차 최대 **0.141 m**(평균 0.044 m),
  열화 구간 전체 최대 **0.218 m**. 허용 ±0.3 m 안이라 L2로 진행했다

## primary: sigma_along (열화 구간 평균, 클수록 나쁨)

| 블록 | L0 | L2 | 차이(나빠지는 쪽 +) |
|---|---|---|---|
| trial_001 | 0.0755 | 0.0587 | **-0.0168** |
| trial_002 | 0.1075 | 0.0832 | **-0.0244** |
| trial_003 | 0.0775 | 0.0809 | +0.0034 |
| trial_004 | 0.0810 | 0.0721 | **-0.0090** |
| trial_005 | 0.0788 | 0.0828 | +0.0040 |
| trial_006 | 0.0866 | 0.0773 | **-0.0093** |

반복 간 변동(중앙값) 0.0137로, 블록별 L0-L2 차이(최대 0.024)와 같은 크기다. 즉 **신호가 재생 반복
잡음에 묻힌다.**

## dynamic range: Confidence (열화 구간 평균, 작을수록 나쁨)

HL -0.032, CI [-0.094, +0.017]. 6개 중 4개에서 L2의 Confidence가 **더 높았다**.
`confidence.yaml`은 Confidence를 `sigma_xy`와 `sigma_yaw`로 만드는데 `sigma_xy`가 `sigma_along`에
지배되므로(복도 방향 성분이 가로 성분의 2~3배), primary가 반대로 움직인 것이 그대로 따라왔다.

## 왜 이렇게 나왔는가 (탐색적 해석)

보조 신호에서 일관된 패턴이 나왔다. **판정에 쓰지 않으며**(`secondary`, 기준 파일에 탐색적이라고 적혀 있다)
결과를 보고 primary를 바꾸지 않는다. 다음 데이터를 설계할 때 쓸 관찰이다.

| 보조 신호 | HL | CI | 방향 일치 |
|---|---|---|---|
| `sigma_cross` | **+0.0097** | [+0.0056, +0.0118] | **6 / 6** |
| `sigma_yaw` | **+0.0072** | [+0.0046, +0.0091] | **6 / 6** |
| `sigma_xy` | -0.0090 | [-0.0241, +0.0044] | 2 / 6 |
| `e_lat_abs` | -0.0157 | [-0.0348, +0.0116] | 1 / 6 |

`sigma_cross`(복도 **가로** 방향)와 `sigma_yaw`는 6블록 모두 L2에서 나빠졌고 CI가 0을 제외하며
반복 변동도 작다(각각 0.0012, 0.0004). **L2 masking은 localization을 실제로, 일관되게 열화시킨다.
다만 복도 방향(`sigma_along`)이 아니라 가로·방향 성분에서 그렇다.**

해석(가설이다, 이 데이터로 검증하지 않았다):

- L2는 라이다 정면 ±0.8 rad를 버리고 30%를 무작위로 떨군다(`scan_mask.yaml`). 직선 복도에서 정면 빔은
  멀리 있는 벽을 얕은 각도로 맞는다. 이 빔이 복도 방향 정보를 주는 거의 유일한 통로이고, 동시에
  파티클을 앞뒤로 흔드는 원인이기도 하다
- 이 빔을 없애면 복도 방향 우도가 평평해져 파티클이 앞뒤로 밀리지 않는다. `amcl.yaml`은
  `recovery_alpha_slow/fast`를 0으로 꺼 두었고 `resample_interval: 1`이라, 정보가 줄면 파티클 다양성이
  오히려 **줄어** 공분산이 작아질 수 있다. 즉 `sigma_along` 감소는 "좋아진 것"이 아니라
  **과신(over-confidence)** 쪽 인공물로 보인다
- 반대로 측면 빔은 남아 있지만 30% 무작위 드롭으로 수가 줄어 가로·yaw 추정은 정직하게 나빠진다

즉 이 열화 패턴과 이 AMCL 설정에서 **AMCL 공분산의 복도 방향 성분은 열화 지표로 신뢰할 수 없다.**
정보를 빼앗았는데 값이 작아질 수 있기 때문이다. 핵심 주장("Confidence가 통제된 열화에 일관되게
반응한다")은 이 데이터에서 **성립하지 않는다.**

## 이 결과의 한계

- 위 3개 한계(gain 추정, 출발 전 정지 위반, 시작 위치 추정)를 반드시 같이 인용한다
- 블록 6개는 동결된 기준이 요구하는 최소치다. 정확 CI의 실제 신뢰수준은 96.9%다
- 재생으로 볼 수 있는 것은 masking, Quality, Confidence까지다. 궤적·d_min·충돌은 실차만 본다
- odom yaw는 조향 중립값 오차로 믿을 수 없다. AMCL 추정에는 영향이 없었지만(위 AMCL 확인) odom 궤적
  자체를 인용하면 안 된다
- `sigma_cross`·`sigma_yaw` 결과는 **탐색적**이다. 이 데이터로 primary를 바꾸면 선택 편향이 생긴다.
  쓰려면 기준을 새 태그로 다시 동결하고 **새 데이터**로 확인해야 한다

## 산출물

```
bags/corrected_replay/results/
  summary.md        블록 × 레벨 열화 구간 중앙값, masking 켜짐 비율, 실행 36개 목록
  metrics.csv       실행 × 구간 × 후보별 n, median, mean, p95, max
  phase5.md         판정과 조건별 근거, primary·dynamic range·보조 신호 표
  phase5.json       같은 내용 기계 판독용(기준 전문 포함)
  plots/*.png       블록별 s에 따른 sigma_along / cross / xy / Confidence / e_lat (L0 파랑, L2 빨강)
bags/corrected_replay/amcl_track_L0.json   AMCL 연결 확인 결과
bags/corrected/20261120/
  *_corrected.bag            보정 bag 6개
  *_corrected_course.yaml    bag별 구간 경계
  replay_overrides.yaml      재생 설정
  correction_report.json     보정 기록(gain, 녹화 전 이동 거리, 시작 위치)
  map_match.json             맵 정합 교차 확인
  pillar_gain.json           기둥 간격 gain 교차 확인
```

`bags/`는 gitignore다. 원본 bag과 `trials.csv`의 원래 FAIL 기록은 건드리지 않았다.

## 다음

`docs/roadmap.md` 2.5와 CLAUDE.md 범위에 따라 **NO-GO면 Quality 신호 분석을 결과로 보고하고 종료한다.**
MPC·P·B1·pilot으로 넘어가지 않는다. 이 문서와 `summary.md`, `phase5.md`, 그래프가 그 보고 내용이다.

다시 데이터를 찍게 된다면(별도 결정 사항) 먼저 고쳐야 할 것:

1. `speed_to_erpm_gain`을 줄자 거리 보정으로 실측(roadmap M1 1.2). 현재 7630은 맵 정합 추정값이다
2. **조향 중립값 `steering_angle_to_servo_offset` 재측정.** 6개 bag 모두 조향 명령이 한쪽으로만 나왔다
3. 출발 전 1초 이상 정지를 지킨다. 6개 FAIL의 유일한 사유였다
4. Quality primary 선택을 다시 본다. 이번 데이터는 `sigma_cross`·`sigma_yaw`가 이 열화 패턴에 반응한다고
   시사하지만, 그 선택은 **새 데이터로** 확인해야 한다
