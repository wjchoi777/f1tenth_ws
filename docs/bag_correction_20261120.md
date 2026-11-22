# 2026-11-20 기본 bag 6개 사후 보정

> 상태: 사후 보정. 이 문서의 결과는 **설계대로 기록한 데이터가 아니다.** 아래 3절 한계를 결과와 함께 인용한다.
> 원본 bag과 `trials.csv`의 원래 FAIL은 그대로 둔다. 보정 bag과 재생 결과는 따로 둔다.

## 1. 왜 보정했는가

2026-11-20에 기본 bag 6개를 기록했지만 `check_bags.py`가 6개 모두 FAIL로 판정했고, 실차 AMCL은 6개 모두 맵 밖으로
발산했다. Jetson 진단으로 원인이 둘 나왔다.

1. `car_vesc.yaml`의 `speed_to_erpm_gain`이 2000이었지만 실제 값은 약 7630이다. bag에서도 확인된다
   (`/odom` 속도 == -ERPM / 2000, `tools/correct_odom.py`가 bag마다 다시 확인한다).
   그래서 `/odom` 속도가 약 3.81배 부풀었다. 속도만 부푼 것이 아니라 조향에서 나오는 yaw 변화율
   `v * tan(delta) / wheelbase`도 같은 배수로 부풀어 직선 복도인데 odom yaw가 2.4 rad까지 돌아갔다.
   그래서 속도를 나누는 것으로는 안 되고 궤적을 ERPM과 서보 명령으로 처음부터 다시 적분했다.
2. 녹화를 시작할 때 차가 이미 움직이고 있었다. `replay.yaml`의 `bag_check.min_start_still_s`(1.0초)를 못 지켰고,
   6개 FAIL의 유일한 사유가 이것이다(scan 40Hz, odom 50Hz, 주행 거리는 모두 기준을 넘었다).
   즉 bag 품질 FAIL은 gain 문제가 아니라 **출발 전 정지 규칙 위반**이다.

`trials.csv`의 `initialpose_converged`(6개 모두 True, 위치 오차 0.02~0.03 m)는 믿을 수 없다. 그 값은 실차 AMCL이
자기 추정에 수렴했다는 뜻이고, 당시 출발점 설정이 맵 x 0(옛 값)이었다. 실제 출발 마커는 맵 x -1.77이다.

## 2. 무엇을 다시 계산했는가

`tools/correct_odom.py`가 원본을 그대로 두고 `<이름>_corrected.bag`을 새로 쓴다.

| 다시 계산한 것 | 방법 |
|---|---|
| `/odom` pose, twist | `v = -(ERPM) / 7630`, `delta = (servo - 0.5304) / -1.2135`, `wz = v tan(delta) / 0.33`를 자전거 모델로 적분. odom 원점은 bag 시작에서 단위행렬 |
| `/tf` 의 `odom -> base_link` | 위와 같은 궤적 |
| `/trial/distance`, `_state` | 출발 마커 기준 station = 녹화 전 이동 거리 + 녹화 후 주행 거리 |
| `/initialpose` | 보정한 녹화 시작 위치(맵 좌표). 원본은 옛 출발점(x 0)이었다 |

나머지 토픽은 그대로 복사한다. bag 안의 `/amcl_pose`, `/quality`, `/confidence`는 발산한 실차 AMCL 출력이라
보정 bag에 남아 있어도 **결과로 쓰지 않는다.** `/tf` 의 `map->odom`도 같은 이유로 그대로 두고 재생 때
`tf_filter_node`가 뺀다(설계된 경로 그대로).

### 녹화 시작 위치

bag 시작 시점에서 차는 이미 출발 마커를 지나 있었다. 경로 길이는 gain에 정확히 비례하므로(`∫|v|dt`,
yaw는 길이에 영향이 없다) 원본 `/trial/distance` 첫 값에 2000/7630을 곱해 "녹화 전 이동 거리"를 구했다.

| bag | 원본 s0 (m) | 녹화 전 이동 (m) | 시작 맵 x = -1.77 + 이동 | 맵 정합 x | 차이 (m) |
|---|---|---|---|---|---|
| trial_001 | 8.501 | 2.228 | 0.458 | 0.458 | +0.000 |
| trial_002 | 3.726 | 0.977 | -0.793 | -0.693 | +0.100 |
| trial_003 | 8.050 | 2.110 | 0.340 | 0.290 | -0.050 |
| trial_004 | 3.344 | 0.876 | -0.894 | -0.844 | +0.050 |
| trial_005 | 4.944 | 1.296 | -0.474 | -0.424 | +0.050 |
| trial_006 | 7.686 | 2.015 | 0.245 | 0.195 | -0.050 |

