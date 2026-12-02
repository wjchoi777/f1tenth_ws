# LiDAR Localization Confidence 기반 MPC 속도 조절 — F1TENTH 실차 검증

> **연구는 Phase 5 NO-GO로 종료했다.** Confidence 지표가 제어 실험 전 관문에서 사전 동결 기준을
> 통과하지 못했고, 판정 검증·원인 분석·실현 가능성 검토까지가 최종 범위다.
> 제어 실험(P vs B1)과 pilot은 **하지 않았다.**

| 항목 | 내용 |
|---|---|
| 플랫폼 | F1TENTH (Jetson Nano, Ubuntu 18.04, ROS Melodic, VESC FW 6.2, Hokuyo UST-10LX) |
| 핵심 결과 | Phase 5 **NO-GO** (3조건 모두 불통과). 원인은 주 지표와 코스 기하의 불일치 |
| 엔지니어링 결과 | 선형 MPC(C++14 + OSQP)가 Jetson에서 20 Hz로 돌며 실차 B0 주행 3/3 완주 (**연구 결론과 무관**) |
| 기간 | 2026-10-28 ~ 2026-11-26 |

**먼저 볼 것**

| 무엇 | 어디 |
|---|---|
| **제출용 결과 보고서** | `docs/final/결과보고서_F1x-It.docx` (표지 1쪽 + 본문 7쪽). 초안은 [`docs/final/report_draft.md`](docs/final/report_draft.md) |
| **제출용 발표 자료** | `docs/final/결과발표자료_F1x-It.pptx` (22장, 학교 양식 디자인). 초안은 [`docs/final/presentation_outline.md`](docs/final/presentation_outline.md) |
| **발표 대본·녹화 방법** | [`docs/final/presentation_script.md`](docs/final/presentation_script.md) |
| **사람이 넣을 사진·영상 목록** | [`docs/final/media_slots.md`](docs/final/media_slots.md) |
| **영어 포스터 (A0 세로)** | `docs/final/F1x-It_Poster_EN.pptx` / `.pdf` (1쪽, 841 × 1189 mm) |
| **영어 발표 자료 (페차쿠차)** | `docs/final/F1x-It_Presentation_EN.pptx` (표지 1 + 본문 **20장**, 장당 20초 자동 전환) |
| **영어 대본·영상 녹화 방법** | [`docs/final/presentation_script_EN.md`](docs/final/presentation_script_EN.md), [`docs/final/pechakucha_guide.md`](docs/final/pechakucha_guide.md) |
| **영어 자료에 넣을 사진·영상** | [`docs/final/media_slots_EN.md`](docs/final/media_slots_EN.md) |
| 그림 8종 / 표 8종 | [`docs/final/figures/`](docs/final/figures/), [`docs/final/tables/`](docs/final/tables/) |
| 영어 그림 19종 / 클립 2종 | [`docs/final/figures_en/`](docs/final/figures_en/), [`docs/final/clips/`](docs/final/clips/) |
| Phase 5 판정과 판정 검증 | [`docs/phase5_result_20261120.md`](docs/phase5_result_20261120.md) |
| 원인 분석과 실현 가능성 | [`docs/phase5_cause_analysis.md`](docs/phase5_cause_analysis.md) |
| MPC B0 실차 검증 결과 | [`docs/mpc_b0_result_20261123.md`](docs/mpc_b0_result_20261123.md) |
| 프로젝트 기록(일정·문제 해결·역할) | [`docs/final/project_record.md`](docs/final/project_record.md) |

---

## 1. 폴더 구조

