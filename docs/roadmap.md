# 로드맵 (축소판)

> **2026-11-22 종료 선언.** Phase 5가 **NO-GO**라서 연구는 여기서 끝낸다
> (판정 [phase5_result_20261120.md](phase5_result_20261120.md), 계산 오류 점검 결과 버그 없음,
> 원인 분석 [phase5_cause_analysis.md](phase5_cause_analysis.md)).
> **Quality-v2, P(3.5), B1(3.6), pilot(4.1, 4.2)은 하지 않는다.**
> 남은 일은 (1) MPC B0 최소 실차 검증 1회(엔지니어링, 연구 결론과 무관,
> [mpc_b0_minimal_check.md](mpc_b0_minimal_check.md))와 (2) 보고서·발표뿐이다.
> 아래 M3, M4 표는 **기록으로 남겨 둔 계획**이고 실행 대상이 아니다.

기준일 2026-11-19. 설계와 근거는 [experiment_design.md](experiment_design.md), 규칙은 [AGENTS.md](../AGENTS.md).
일정 때문에 꼭 필요한 단계만 남겼다. 뺀 항목은 아래 "선택과 향후 과제"에 있다.
예상 작업일은 한 사람이 집중해서 하는 날 수(실차 대기, 배터리 충전, 회의 제외)다. 진행하면서 고친다.
순서는 앞 단계 결과가 뒤 단계 입력이 되도록 정했다. 실차 작업은 모터·서보 명령을 사람이 직접 낸다.

## 끝난 작업 (기록)

- [x] 개발 환경: Melodic 컨테이너, 시각화(Lichtblick, foxglove_bridge)
- [x] 팀원 초대: GitHub 저장소 `wjchoi777/f1tenth_ws` collaborator 초대 완료
- [x] 하드웨어 점검: VESC 전압·통신, 서보 범위 0.27~0.80(중앙 0.53), 모터 저속 특성(2000 ERPM부터 안정), 조이스틱, 라이다 링크
- [x] VESC 드라이버 FW 6.x 파싱 패치, ackermann 조향 제한(Jetson `~/catkin_ws` 브랜치 `inharobo-fw6`)
- [x] scan 분리와 M2 masking(L0/L1/L2), `/scan_raw`, `/scan_loc`
- [x] 맵 작성(hector, 2026-11-13)과 코스 분석(복도 방향·폭·특징, L자 제외), 직선 코스 `course.yaml`
- [x] 실차 bringup launch(`car.launch` + `car_bringup.launch`), trial 운영 도구(주행 거리, 초기 위치, `start_trial.py`)
- [x] 차량 실측 반영: wheelbase 0.33 m, 차 폭 0.27 m, 라이다 x 0.24 m
- [x] 서쪽 재매핑(2026-11-19, `corridor_20261119_204017`)과 직선 배치 `straight_remapped`(열화 x 6.1 ~ 12.3), `make_course_path.py` 경고 없음

## M1 실차 준비

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 1.1 | 안전 확인 | `car.launch controller:=false`를 바퀴 띄운 상태로 띄워 노드·토픽 확인(별도 단계 없이 여기서). 2000 ERPM 회전 중 명령이 끊기면 **1초 안에 정지**(3회, rosbag으로 시간 확인). 물리 차단(무선 스위치, 배터리 분리) 리허설 | 0.5일 |
| 1.2 | 거리 보정 1회 | 약 10 m 저속 직선, VESC 주행 거리(`/trial/distance`) vs 줄자 3회. 비율(줄자 / VESC)로 `speed_to_erpm_gain` 수정·커밋. 같은 날 기둥 간격을 한 번 재서 맵 축척(맵 9.05 m) 확인, 기록 | 0.5일 |
| 1.3 | 기본 rosbag 6개 (L0) | 조이스틱 저속 직선 주행, `start_trial.py`로 6개 이상(다른 시각·배터리), manifest·CSV 남김 | 0.5일 |

## M2 Quality 검증 — **Phase 5 NO-GO로 종료 (2026-11-22)**

결과: [phase5_result_20261120.md](phase5_result_20261120.md) (판정 **NO-GO**, 세 조건 모두 불통과),
원인 분석: [phase5_cause_analysis.md](phase5_cause_analysis.md).