맵 정합(`tools/match_scan_map.py`, `/scan_raw`를 맵 거리장에 맞춤, AMCL과 무관)으로 교차 확인했고
6개 모두 **±0.10 m 안**에서 맞았다. 출발 지점 근처에는 첫째 기둥(맵 x 3.73~4.63)과 남쪽 문이 라이다 범위에
들어와 복도 방향 위치가 관측 가능하기 때문이다.

### 구간 경계

재생 쪽 `trial_distance_node`는 bag 시작에서 s를 0으로 다시 세는데, 그 지점은 이미 출발 마커에서
"녹화 전 이동 거리"만큼 간 곳이다. 그래서 bag마다 구간 경계를 그만큼 당긴 course 사본을 만들어
`replay_bags.py --overrides`로 넘긴다(`replay.launch`의 `course_config` 인자). 열화 구간의 **맵 위 위치는
course.yaml 그대로**이고(맵 x 6.1~12.3), 재생 s 좌표로만 옮긴 것이다. `validate_zones`가 accel이 s=0에서
시작할 것을 요구하므로 경계를 평행 이동하는 대신 accel을 그만큼 짧게 만들었다.

`manifest.json`에 bag별 `zones`와 `course_config`가 남고 `analyze_replay.py`는 그 값을 쓰므로 분석까지
자동으로 이어진다. 맵 끝 쪽(station 22.05 = 정지 구간 끝 이후)은 어느 구간에도 들지 않아 분석에서 빠진다.

## 2.1 gain 교차 확인 (7627 ± 16)

`tools/pillar_gain.py`. 복도가 긴 직선이라 스캔 정합은 복도 방향 정보가 거의 없어서(그래서 열화 구간을
거기에 뒀다) 정합으로 이동 거리를 재면 특징 없는 구간에서 멈춘다. 대신 맵에서 x를 아는 북쪽 기둥
(벽에서 0.4 m 돌출)을 지나는 순간만 `/scan_raw`로 찾고, 기둥 사이 맵 거리와 ERPM 적분 거리를 비교했다.

- 기둥 1→2 맵 거리 9.05 m(줄자 실측 900 cm와 일치, course.yaml 주석)
- 보정 bag의 ERPM 적분 거리: 9.014 ~ 9.065 m
- **gain 추정 7627, 표준편차 16 (CV 0.2%), 범위 7599 ~ 7642.** 보정에 쓴 7630과 0.04% 차이

6개 bag 모두에서 기둥 간격이 station 5.6, 14.7, 23.7, 32.8, 41.9 로 약 9.05 m 등간격으로 나와,
gain이 출발 근처만 맞는 것이 아니라 40 m 구간 전체에서 맞는다는 것을 확인했다.

## 2.2 odom yaw는 믿지 않는다 (서보 중립값 문제)

보정 뒤에도 적분한 odom yaw가 끝에서 0.26~2.22 rad까지 돌아간다. 그런데 맵 정합으로 잰 실제 방향은
전 구간에서 **-0.04 ~ +0.08 rad**로 직선이다. 즉 차는 똑바로 갔다.

원인은 gain이 아니라 조향 중립값이다. 6개 bag 모두 조향 명령이 한쪽으로만 나왔다
(`delta` 평균 +0.002 ~ +0.013 rad, 음수 비율 0~0.9%). `steering_angle_to_servo_offset` 0.5304(2026-11-06 실측)가
이 주행의 실제 중립과 다르거나, 기계적 쏠림을 사람이 한쪽 조향으로 받치며 운전한 것이다. 한쪽으로만 치우친
조향을 48 m 적분하면 2 rad가 쌓인다.

**이 보정에서는 서보 중립값을 고치지 않았다.** 지시받은 그대로(ERPM + 서보 명령, gain 7630, wheelbase 0.33)
적분했고, 그 상태로 AMCL이 열화 구간 끝까지 따라오는지를 먼저 확인했다(4절). 라이다가 복도 벽으로 방향을
잡아 주기 때문에 AMCL은 영향을 받지 않았다. 중립값까지 맞추면 추정 파라미터가 하나 더 늘어나므로 하지 않았다.

실차에서 다시 찍을 때는 `speed_to_erpm_gain`과 함께 **조향 중립값도 다시 재야 한다.**

## 3. 한계 (결과와 함께 반드시 같이 쓴다)

> **사후 보정 데이터: gain은 같은 bag의 맵 정합으로 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치는 추정**