```
f1tenth_ws/
├─ README.md                     이 파일 (제출용 안내)
├─ AGENTS.md (= CLAUDE.md)       프로젝트 규칙·범위·현재 상태
├─ src/conf_speed/               ★ 연구 코드 (ROS 패키지)
│   ├─ scripts/                  Python 2 노드 8개
│   │     scan_mask_node.py      /scan → /scan_raw(원본) + /scan_loc(열화)
│   │     quality_node.py        AMCL 공분산·파티클 → /quality
│   │     confidence_node.py     /quality → /confidence
│   │     trial_distance_node.py /odom → /trial/distance (+ reset 서비스)
│   │     distance_trigger_node.py  주행 거리로 열화 구간에서만 레벨 적용
│   │     d_min_node.py          /scan_raw → /safety/d_min (안전 지표)
│   │     estop_node.py          /scan_raw 전방 구역 → /safety/estop (래치)
│   │     v_ref_node.py          조건별 목표 속도 → /mpc/v_ref
│   ├─ src/mpc/                  ★ C++14 MPC 노드 (mpc_node, mpc_core, ref_path)
│   ├─ src/conf_speed/           순수 계산 모듈 (quality, logic, cause, lateral, phase5 …)
│   ├─ msg/                      Quality, Confidence, DMin, EstopState, MpcDebug
│   ├─ config/                   ★ 숫자는 전부 여기 (23개 yaml). 코드에 상수로 박지 않는다
│   ├─ launch/                   car, car_bringup, mpc, amcl, replay, sim
│   ├─ maps/                     corridor_20261119_204017 (실험 맵)
│   ├─ tools/                    trial 운영·bag 점검·재생·보정·분석 (b0_check.py 등)
│   ├─ analysis/                 phase5.py, phase5_cause.py (판정·원인 분석 실행기)
│   └─ tests/                    C++ 14개 + Python 단위 테스트
├─ jetson/                       ★ 실차 전용 코드와 환경 (jetson/README.md 참고)
│   ├─ src/robo/                 실차 기본 구동 패키지 사본
│   ├─ patches/f1tenth_system/   upstream 패치 2개 (VESC FW 6.x, 조향 클램프)
│   ├─ env/                      OS·ROS·OSQP 버전, 패키지 목록, 11/23 실행 로그, 풀이 시간 측정
│   ├─ tools/odom_diag/          11/20 오도메트리·gain 진단 스크립트 11개 (읽기 전용)
│   ├─ robo_with_git_history.tar.gz  robo 패키지의 git 이력(커밋 9개, 원격 없음)
│   └─ debs/, *.sh               foxglove_bridge arm64 deb와 설치 스크립트
├─ docs/
│   ├─ final/                    ★ 제출물 (보고서·발표·그림·표·기록·영상 가이드)
│   ├─ report/                   절별 보고서 초안 (01~11, A1~A3)
│   ├─ phase5_result_20261120.md / phase5_cause_analysis.md / mpc_b0_result_20261123.md
│   ├─ experiment_design.md, EXPERIMENT_PROTOCOL.md, roadmap.md
│   ├─ mpc_tuning.md, mpc_b0_minimal_check.md, estop.md, osqp_jetson.md, replay.md
│   └─ dev_environment.md        개발·시각화 환경 안내 (옛 README)
├─ scripts/make_submission_zip.sh   제출 zip 만들기 (bags 제외, jetson 포함)
├─ docker/, viz/, foxglove/      개발 컨테이너와 시각화
└─ bags/                         ★ gitignore. 실차 bag과 재생 결과 (저장소에 없다)
```

**bag은 저장소에 없다.** 용량 때문이다. 받는 방법은 5절.

---

## 2. 노드와 토픽 연결

그림: [`docs/final/figures/fig01_system.png`](docs/final/figures/fig01_system.png)

```
/scan (urg_node, 40Hz)
  └ scan_mask_node ──> /scan_raw   열화 없음  (안전망·분석 기준)
                   └─> /scan_loc   열화 적용  (localization 입력)

/scan_loc ──> amcl ──> /amcl_pose, /particlecloud ──> quality_node ──> /quality
                                                            └──> confidence_node ──> /confidence

/odom (vesc_to_odom) ──> trial_distance_node ──> /trial/distance
                                              └─> distance_trigger_node ──> (열화 구간에서만 레벨 적용)

/scan_raw ──> d_min_node ──> /safety/d_min          (안전 지표, 분석용)
         └──> estop_node ──> /safety/estop, /safety/estop_state   (래치, 사람만 해제)

/confidence ──> v_ref_node ──> /mpc/v_ref ──> mpc_node ──> /ackermann_cmd ──> VESC
                                              ▲
                               /safety/estop ─┘  (다른 어떤 계산보다 먼저 속도 0)
```

