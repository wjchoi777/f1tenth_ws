> 범위가 축소됨(2026-11-19). 현재 범위와 순서는 [docs/roadmap.md](roadmap.md)가 우선.

# GitHub 작업 계획 (노트북 gh 실행용)

> 승인됨(2026-11-13). 저장소 `wjchoi777/f1tenth_ws`. 이 파일을 노트북 Claude Code에 그대로 넘겨 실행한다.
> Jetson은 `feature/corridor-design` 브랜치 push만 했다. PR, 라벨, 마일스톤, Issue, Project는 노트북 `gh`로 만든다.
> 기준 자료: [roadmap.md](roadmap.md), [experiment_design.md](experiment_design.md)

## 0. 실행 순서

1. 준비
   - `gh auth status`로 로그인 확인. Project를 만들려면 `project` scope가 필요하다: `gh auth refresh -s project`
   - `git fetch origin && git switch feature/corridor-design && git pull --ff-only`
2. 라벨 6개 만들기 (1절)
3. 마일스톤 4개 만들기 (2절)
4. Issue 32개 만들기 (4절). 완료 Issue 8개는 만든 직후 닫는다(`gh issue close <번호> --reason completed`)
5. Project "F1TENTH Confidence MPC" 만들고 Issue 32개 추가, Status 지정 (5절)
6. README 맨 위 블록 추가(6절, Project 링크 포함) → `feature/corridor-design`에 커밋 → push
7. PR 만들기: `feature/corridor-design` → `main` (3절)
8. 결과 링크 정리: PR, 마일스톤 4개, Project

규칙: 이 파일에 없는 것은 만들지 않는다. 이미 같은 이름의 라벨·마일스톤·Issue가 있으면 새로 만들지 말고 알린다.

## 1. 라벨

| 이름 | 색 | 설명 |
|---|---|---|
| hardware | `B60205` | 실차, 센서, 드라이버, 매핑, 안전 |
| localization | `1D76DB` | AMCL, Quality, masking, rosbag 재생 |
| control | `5319E7` | 경로 추종, MPC, 정지, 속도 규칙 |
| experiment | `0E8A16` | trial, 기준 동결, GO/NO-GO, pilot |
| analysis | `FBCA04` | 분석 도구, 결과 정리 |
| docs | `C5DEF5` | 문서, 환경, 보고서 |

```bash
gh label create hardware --color B60205 --description "실차, 센서, 드라이버, 매핑, 안전" -R wjchoi777/f1tenth_ws
```
(나머지 다섯 개도 같은 형식)

## 2. 마일스톤

| 제목 | 마감일 | 설명 |
|---|---|---|
| M1 실차 준비 | 2026-11-30 | 재매핑, bringup, 안전 확인, 속도 보정, 기본 rosbag |
| M2 Quality 검증 | 2026-12-16 | AMCL + Quality 추출, rosbag L0/L2 비교, Phase 5 GO/NO-GO |
| M3 MPC와 Confidence 제어 | 2027-01-06 | MPC B0, P(Confidence → MPC 목표 속도), B1 보정 |
| M4 pilot과 보고 | 2027-01-16 | pilot(L2, P vs B1 (+B0)), 분석, 보고서 |

```bash
gh api repos/wjchoi777/f1tenth_ws/milestones -f title="M1 실차 준비" -f due_on="2026-11-30T23:59:59Z" -f description="재매핑, bringup, 안전 확인, 속도 보정, 기본 rosbag"
```

완료 Issue 8개에는 마일스톤을 붙이지 않는다(최소 완료선 이전 작업).

## 3. PR

- 제목: `feat: corridor straight trial course, real-car bringup and minimum-scope plan`
- head `feature/corridor-design`, base `main` (다른 브랜치와 의존 관계 없음. docs/agents-md, feature/scan-mask는 이미 main에 포함)
- 본문:

```markdown
## 변경 내용
- 실험 공간을 루프에서 복도 직선 편도 trial로 변경. 개발과 검증은 실차와 rosbag으로만(시뮬레이션 미사용)
- 실차 bringup: `car.launch`가 `car_bringup.launch`(VESC 드라이버, ackermann 변환, vesc_to_odom, urg_node, base_link→laser TF)를 포함
- trial 운영: 주행 거리 노드(`/trial/distance`, `/trial/reset_distance`), `set_initial_pose.py`, `start_trial.py`(manifest, `/trial/info`, rosbag, trials.csv)
- 코스: 맵 `track_20261113_160423` 분석(복도 방향·폭·특징, L자 제외), `course.yaml` 직선 배치(straight_mapped / straight_remapped), `make_course_path.py`(경로 CSV, 곡률·여유 검사)
- 실측 반영: wheelbase 0.33 m, 차 폭 0.27 m, 라이다 x 0.24 m
- 문서: AGENTS.md(최소 완료선, MPC 방침), `docs/experiment_design.md`, `docs/roadmap.md`, `docs/osqp_jetson.md`, `docs/github_plan.md`, README 상단 요약
- S자 코스는 범위 제외. 설정은 course.yaml에 비활성으로 남기고 내용은 experiment_design.md 10절(향후 과제)

## 검증 결과
- 단위 테스트(ROS master 불필요): `tests/test_logic.py`, `tests/test_trial.py`, `tests/test_course.py` 모두 통과
- Python 2 컴파일 확인, conf_ws `catkin_make` 통과
- `roslaunch --dump-params conf_speed car.launch`: VESC 변환값, 드라이버 한계(속도 ±5000 ERPM, 서보 0.27~0.80), urg_node, laser TF, trial_distance 파라미터가 의도대로 들어감
- `make_course_path.py`: 직선(지금 맵) 벽 최소 여유 0.893 m(차 폭 포함). 서쪽은 미지 구간이라 재매핑 후 재확인
- 확인하지 않은 것: 실차에서 car.launch 기동(바퀴 띄운 상태 확인은 M1-1.2)

## 남은 과제
`docs/roadmap.md` 참고. M1 실차 준비 → M2 Quality 검증(Phase 5 GO/NO-GO) → M3 MPC와 Confidence 제어 → M4 pilot과 보고.
현재 제어기 경로는 닫힌 루프 전용이라 직선 편도 주행은 M3-3.1 이후 가능.
```

```bash
gh pr create -R wjchoi777/f1tenth_ws --base main --head feature/corridor-design --title "..." --body-file <위 본문 파일>
```

## 4. Issue 32개

형식: 제목 / 라벨 / 마일스톤 / 상태 / 본문. 본문은 그대로 쓴다.

### 4.1 완료(만들고 바로 닫음, Project Status Done) 8개

**[완료] 개발 환경 구축** / docs / 없음 / closed
```markdown
Melodic Docker 컨테이너(f1tenth-melodic), catkin_make, Lichtblick + foxglove_bridge 시각화 구성.
완료 근거: README 15절 검증 기록, main 브랜치.
```

**[완료] 팀원 초대** / docs / 없음 / closed
```markdown
GitHub 저장소 wjchoi777/f1tenth_ws collaborator 초대 완료. docs/roadmap.md "끝난 작업"에 기록.
```

**[완료] 실차 하드웨어 점검** / hardware / 없음 / closed
```markdown
Jetson Nano 실차 점검(2026-11-06).
- VESC: 입력 11.4 V, fault 0, 펌웨어 6.2 통신
- 서보: 범위 0.27~0.80, 중앙 0.53(0.82부터 서보 소리)
- 모터: 1000 ERPM 멈칫, 2000 ERPM부터 부드러움(센서리스 저속 한계)
- 조이스틱 Logitech F710(X 모드), 라이다 UST-10LX 링크와 ping
```

**[완료] VESC 드라이버 FW 6.x 파싱 패치와 조향 제한** / hardware / 없음 / closed
```markdown
Jetson `~/catkin_ws/src/f1tenth_system` 브랜치 `inharobo-fw6`(이 저장소 밖).
- c3ad71e: COMM_GET_VALUES를 FW 6.x 위치로 파싱(v_in, fault_code, tachometer 등). 원시 패킷 값과 일치 확인
- 0c01e43: ackermann_to_vesc 조향 ±0.21 rad 안전망
```