- 2.1 ~ 2.5 모두 완료다. 2.4는 2026-11-20 사후 보정 bag 6개를 L0/L2 × 3회(36회) 재생했다
- 판정 기준 `phase5_criteria.yaml`은 결과를 보기 전에 동결했고(`phase5-criteria-v1`) 결과를 본 뒤 바꾸지 않았다
- 계산 오류 점검 6항목 결과 **버그 없음**. 열화는 AMCL 유효 빔을 52% 제거할 정도로 충분했고
  `sigma_along`이 반응하지 않았다
- 원인 분석(탐색적, 2026-11-22): 과신 신호는 약하거나 없다(사전 고정 기준으로 조건1 2/6, 조건2 비 1.10).
  반응한 성분은 `sigma_cross`·`sigma_yaw`이고 그 반응은 **정면 cone 제거에서만** 나온다(무작위 드롭은 효과 0에 가깝다)
- **Quality-v2는 하지 않는다.** 반응한 성분으로 primary를 바꾸어도 ΔConfidence 0.039 ~ 0.060으로
  동결 기준 0.1에 못 미치고, 목표 속도 차이 0.015 ~ 0.024 m/s가 P-B1 평균 속도 허용 오차 0.033 m/s보다 작다

M2 코드(replay.launch, Quality 추출, Phase 5 분석)는 다른 노트북에서 만든다. **이 브랜치에서는 만들지 않는다.**

2026-11-19: 노트북에서 `feature/m2-quality` 브랜치로 작성했다. 합성 bag으로 도구 연결만 확인했고 실차 bag 결과는 없다. 사용법과 남은 팀 결정: [replay.md](replay.md)

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 2.1 | AMCL 확인 | 실차 odom 모델·alpha, 초기 위치 설정 확인. 기본 bag에서 AMCL이 코스 끝까지 따라오는지 | 0.5일 |
| 2.2 | Quality 추출과 replay | **주 지표: AMCL 공분산의 복도 방향 성분.** particle spread는 기록만 한다. bag을 L0/L2로 다시 재생하는 도구(실차 roscore와 분리, use_sim_time) | 1.5일 |
| 2.3 | 기준 동결 | Phase 5 GO 기준을 결과 보기 전에 커밋 | 0.5일 |
| 2.4 | bag 6개 L0/L2 재생 | 기본 bag 6개를 L0, L2로 재생해 Quality·Confidence 표와 그림 | 1일 |
| 2.5 | Phase 5 GO/NO-GO | 판정 기록. **NO-GO면 4.3(보고)로 가서 Quality 분석을 결과로 보고하고 종료** | 0.5일 |

## M3 MPC와 Confidence — **연구 항목은 하지 않음 (기록)**

