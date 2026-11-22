# M2: Quality 추출과 rosbag 재생 분석

> 상태: 코드 완료, **실차 bag으로는 아직 한 번도 돌리지 않았다.** 합성 bag으로 도구가 끝까지 도는 것만 확인했다(아래 6절).
> 설계 근거: [experiment_design.md](experiment_design.md) 6.4~6.6절, 7절. 순서: [roadmap.md](roadmap.md) M2.

## 1. 무엇을 하는가

M1 1.3에서 기록한 저속 직선 L0 bag(블록)을 노트북에서 다시 재생한다. 재생할 때마다 masking 레벨(L0/L2)을 바꾸고
AMCL을 새로 돌린 뒤 열화 구간의 Quality가 L2에서 일관되게 나빠지는지 본다. 차는 움직이지 않는다.

```
입력 bag (/scan_raw 또는 /scan, /odom, /tf, /tf_static)
  └ replay_bags.py ── 레벨 × 반복마다 replay.launch를 새로 띄움 (master 11313, use_sim_time)
       ├ tf_filter         bag /tf에서 실차 AMCL의 map->odom을 뺀다
       ├ trial_distance    bag /odom으로 주행 거리 s를 다시 계산
       ├ distance_trigger  s가 열화 구간에 있을 때만 L2 (segment 모드)
       ├ scan_mask → amcl(/scan_loc) → quality, confidence
       └ rosbag record → <out>/<블록>/<레벨>_r<반복>/replay.bag + manifest.json + config 사본
  └ analyze_replay.py ── 구간별 통계 metrics.csv, summary.md, (matplotlib 있으면) plots/
       └ wall_offset.py  /scan_raw 벽 맞춤 측면 오프셋 → e_lat = AMCL 좌우 - 벽 맞춤 좌우
  └ analysis/phase5.py ── config/phase5_criteria.yaml 기준으로 판정 (동결 태그 전에는 "임시")
```

## 2. 새로 생긴 것

| 파일 | 역할 |
|---|---|
| `msg/Quality.msg`, `scripts/quality_node.py`, `config/quality.yaml` | Quality 후보: sigma_xy, sigma_yaw, 복도 축 sigma_along/sigma_cross, 파티클 퍼짐, AMCL 좌우 위치. car.launch에도 들어가 실차 trial bag에 `/quality`로 남는다 |
| `scripts/distance_trigger_node.py`, `config/distance_trigger.yaml` | 주행 거리로 열화 구간에서만 레벨 적용, trial당 한 번. 재생과 실차(car.launch `mask_mode:=segment`)가 같은 노드를 쓴다 |
| `scripts/tf_filter_node.py` | 재생 때 bag의 map->odom 제거 |
| `launch/replay.launch`, `config/replay.yaml` | 재생 노드 묶음과 재생 계획(레벨, 반복, 토픽) |
| `tools/replay_bags.py` | 반복 재생 실행기 |
| `tools/wall_offset.py`, `config/lateral.yaml`, `src/conf_speed/lateral.py` | `/scan_raw` 벽 맞춤 측면 오프셋(분석 전용, **선택 보조 분석**. 판정에 쓰지 않는다) |
| `tools/analyze_replay.py` | 구간별 Quality, Confidence, e_lat 통계와 그림 |
| `analysis/phase5.py`, `config/phase5_criteria.yaml`, `src/conf_speed/phase5.py` | Phase 5: 재생별 열화 구간 평균 → 블록별 L0/L2 차이, 방향 일치 수, Hodges-Lehmann 추정과 정확 CI, dynamic range |
| `tests/test_quality.py` | 위 순수 함수 단위 테스트 22개 |
| `tools/check_bags.py` (`replay.yaml` bag_check) | 기본 bag 형식 점검(현장용) |
| `tests/make_synthetic_bag.py` | 도구 연결 점검용 합성 bag(결과로 쓰지 않음) |

`amcl.launch`에 시작 위치 인자(`set_initial` 등)를 추가했다. 기본값은 그대로라 car.launch 동작은 바뀌지 않는다.
`start_trial.py`는 `mask_mode:=segment`일 때 scan_mask 레벨 대신 distance_trigger의 active 레벨을 확인한다.

## 3. 입력 bag 조건

- 필수 토픽: `/scan_raw`(start_trial.py trial bag) 또는 `/scan`(직접 `rosbag record`), `/odom`, `/tf`
- `/tf_static`(base_link->laser)이 없으면 config(car_bringup.yaml) 값으로 대신 낸다(manifest `has_tf_static`에 남는다)
- bag 처음에 차가 출발점에 서 있어야 한다. 주행 거리는 bag 시작을 0으로 다시 계산하고, AMCL 시작 위치는 course.yaml `start_pose`다
- 문 상태를 매핑 때와 같게 둔다. 블록마다 시각, 배터리 전압, 문 상태를 따로 적어 둔다

기본 bag은 roadmap M1 1.3대로 `start_trial.py`로 남기는 것이 기본이다. 직접 기록할 때(차를 사람이 조이스틱으로 저속 운전):