| 토픽 | 타입 | 뜻 |
|---|---|---|
| `/scan` | `sensor_msgs/LaserScan` | 라이다 원입력 (약 40 Hz, 1081빔) |
| `/scan_raw` | 같음 | masking 없는 원본. **안전 지표와 분석 기준은 항상 이것** |
| `/scan_loc` | 같음 | masking 적용. localization 입력 |
| `/quality` | `conf_speed/Quality` | `sigma_along/cross/xy/yaw`, 파티클 퍼짐, 복도 좌우 위치 |
| `/confidence` | `conf_speed/Confidence` | `min(score_xy, score_yaw)`, 1차 필터 0.3 s |
| `/trial/distance` | `std_msgs/Float64` | 출발점 기준 주행 거리 s (VESC 오도메트리) |
| `/trial/info` | `std_msgs/String` | trial 태그(조건, 레벨, 번호, 시각, 배터리). latch |
| `/safety/d_min` | `conf_speed/DMin` | 270° 최소 거리 (분석용 안전 지표) |
| `/safety/estop` | `std_msgs/Bool` | 전방 비상 정지 (latch). 해제는 `/safety/estop_reset` 서비스 |
| `/mpc/v_ref` | `std_msgs/Float64` | 조건별 목표 속도. **조건 간 차이는 여기 하나뿐** |
| `/mpc/debug` | `conf_speed/MpcDebug` | 한 주기 전부(모드, 오차, 명령, 솔버 상태, 풀이 시간) |
| `/ackermann_cmd` | `ackermann_msgs/AckermannDriveStamped` | 주행 명령 (speed m/s, steering rad) |

**설계상 중요한 세 가지**

1. **열화는 `/scan_loc`에만.** 안전망과 분석 기준은 열화와 무관하다
2. **구간 판정과 정지는 주행 거리로.** masking이 판정 입력을 바꾸는 순환을 피한다
3. **조건(B0/B1/P) 차이는 목표 속도 함수 하나뿐.** 비용·제약은 같다. 그래서 노드를 따로 뗐다

---

## 3. 빌드

### 3.1 실차 (Jetson Nano, ROS Melodic)

```bash
# 저장소를 ~/conf_ws/src/conf_speed 로 링크해서 쓴다
ln -s ~/f1tenth_ws/src/conf_speed ~/conf_ws/src/conf_speed

# OSQP 설치 먼저 (docs/osqp_jetson.md)
cd ~/conf_ws
catkin_make -DCMAKE_BUILD_TYPE=Release -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
source devel/setup.bash
```

- **`catkin_make`만 쓴다** (`catkin build` 금지)
- **`-DCMAKE_BUILD_TYPE=Release`를 빼면** QP 풀이 시간이 몇 배가 되어 측정이 의미를 잃는다
- 실차 기본 구동 패키지(`robo`)와 `f1tenth_system` 패치는 [`jetson/README.md`](jetson/README.md)

### 3.2 노트북 (분석용 Docker 컨테이너)

```bash
docker start f1tenth-melodic
docker exec -it -u ubuntu f1tenth-melodic bash
source /opt/ros/melodic/setup.bash
cd ~/f1tenth_ws && catkin_make && source devel/setup.bash
```

컨테이너·시각화 설정은 [`docs/dev_environment.md`](docs/dev_environment.md).

### 3.3 테스트

```bash
# C++ (MPC 코어) 14개 + Python
cd ~/conf_ws && catkin_make run_tests_conf_speed -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
./devel/lib/conf_speed/test_mpc_core --gtest_filter=SolveTime.*   # Jetson 풀이 시간

# ROS master 없이 도는 순수 계산 테스트
python src/conf_speed/tests/test_quality.py
python src/conf_speed/tests/test_cause.py
python src/conf_speed/tests/test_estop.py
python src/conf_speed/tests/test_trial.py
python src/conf_speed/tests/test_course.py
```

---

## 4. 실행

> **안전.** 실차에서 모터·서보를 움직이는 명령은 사람이 직접 낸다. 바닥 주행은 물리 차단 수단
> (무선 스위치 또는 배터리 분리)을 손에 들고, 사람이 차 옆에서 따라가며 한다.
> bringup은 **하나만** 띄운다(`rosnode list`로 먼저 확인). 자세한 경고는 `docs/dev_environment.md`.

### 4.1 실차 bringup과 trial

```bash
# 하드웨어 + localization + 안전망 (제어기 없음)
roslaunch conf_speed car.launch

# MPC까지 (B0 조건)
roslaunch conf_speed mpc.launch condition:=B0

# trial 시작: 차를 출발 마커(맵 x -1.77)에 놓고
python src/conf_speed/tools/start_trial.py --condition B0 --level L0 --trial 1 --placement "marker ok"

# 출발과 정지는 사람이
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"
rostopic pub -1 /speed_control/enable std_msgs/Bool "data: false"
```