**[완료] scan 분리와 M2 masking** / localization / 없음 / closed
```markdown
`/scan` → `/scan_raw`(원본, d_min용), `/scan_loc`(masking, localization용). L0/L1/L2 프리셋, seed 재현성, 실행 중 레벨 변경, `/scan_mask/state`.
완료 근거: main(feature/scan-mask 병합), README "Scan 분리 및 M2 masking".
```

**[완료] 맵 작성과 코스 분석** / experiment, docs / 없음 / closed
```markdown
hector 매핑(2026-11-13, `maps/track_20261113_160423`), 위쪽 가로 복도 분석: 방향 yaw 3.1128, 폭 2.92~2.94 m, 특징 없는 구간 x -15.5 ~ -9.1, 중앙 물체 x -4.5(치우지 않음), L자 코너 제외.
직선 코스 `course.yaml`(straight_mapped / straight_remapped). 근거: docs/experiment_design.md 2~3절, 커밋 f15bbbb, eb1cbcf.
```

**[완료] 실차 bringup launch와 trial 운영 도구** / hardware, experiment / 없음 / closed
```markdown
`car.launch` + `car_bringup.launch`(VESC 드라이버, ackermann, vesc_to_odom, urg_node, laser TF), `trial_distance` 노드, `set_initial_pose.py`, `start_trial.py`.
검증: `--dump-params`, 단위 테스트. 실차 기동 확인은 M1-1.2. 커밋 2dda86a.
```

**[완료] 차량 실측 반영** / hardware / 없음 / closed
```markdown
wheelbase 0.33 m, 차 폭 0.27 m, base_link→laser x 0.24 m를 course.yaml, car_vesc.yaml, controller.yaml, car_bringup.yaml에 반영. 커밋 eb1cbcf.
```

### 4.2 M1 실차 준비 (5개)

**[M1-1.1] 서쪽 구간까지 다시 매핑** / hardware / M1 실차 준비 / open, **In Progress**
```markdown
위쪽 가로 복도를 서쪽 끝(x 약 -25)까지 다시 매핑한다. 문 상태는 실험 때와 같게 둔다.
- 완료 기준: 위쪽 복도 x -25 ~ 0이 미지 구멍 없이 그려짐. 새 맵을 `src/conf_speed/maps/`에 커밋, course.yaml `zones_preset: straight_remapped`, 출발점·경계 확인, `make_course_path.py` 경고 없음
- 예상 작업일: 1일
```