> 3.1 ~ 3.3은 구현과 단위 테스트가 끝났고 실차 확인만 남았다(PR #4, #5).
> **3.4 튜닝과 B0 동결, 3.5 P, 3.6 B1은 하지 않는다.** 대신 이미 구현한 선형 MPC의 B0를
> 실차 1회 세션으로 최소 검증하고 끝낸다([mpc_b0_minimal_check.md](mpc_b0_minimal_check.md)).
> 그 검증은 **연구 결론에 포함하지 않는다.** 정교한 튜닝, 속도 상한 확대, 추가 코스는 하지 않는다.

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 3.1 | OSQP 설치 | `docs/osqp_jetson.md` 절차, 빌드 확인 | 0.5일 |
| 3.2 | 선형 MPC (C++14) 구현 | 열린 경로(`course_straight.csv`), 선형화 kinematic bicycle, 조향 ±0.21·변화율 제약, 목표 속도 입력, 실패 시 속도 0. 숫자는 config | 4일 |
| 3.3 | 거리 기반 열화·자동 정지·비상 정지 | `/trial/distance`로 열화 구간 L2 켜고 끄기, 거리 기반 정지, `/scan_raw` 전방 비상 정지, 주행 중에만 v_min. 바퀴 띄우고 확인 → 바닥 저속 확인 | 1.5일 |
| 3.4 | MPC 튜닝과 B0 동결 | 바퀴 띄움 → 바닥 저속 → 목표 속도. 측면 오차·풀이 시간 기록, MPC 숫자와 B0 속도 동결 | 3일 |
| 3.5 | P: Confidence → MPC 목표 속도 | 목표 속도만 바뀌고 비용·제약은 같음을 기록으로 확인 | 1일 |
| 3.6 | B1 | L2에서 P 평균 속도 측정, B1 속도 동결·커밋 | 1일 |

## M4 pilot과 보고 — **pilot은 하지 않음, 보고만 (기록)**

> **4.1 pilot 프로토콜 동결과 4.2 pilot은 하지 않는다.** Phase 5 NO-GO 규칙(2.5)에 따른다.
> 남은 것은 4.3의 보고뿐이고, 보고 내용은 Phase 5 판정 + 판정 검증 + 원인 분석 + 실현 가능성 검토다.
> 보고서 뼈대는 `docs/report/`에 있다.

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 4.1 | pilot 프로토콜 동결 | d_min 규칙(`/scan_raw`, 차량 외형, 충돌·결측), 실패 규칙, 블록 수·순서를 결과 보기 전에 커밋 | 0.5일 |
| 4.2 | pilot: L2에서 P vs B1, 약 5블록 | 블록마다 두 조건 무작위 순서, 모든 trial을 CSV·bag으로 남김(실패 포함) | 1.5일 |
| 4.3 | 분석과 보고 | d_min(`/scan_raw`)과 trial별 실패 여부. **탐색적 결과로 보고**(검정 결과처럼 쓰지 않음), 제목·방법은 실제 구현 기준, 계획서 변경점 정리 | 2일 |

## 남은 일 (2026-11-22 기준, 이것만 한다)

| # | 작업 | 성격 | 완료 기준 |
|---|---|---|---|
| R1 | MPC B0 최소 실차 검증 1회 | 엔지니어링. **연구 결론과 무관** | [mpc_b0_minimal_check.md](mpc_b0_minimal_check.md)의 절차와 통과 기준. 미달이면 원인을 로그로 기록하고 종료한다(추가 튜닝 없음) |
| R2 | 보고서 | 연구 산출물 | `docs/report/`의 각 절을 채운다. 숫자는 결과 문서와 결과 폴더에서만 가져온다 |
| R3 | 발표 | 연구 산출물 | 보고서에서 뽑는다 |

그 밖에는 하지 않는다. 특히 **Quality-v2, P, B1, pilot, 서보 중립값·휠 정렬 재보정, 속도 상한 확대,
추가 코스는 범위 밖이다.**

## 합계와 위험

| 마일스톤 | 예상 작업일 |
|---|---|
| M1 | 1.5일 |
| M2 | 4일 |
| M3 | 11일 |
| M4 | 4일 |
| 합계 | 20.5일 |

- 가장 큰 위험은 3.2~3.4(MPC)다. 일정이 밀리면 pilot 블록 수를 줄인다(결정은 결과를 보기 전에 기록).
- Phase 5 NO-GO면 M3, M4의 제어·pilot은 하지 않는다.
- 거리 보정이 1회뿐이라 오도메트리 오차가 남는다. 구간 경계 여유(열화 구간 양쪽 0.5 m)로 흡수하고, 보정 결과를 보고에 적는다.

## 선택과 향후 과제 (이번 일정 밖)

시간이 남으면 하는 선택 항목이다. 하지 않아도 위 단계는 진행된다.

- 속도 gain 정밀 보정(여러 ERPM, 영상 측정, 잔차 σ), 맵 축척 정밀 실측(기둥 여러 곳, 출발점 → 기둥)
- bringup 별도 점검 단계(1.1 안전 확인에 합침)
- 임시 Pure Pursuit(trial 도구 점검은 MPC 저속 주행으로 대신)
- `/scan_raw` 좌우 위치 오차(e_lat) 보조 분석
- 추가 Quality 후보(공분산 복도 방향 성분 외)
- pilot의 B0 (B0는 MPC 튜닝 기준으로만 쓴다)
- GitHub Issues와 Project 보드(`docs/github_plan.md`는 참고용으로 남김)
- 네트워크 경로 영구 수정(`/etc/network/interfaces`, 지금은 임시 경로 명령으로 대신)

이전부터 범위 밖인 것: [experiment_design.md 10절](experiment_design.md#10-향후-과제)

- S자 코스(박스 2개 시케인), 직선 → S자 전환 기준, 박스 조건과 운영. course.yaml에 비활성으로 남김
- L1, B3, M1 보조 검증, P-shuffled, 검정력 시뮬레이션과 N 결정, 본실험
- Confidence 유효성의 앞뒤 위치·AMCL 점프 검증, L자 코너