```bash
mkdir -p ~/bags && rosbag record -O ~/bags/base_$(date +%Y%m%d_%H%M%S) \
  /scan /tf /tf_static /odom /sensors/core /ackermann_cmd /commands/motor/speed /commands/servo/position
```

## 3.1 기본 bag 6개 찍는 날 절차 (M1 1.3)

**Jetson (복도 현장)**

1. Jetson 저장소를 이 브랜치로 맞추고 빌드한다. car.launch에 `quality` 노드가 추가돼 trial bag에 `/quality`도 남는다
   (구독만 하는 노드라 모터·서보와 무관하다).
   ```bash
   cd ~/f1tenth_ws && git fetch && git checkout feature/m2-quality && git pull
   cd ~/conf_ws && catkin_make && source devel/setup.bash
   ```
2. 평소대로 `car.launch`를 띄우고 `start_trial.py`로 bag을 남긴다(조이스틱 저속 직선, 매번 출발 마커에 재배치).
   **출발 전 1초 이상 정지**, **열화 구간 끝(주행 거리 14.07 m)을 반드시 지나고**, 가능하면 회복 구간 끝(17.57 m)까지 간다(2026-11-20 출발점 x -1.77 기준).
3. bag 하나 찍을 때마다 바로 점검한다. FAIL이면 그 bag은 지우지 말고 이유를 메모한 뒤 한 번 더 찍는다.
   ```bash
   python ~/f1tenth_ws/src/conf_speed/tools/check_bags.py ~/conf_speed_trials
   ```
   보는 것: 필수 토픽, scan·odom 주기, 출발 전 정지 시간, 최대 주행 거리, 오도메트리 점프. Quality 값은 보지 않는다
   (값을 보고 bag을 고르면 선택 편향이 생긴다).
4. 블록마다 시각, 배터리 전압, 문 상태를 메모한다(trials.csv와 manifest에 일부가 남는다).

**노트북**

```bash
# 컨테이너가 보는 폴더는 ~/f1tenth_ws다(Desktop 사본이 아님). bag은 그 안 bags/에 둔다(*.bag은 gitignore).
mkdir -p ~/f1tenth_ws/bags
scp -r <jetson>:~/conf_speed_trials ~/f1tenth_ws/bags/
cd ~/f1tenth_ws && git fetch && git checkout feature/m2-quality && git pull
```

## 4. 실행 (노트북 컨테이너)

```bash
docker exec -it -u ubuntu f1tenth-melodic bash
cd ~/f1tenth_ws && catkin_make && source devel/setup.bash
cd src/conf_speed

# 0) bag 점검(현장에서 했어도 복사 후 한 번 더)
python tools/check_bags.py ~/f1tenth_ws/bags
# 1) 명령만 미리 보기
python tools/replay_bags.py ~/f1tenth_ws/bags --out ~/conf_speed_replay --dry-run
# 2) 실행. 실차 master(11311)와 다른 포트에서만 돈다.
export ROS_MASTER_URI=http://localhost:11313
python tools/replay_bags.py ~/f1tenth_ws/bags --out ~/conf_speed_replay
# 3) 분석과 판정
python tools/analyze_replay.py ~/conf_speed_replay
python analysis/phase5.py ~/conf_speed_replay/results/metrics.csv
```

- 기본 계획은 bag마다 L0, L2 × 3회다. 6블록이면 36회, bag 길이가 20초면 약 30분 걸린다.
- 이미 manifest가 있는 실행은 건너뛴다. 중간에 끊겨도 같은 명령으로 이어서 돌린다.
- 실패한 실행도 manifest에 `outcome`과 `error`가 남고 요약 표에 나온다. 지우지 않는다.
- 그림은 matplotlib가 있어야 나온다. 그림 각주의 한국어에는 `fonts-nanum`이 필요하다(없으면 두부로 나온다).
  Dockerfile에 `python-matplotlib`, `python-scipy`, `fonts-nanum`을 넣어 뒀다.
  컨테이너를 새로 만들어 없어졌다면(이미지의 ROS apt 키가 만료돼 일반 `apt-get update`가 실패한다):
  `sudo apt-get update -o Dir::Etc::sourceparts=- && sudo apt-get install -y python-matplotlib fonts-nanum`.
  없으면 그림만 건너뛴다.
- 실제 소요(리허설): bag 2개(20~25초) × L0/L2 × 2회 = 8회에 4분 40초. bag 6개 × 3회 = 36회면 약 20~25분.

## 5. 결과 읽기

- `summary.md`: 블록 × 레벨마다 열화 구간 중앙값(반복 간 중앙값, [최소~최대])
  - `masking 켜짐`: L2 실행에서 열화 구간 샘플 중 masking이 켜져 있던 비율. 1이 아니면 트리거나 주행 거리 설정이 잘못된 것이다
  - `e_lat_abs`: |AMCL 좌우 - 벽 맞춤 좌우|. 선택 보조 분석이다. 대용 기준이며 같은 라이다에서 나온다(experiment_design 6.4절 한계)
  - `sigma_along`이 primary(AMCL 공분산의 복도 방향 성분, AGENTS.md). particle spread(`spread_*`)는 metrics.csv에 기록만 한다