### 4.2 bag 재생 (노트북)

```bash
# 레벨 × 반복 재생 (replay.launch를 매번 새로 띄운다. master 11313, use_sim_time)
python src/conf_speed/tools/replay_bags.py --help

# 재생 결과 분석
python src/conf_speed/tools/analyze_replay.py --help
```

---

## 5. 재현 방법 (결과를 다시 만드는 순서)

**bag이 필요하다.** 저장소에 없으므로 **GitHub Release `bags-20261126`**에서 받아
`bags/` 아래에 푼다(저장소가 private이라 로그인 상태에서만 보인다).

```
bags/20261120/                 실차 기본 bag 6개 (B0/L0, 2026-11-20)
bags/corrected/20261120/       사후 보정 bag 6개 + 구간 경계 + 보정 기록
bags/corrected_replay/         재생 결과 72회 + 판정·원인 분석 산출물
bags/20261123/                 MPC B0 검증 bag 4개 + 현장 메모 + calib
```

```bash
gh release download bags-20261126 -R wjchoi777/f1tenth_ws -D /tmp/bags
mkdir -p bags/corrected
tar xzf /tmp/bags/f1tenth_bags_20261120_raw.tar.gz       -C bags/
tar xzf /tmp/bags/f1tenth_bags_20261120_corrected.tar.gz -C bags/corrected/
tar xzf /tmp/bags/f1tenth_bags_20261123_b0.tar.gz        -C bags/
```

`bags/corrected_replay/`(재생 결과 72회)는 용량 때문에 Release에 넣지 않았다. 원본 bag에서 다시 만든다(5.1절).

### 5.1 Phase 5 판정 (NO-GO)

```bash
# 이미 돌린 결과를 그대로 읽는다
cat bags/corrected_replay/results/phase5.md
python3 -c "import json;print(json.load(open('bags/corrected_replay/results/phase5.json'))['result']['checks'])"

# 처음부터 다시 돌리려면 (36회 재생, 수 시간)
python src/conf_speed/tools/replay_bags.py ...      # --help 참고
python src/conf_speed/analysis/phase5.py ...
```

기준 파일 3개(`phase5_criteria.yaml`, `confidence.yaml`, `scan_mask.yaml`)는 **동결**이고
태그 `phase5-criteria-v1`과 바이트 단위로 같아야 "확정 판정"이 된다.

```bash
git diff phase5-criteria-v1 -- src/conf_speed/config/phase5_criteria.yaml \
    src/conf_speed/config/confidence.yaml src/conf_speed/config/scan_mask.yaml
# 출력이 없어야 한다
```

### 5.2 원인 분석

```bash
cat bags/corrected_replay/cause_analysis/cause_analysis.md
# 다시 돌리려면: python src/conf_speed/analysis/phase5_cause.py ... (추가 재생 36회)
```

### 5.3 MPC B0 검증 (2026-11-23)

```bash
docker exec -u ubuntu f1tenth-melodic bash -lc \
  'source /opt/ros/melodic/setup.bash && cd /home/ubuntu/f1tenth_ws && \
   python src/conf_speed/tools/b0_check.py \
     bags/20261123/trial_201_B0_L0_214408/trial_201_B0_L0.bag \
     bags/20261123/trial_202_B0_L0_215431/trial_202_B0_L0.bag \
     bags/20261123/trial_203_B0_L0_215744/trial_203_B0_L0.bag \
     --out bags/20261123/b0_check_201_203.json'
```

### 5.4 그림과 발표 자료

```bash
python3 docs/final/figures/make_figures.py    # PNG 300dpi + SVG 8종 (bags가 있으면 더 정확)

# 제출물 (학교 양식 파일이 docs/templates/에 있어야 한다. python-pptx, python-docx 필요)
python3 docs/final/make_submission_pptx.py    # 결과발표자료_F1x-It.pptx (22장)
python3 docs/final/make_submission_docx.py    # 결과보고서_F1x-It.docx (표지 1쪽 + 본문 7쪽)

python3 docs/final/make_pptx.py               # (초안) presentation_draft.pptx
```

실차 사진과 발표 영상은 코드로 만들지 않는다. 들어갈 자리는 빈 상자로 두었고 목록은
[`docs/final/media_slots.md`](docs/final/media_slots.md)에 있다.

### 5.5 영어 포스터와 페차쿠차 발표 자료