**[M1-1.2] car.launch 실차 bringup 확인** / hardware / M1 실차 준비 / open, **In Progress**
```markdown
바퀴를 띄운 상태에서 `roslaunch conf_speed car.launch map:=<맵> controller:=false`. 모터·서보 명령은 보내지 않는다.
- 완료 기준: 노드 11개 기동, `/scan` 약 40 Hz, `/odom`, `/sensors/core`, `/trial/distance`, TF base_link→laser 확인, `/commands/*` 발행자 0, 끝나면 전부 종료
- 예상 작업일: 0.5일
```

**[M1-1.3] 안전 확인** / hardware / M1 실차 준비 / open
```markdown
- 완료 기준: 물리 차단 수단(배터리 분리, 무선 스위치) 준비, 비상 정지 절차 리허설, 서보·속도 한계 확인, 바닥 출발 마커와 정렬 가이드 설치
- 예상 작업일: 0.5일
```

**[M1-1.4] 속도 보정(speed_to_erpm_gain)** / hardware / M1 실차 준비 / open
```markdown
- 완료 기준: 10 m 이상 줄자 구간에서 5회 이상 측정, gain 확정·커밋, 오도메트리 잔차(평균, σ) 기록, v_min 재결정
- 예상 작업일: 1일
```

**[M1-1.5] 기본 rosbag: 저속 직선 주행 여러 번** / experiment / M1 실차 준비 / open
```markdown
조이스틱 저속 직선 주행을 `start_trial.py`로 기록한다.
- 완료 기준: 직선 코스 L0 bag 6개 이상(다른 시각·배터리 상태), manifest와 trials.csv 남김(Phase 5 6블록 입력)
- 예상 작업일: 1일
```

### 4.3 M2 Quality 검증 (6개)

**[M2-2.1] 실차 AMCL 설정 점검과 Quality 신호 추출** / localization / M2 Quality 검증 / open
```markdown
- 완료 기준: 실차 odom 모델·alpha 확인, Quality(공분산 기반) 토픽 기록, 단위 테스트
- 예상 작업일: 1.5일
```

**[M2-2.2] rosbag 재생 도구** / localization / M2 Quality 검증 / open
```markdown
replay launch, bag 안 map→odom TF 필터, 반복 실행 스크립트(실차 roscore와 다른 master 포트, use_sim_time). 설계: experiment_design.md 6.6절.
- 완료 기준: 같은 bag을 L0/L2 × N회 재생해 출력 bag과 manifest 생성
- 예상 작업일: 2일
```

**[M2-2.3] /scan_raw 좌우 위치 오차(e_lat) 분석 도구** / analysis / M2 Quality 검증 / open
```markdown
Confidence 유효성 보조(하나만). 설계: experiment_design.md 6.4절. 대용 GT도 같은 라이다라 완전히 독립적이지 않다는 한계를 같이 적는다.
- 완료 기준: 벽 맞춤 측면 오프셋, AMCL 측면과의 차이, 구간별 통계
- 예상 작업일: 1일
```

**[M2-2.4] rosbag으로 L0/L2 비교** / localization, analysis / M2 Quality 검증 / open
```markdown
- 완료 기준: 레벨별 Quality, Confidence, e_lat 그림과 표
- 예상 작업일: 1일
```

**[M2-2.5] Phase 5 GO 기준 동결** / experiment / M2 Quality 검증 / open
```markdown
experiment_design.md 7절의 임시 기준을 결과를 보기 전에 확정해 커밋한다.
- 완료 기준: 동결 커밋 해시 기록
- 예상 작업일: 0.5일
```

**[M2-2.6] Phase 5 GO/NO-GO (6블록)** / experiment / M2 Quality 검증 / open
```markdown
- 완료 기준: 판정 기록. NO-GO면 M4-4.3으로 가서 Quality 신호 분석을 결과로 보고하고 종료
- 예상 작업일: 1일
```

### 4.4 M3 MPC와 Confidence 제어 (10개)

**[M3-3.1] 열린 경로 지원과 코스 CSV 로딩** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: `course_straight.csv` 끝에서 목표점 고정, 진행도 계산, 테스트
- 예상 작업일: 1일
```

**[M3-3.2] 주행 거리 기반 열화 트리거 노드** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: `/trial/distance`로 열화 구간 L2 켜고 끄기, trial마다 한 번, 상태 기록
- 예상 작업일: 1일
```

**[M3-3.3] 거리 기반 정지, /scan_raw 전방 비상 정지, 최저 속도 규칙** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: 정지·비상 정지·disabled 때 속도 0, 주행 중에만 v_min, 발동 기록. 바퀴 띄우고 확인
- 예상 작업일: 1.5일
```

**[M3-3.4] 임시 Pure Pursuit로 trial 도구 통합 점검** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: 바퀴 띄움 → 바닥 저속 1회. 결과는 도구 점검 기록만(본 결과표에 넣지 않음)
- 예상 작업일: 1일
```

**[M3-3.5] OSQP 설치(Jetson, 컨테이너)** / control / M3 MPC와 Confidence 제어 / open
```markdown
절차: docs/osqp_jetson.md (OSQP v0.6.3, ~/opt/osqp, 정적 링크).
- 완료 기준: 설치와 빌드 확인
- 예상 작업일: 0.5일
```

**[M3-3.6] C++14 MPC 노드 구현** / control / M3 MPC와 Confidence 제어 / open
```markdown
선형화 kinematic bicycle MPC + OSQP. 상태 [x, y, yaw, v], 입력 [조향, 가속]. 조향 ±0.21 rad, 조향 변화율 제약, 목표 속도 입력, QP 실패 시 속도 0. 숫자는 config.
- 완료 기준: 빌드, 단위 테스트, 상태 토픽
- 예상 작업일: 4일
```

**[M3-3.7] MPC 오프라인 점검** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: rosbag의 pose·경로로 열린 루프 QP 풀이 시간(Jetson)과 해 검사, 단위 테스트
- 예상 작업일: 1.5일
```

**[M3-3.8] MPC 실차 튜닝과 B0** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: 바퀴 띄움 → 바닥 저속 → 목표 속도. 측면 오차·풀이 시간 기록, MPC 숫자 동결
- 예상 작업일: 3일
```

**[M3-3.9] P: Confidence → MPC 목표 속도** / control / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: 목표 속도만 바뀌고 비용함수·제약은 같음을 기록으로 확인
- 예상 작업일: 1일
```

**[M3-3.10] B1 보정** / experiment / M3 MPC와 Confidence 제어 / open
```markdown
- 완료 기준: L2에서 P 평균 속도 측정, B1 속도 동결·커밋
- 예상 작업일: 1일
```

### 4.5 M4 pilot과 보고 (3개)

**[M4-4.1] pilot 프로토콜 동결** / experiment / M4 pilot과 보고 / open
```markdown
- 완료 기준: d_min 규칙(/scan_raw, 차량 외형, 충돌 0, 결측), 실패 규칙, 블록 수·순서, 측정 구간 통과 시간 정의를 커밋
- 예상 작업일: 1일
```

**[M4-4.2] pilot: L2에서 P vs B1 (+B0), 약 5블록** / experiment / M4 pilot과 보고 / open
```markdown
- 완료 기준: 블록마다 세 조건 무작위 순서, 모든 trial을 CSV·bag으로 남김(실패 포함)
- 예상 작업일: 2일
```

**[M4-4.3] 분석과 보고** / analysis, docs / M4 pilot과 보고 / open
```markdown
- 완료 기준: 탐색적 결과로 보고(검정 결과처럼 쓰지 않음), 제목·방법은 실제 구현(MPC, 직선 코스) 기준, 계획서 변경점 정리
- 예상 작업일: 3일
```

## 5. Project 보드

- 이름: **F1TENTH Confidence MPC**, 소유자 `wjchoi777`, 저장소 `wjchoi777/f1tenth_ws`에 연결
- Status 필드 옵션: Todo / In Progress / Done (기본 필드 그대로)
- 보기: Board 레이아웃, Status로 열 구분. `gh`는 보기 레이아웃을 바꾸지 못하므로 웹에서 기본 보기를 Board로 바꾼다
- Issue 32개를 모두 추가한다

| Status | Issue |
|---|---|
| Done | [완료] 8개 |
| In Progress | M1-1.1 서쪽 구간까지 다시 매핑, M1-1.2 car.launch 실차 bringup 확인 |
| Todo | 나머지 22개 |

```bash
gh project create --owner wjchoi777 --title "F1TENTH Confidence MPC"
gh project link <번호> --owner wjchoi777 --repo wjchoi777/f1tenth_ws
gh project item-add <번호> --owner wjchoi777 --url <issue URL>
gh project field-list <번호> --owner wjchoi777 --format json
gh project item-edit --project-id <id> --id <item id> --field-id <Status id> --single-select-option-id <옵션 id>
```

## 6. README 맨 위 블록 (PR에 포함)

`README.md`의 `# f1tenth_ws` 바로 아래, 기존 "시뮬레이션은 더 쓰지 않는다" 안내 위에 넣는다. `<PROJECT_URL>`은 5절에서 만든 Project 주소로 바꾼다.

```markdown
**LiDAR localization 품질을 Confidence로 바꿔 MPC 목표 속도를 조절하는 방식(P)이, 평균 속도를 맞춘 고정 감속(B1)보다 열화 구간에서 안전한지 복도 직선 실차 trial로 검증한다.**

- 현재 단계: **M1 실차 준비** (서쪽 재매핑, car.launch bringup 확인)
- 남은 작업과 일정: [docs/roadmap.md](docs/roadmap.md)
- 진행 보드: [F1TENTH Confidence MPC](<PROJECT_URL>)
```

커밋 메시지: `docs: add project summary, current stage and links to README`