- **gain은 추정값이다.** 기록 당시 설정(2000)이 틀렸고, 실제 값 7630은 같은 bag의 맵 정합(기둥 간격)으로
  되맞춘 것이다. 줄자로 독립 보정한 값이 아니다(roadmap M1 1.2 거리 보정은 아직 1회도 못 했다)
- **출발 전 정지 규칙을 위반했다.** 녹화 시작 때 차가 이미 0.88~2.23 m 움직인 뒤였다.
  `check_bags.py` 기준으로 6개 모두 FAIL이고, 그 FAIL은 취소하지 않았다
- **녹화 시작 위치는 추정값이다.** "출발 마커 x -1.77 + 녹화 전 이동 거리"로 정했고 맵 정합으로 ±0.10 m
  안에서 교차 확인했지만, 측정으로 기록된 값이 아니다
- odom yaw는 조향 중립값 오차로 믿을 수 없다(2.2절). AMCL 추정에는 영향이 없었지만 odom 궤적 자체를 인용하면 안 된다
- `/amcl_pose`, `/quality`, `/confidence`의 **실차 기록분**은 쓰지 않는다. 재생으로 새로 계산한 값만 쓴다
- 이 데이터로 Phase 5를 판정하기로 미리 정했고(결과를 보기 전), `phase5_criteria.yaml`은 동결 상태 그대로 두었다

## 4. 절차와 명령

```bash
# 컨테이너 안. 원본은 bags/20261120, 보정 결과는 bags/corrected/20261120 (둘 다 gitignore)
cd ~/f1tenth_ws && source devel/setup.bash

# 1) 보정 bag + bag별 course 사본 + overrides + 보정 기록
python src/conf_speed/tools/correct_odom.py bags/20261120 --out bags/corrected/20261120

# 2) 교차 확인 (판정과 무관한 점검)
python src/conf_speed/tools/match_scan_map.py bags/20261120 \
    --guess-from-report bags/corrected/20261120/correction_report.json \
    --out bags/corrected/20261120/map_match.json
python src/conf_speed/tools/pillar_gain.py bags/corrected/20261120 \
    --out bags/corrected/20261120/pillar_gain.json

# 3) L0 재생 -> AMCL이 따라오는지 확인 (못 따라오면 여기서 멈춘다)
export ROS_MASTER_URI=http://localhost:11313
python src/conf_speed/tools/replay_bags.py bags/corrected/20261120 \
    --out bags/corrected_replay --overrides bags/corrected/20261120/replay_overrides.yaml \
    --levels L0 --repeats 3
python src/conf_speed/tools/check_amcl_track.py bags/corrected_replay

# 4) L0 + L2 재생, 분석, 판정
python src/conf_speed/tools/replay_bags.py bags/corrected/20261120 \
    --out bags/corrected_replay --overrides bags/corrected/20261120/replay_overrides.yaml
python src/conf_speed/tools/analyze_replay.py bags/corrected_replay \
    --note "사후 보정 데이터: gain은 같은 bag의 맵 정합으로 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치는 추정"
python src/conf_speed/analysis/phase5.py bags/corrected_replay/results/metrics.csv \
    --note "사후 보정 데이터: gain은 같은 bag의 맵 정합으로 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치는 추정"
```

## 5. 새로 생긴 도구

| 파일 | 역할 |
|---|---|
| `tools/correct_odom.py` | ERPM·서보로 `/odom`, TF, `/trial/distance`, `/initialpose` 재계산. bag별 course 사본과 overrides 생성 |
| `tools/match_scan_map.py` | `/scan_raw`를 맵에 맞춰 위치·방향 독립 추정(scipy 없이 EDT 직접 계산). 점검 전용 |
| `tools/pillar_gain.py` | 기둥 간격으로 `speed_to_erpm_gain` 교차 확인 |
| `tools/check_amcl_track.py` | 재생 L0에서 AMCL이 주행 거리를 따라오는지(1, 5, 10 m ±0.3 m, 열화 구간 끝까지) |
| `tools/replay_bags.py` `--overrides` | bag별 `course_config`와 AMCL 시작 위치. 없으면 예전과 동일하게 동작한다 |
| `analyze_replay.py` / `phase5.py` `--note` | 요약·그림·판정 문서에 데이터 출처 한계 한 줄을 넣는다. 판정 계산에는 영향이 없다 |

## 6. 결과

4절 3단계 AMCL 확인과 Phase 5 판정 결과는 `bags/corrected_replay/results/`
(`summary.md`, `metrics.csv`, `phase5.md`, `plots/`)에 남는다. 요약은 [phase5_result_20261120.md](phase5_result_20261120.md).