- `metrics.csv`: 실행 × 구간(accel, entry, degradation, recovery, stop, moving) × 후보마다 n, median, mean, p95, max
- `phase5.md`: 판정, 조건별 근거, primary와 dynamic range 블록 표, 보조 신호(탐색적).
  기준 파일이 FROZEN이고 동결 태그 시점과 같지 않으면 제목에 "임시"가 붙는다
- 6블록 정확 CI는 가능한 신뢰수준이 띄엄띄엄이라 95%를 요구하면 실제 96.9%([최소, 최대] Walsh 평균)로 나온다

## 6. 검증 기록 (2026-11-19~20, 노트북 컨테이너)

- `catkin_make` 통과, Python 2 단위 테스트 57개(test_quality 22 + 기존 35) 통과
- 합성 bag(맵 corridor_20261119_204017 레이 캐스팅, 1 m/s, 열화 구간 6.1~12.3 m)으로 L0/L2 × 2회 재생: 4회 모두 completed,
  tf_filter가 bag의 map->odom을 뺐고(실행당 122개), L2 실행의 열화 구간 masking 켜짐 비율 1,
  벽 맞춤 646/1012 scan 성공, analyze_replay와 Phase 5 분석이 끝까지 돌았다(1블록이라 판정은 UNDETERMINED)
- 처음 실행에서 찾은 문제 2개를 고쳤다: use_sim_time에서 /clock 전에는 map_server가 /map을 내지 않음(재생 전 bag 시작 시각을 /clock으로 잠깐 냄),
  latch 없이 기록된 /tf_static은 재생 때 AMCL이 놓침(실차 static TF 발행자는 latch라 실차 bag은 해당 없음, 합성 bag을 latch로 기록)
- 2026-11-20 리허설: 합성 bag 3개(정상, lz4 압축 정상, 9 m에서 멈춘 짧은 bag)로 check_bags가 2 OK / 1 FAIL(열화 구간 끝 미통과)을 냈다.
  정상 2개를 L0/L2 × 2회 재생해 8회 모두 completed, 블록별 그림 생성, Phase 5 분석 동작(2블록이라 UNDETERMINED)
- 합성 bag의 Quality 숫자는 실제 라이다·오도메트리와 다르므로 어디에도 결과로 쓰지 않는다

## 7. 실차 bag이 생긴 뒤 할 일 (팀 결정 포함)

1. AMCL 확인(roadmap 2.1): `amcl.yaml`의 `odom_alpha*`는 시뮬 오도메트리 오차 모델에서 정한 값이다.
   기본 bag 하나를 L0로 재생해 AMCL이 코스 끝까지 따라오는지 보고, M1 1.2 거리 보정 결과로 alpha를 다시 볼지 팀이 정한다. 바꾸면 **Phase 5 재생을 돌리기 전에** 바꾸고 이유를 커밋에 남긴다
2. (선택) e_lat를 쓸 경우 `lateral.yaml`의 특징 위치와 허용치를 실차 bag 하나로 점검한다(벽 맞춤 성공률, 폭). Quality 결과와 무관한 측정 점검이다
3. **`phase5_criteria.yaml` 동결**(roadmap 2.3): 2026-11-20 FROZEN 커밋(`chore/phase5-freeze`). primary sigma_along(구간 평균),
   방향 일치 6/6, CI 95%(6블록 정확 CI는 실제 96.9%), dynamic range ΔConfidence >= 0.1(근거는 파일 주석).
   `confidence.yaml`, `scan_mask.yaml`도 같은 태그 `phase5-criteria-v1`로 묶었다. 분석하는 저장소에서 `git fetch --tags`를 해야
   analysis/phase5.py가 태그와 비교해 확정 판정을 낸다
4. bag 6개 재생(roadmap 2.4)과 판정(roadmap 2.5). NO-GO면 Quality 분석을 결과로 보고하고 종료한다

## 8. 2026-11-20 기본 bag은 사후 보정해서 썼다

그날 찍은 bag 6개는 `speed_to_erpm_gain` 설정이 틀려(2000, 실제 약 7630) 오도메트리가 약 3.81배 부풀었고
`check_bags.py`가 6개 모두 FAIL(출발 전 정지 규칙 위반)을 냈다. 원본을 그대로 두고 오도메트리를 다시 계산한
보정 bag으로 재생했다. 절차, 교차 확인, 한계는 [bag_correction_20261120.md](bag_correction_20261120.md)에 있다.

보정 bag은 bag마다 시작 위치와 구간 경계가 다르므로 `replay_bags.py --overrides`로 넘긴다. 일반 bag에는
`--overrides`를 쓰지 않으며 그때 동작은 위 4절과 같다.