평가 기준이 바뀌어(영어, 포스터 + 20장 페차쿠차) 따로 만든 한 벌이다. 한국어 제출물과
그림(`docs/final/figures/`)은 그대로 둔다.

```bash
python3 docs/final/figures_en/make_figures_en.py   # 일반인용 영어 그림 19종 (PNG 200dpi)
python3 tools/make_clips.py                        # 19초 애니메이션 클립 2종 (gif, ffmpeg 있으면 mp4도)

python3 docs/final/make_pechakucha_pptx.py         # F1x-It_Presentation_EN.pptx (표지 1 + 본문 20장)
python3 docs/final/make_poster_en.py               # F1x-It_Poster_EN.pptx (A0 세로)
python3 docs/final/make_pechakucha_guide.py        # pechakucha_guide.md + presentation_script_EN.md

# 포스터 PDF (LibreOffice)
soffice --headless --convert-to pdf --outdir docs/final docs/final/F1x-It_Poster_EN.pptx

python3 docs/final/check_en_materials.py           # 20장·20초·대본 길이·A0·클립 길이 검사
```

슬라이드 내용과 영어·한국어 대본은 [`docs/final/en_script.py`](docs/final/en_script.py)
한 곳에만 있다. 대본을 고치면 pptx와 두 md를 다시 만든다. 본문이 **정확히 20장**인지는
`make_pechakucha_pptx.py`가 찍어 준다(초과하면 감점).

실차 bag 재생 화면을 그대로 녹화하고 싶으면
[`tools/record_bag_clip.sh`](tools/record_bag_clip.sh)를 쓴다(ffmpeg 필요).

### 5.6 제출 zip

```bash
bash scripts/make_submission_zip.sh --yes     # docs/final/F1x-It_소스코드.zip
```

bags·제출 문서(pptx/docx)·양식 원본은 빼고, 사진·영상·토큰이 섞이지 않았는지 검사한다.
이 zip을 풀어 README 3.2절대로 컨테이너에서 `catkin_make`가 되고 테스트(C++ 14개, Python 5개)가
통과하는 것을 2026-11-27에 확인했다.

---

## 6. 실험 원칙 (이 저장소를 읽을 때 알아야 할 것)

| 원칙 | 어디에 남아 있나 |
|---|---|
| 실험 숫자(열화 강도, 임계값)는 해당 단계 **전에** 정하고 동결한다 | git 태그 `phase5-criteria-v1`, config 주석 |
| 원하는 결과가 나올 때까지 조건을 조정하지 않는다 | 판정 후 기준 파일 무변경 |
| 결과가 나빠도 그대로 기록한다 | `docs/phase5_result_20261120.md` |
| 숫자는 코드가 아니라 config yaml에 둔다 | `src/conf_speed/config/*.yaml` |
| 위치 참값(GT)은 없다. 대용 기준은 분석·검증에만 쓰고 제어에 넣지 않는다 | `docs/phase5_cause_analysis.md` 0.5절 |
| rosbag·대용량 파일은 커밋하지 않는다 | `.gitignore` |

## 7. 알려진 한계

1. **사후 보정 데이터** — gain 추정 · 출발 전 정지 규칙 위반 · 녹화 시작 위치 추정
2. **위치 참값 없음** — 대용 기준도 같은 라이다·같은 맵을 쓴다. 조건 사이 비교로만 썼다
3. **합성 열화 두 가지, 강도 하나(L2)**
4. **코스 한 곳, 차량 한 대, 속도 상한 0.66 m/s, 블록 6개**
5. **앞바퀴 정렬과 서보 중립값(0.5304)을 고치지 않았다** — B0 횡오차가 한쪽으로 쌓인다
6. **제어 실험(P vs B1)을 하지 않았다** — 원래 질문에는 답하지 않는다

전체 목록은 [`docs/report/10_limitations.md`](docs/report/10_limitations.md).

## 8. 라이선스와 출처

- 우리 코드: `src/conf_speed/`, `docs/`, `jetson/README.md`
- 외부: ROS Melodic(`amcl`, `urg_node`), F1TENTH `f1tenth_system`(패치 2개는
  `jetson/patches/f1tenth_system/`), OSQP 0.6.3. 각 원 저장소의 라이선스를 따른다
- `jetson/src/robo/`와 `jetson/patches/.../uncommitted.diff`에는 **이전 사용자가 남긴 코드**가
  섞여 있다. `jetson/README.md`에 구분해 적었다
