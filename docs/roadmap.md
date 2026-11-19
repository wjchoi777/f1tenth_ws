# 로드맵 (최소 완료선)

기준일 2026-11-13. 설계와 근거는 [experiment_design.md](experiment_design.md), 규칙은 [AGENTS.md](../AGENTS.md).
예상 작업일은 한 사람이 집중해서 하는 날 수(실차 대기, 배터리 충전, 회의 제외)이며 처음 추정이다. 진행하면서 고친다.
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

## M1 실차 준비 (11월 말)

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 1.1 | 재매핑 마무리: 줄자 재측정과 기록 | 매핑·배치는 끝남(위). 기둥 간격 2~3곳과 출발점 → 기둥 거리로 맵 축척 확정(지금 맵 9.05 m vs 메모 약 8.5 m), 필요하면 경계 다시 맞춤, 문 상태 기록 | 0.5일 |
| 1.2 | car.launch 실차 bringup 확인(바퀴 띄움, `controller:=false`) | 노드 11개 기동, `/scan` 40 Hz, `/odom`, `/sensors/core`, `/trial/distance`, TF base_link→laser 확인, `/commands/*` 발행자 0 | 0.5일 |
| 1.3 | 안전 확인 | 물리 차단 수단(배터리 분리, 무선 스위치), 비상 정지 절차 리허설, 서보·속도 한계 확인, 바닥 출발 마커·정렬 가이드 설치 | 0.5일 |
| 1.4 | 속도 보정(`speed_to_erpm_gain`) | 10 m 이상 줄자 구간 5회 이상, gain 확정·커밋, 오도메트리 잔차(평균, σ) 기록, v_min 재결정 | 1일 |
| 1.5 | 기본 rosbag: 저속 직선 주행 여러 번(조이스틱) | 직선 코스 L0 bag 6개 이상(다른 시각·배터리), `start_trial.py`로 manifest·CSV 남김 | 1일 |

## M2 Quality 검증 (12월 중순)

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 2.1 | 실차 AMCL 설정 점검과 Quality 신호 추출·기록 | 실차 odom 모델·alpha 확인, Quality(공분산 기반) 토픽 기록, 단위 테스트 | 1.5일 |
| 2.2 | rosbag 재생 도구(replay launch, map→odom TF 필터, 반복 스크립트) | 같은 bag을 L0/L2 × N회 재생해 출력 bag과 manifest 생성, 실차 roscore와 분리 | 2일 |
| 2.3 | `/scan_raw` 좌우 위치 오차(e_lat) 분석 도구 | 벽 맞춤 측면 오프셋, AMCL 측면과의 차이, 구간별 통계 | 1일 |
| 2.4 | rosbag으로 L0/L2 비교 | 레벨별 Quality, Confidence, e_lat 그림과 표 | 1일 |
| 2.5 | Phase 5 GO 기준 동결 | 임시 기준을 확정해 커밋(결과 보기 전) | 0.5일 |
| 2.6 | Phase 5 GO/NO-GO (6블록) | 판정 기록. **NO-GO면 4.3(보고)로 가서 Quality 분석을 결과로 보고하고 종료** | 1일 |

## M3 MPC와 Confidence 제어 (1월 초)

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 3.1 | 열린 경로 지원과 코스 CSV 로딩 | `course_straight.csv` 끝에서 목표점 고정, 진행도 계산, 테스트 | 1일 |
| 3.2 | 주행 거리 기반 열화 트리거 노드 | `/trial/distance`로 열화 구간 L2 켜고 끄기, 한 trial 한 번, 상태 기록 | 1일 |
| 3.3 | 거리 기반 정지 + `/scan_raw` 전방 비상 정지 + 최저 속도 규칙 | 정지·비상 정지 때 속도 0, 주행 중에만 v_min, 발동 기록. 바퀴 띄우고 확인 | 1.5일 |
| 3.4 | 임시 Pure Pursuit(열린 경로)로 trial 도구 통합 점검 | 바퀴 띄움 → 바닥 저속 1회. 결과는 도구 점검 기록만(결과표에 넣지 않음) | 1일 |
| 3.5 | OSQP 설치(Jetson, 컨테이너) | `docs/osqp_jetson.md` 절차로 설치, `osqp_demo` 또는 빌드 확인 | 0.5일 |
| 3.6 | C++14 MPC 노드 구현 | 선형화 kinematic bicycle, 상태 [x, y, yaw, v], 입력 [조향, 가속], 조향 ±0.21·변화율 제약, 목표 속도 입력, 실패 시 속도 0. 숫자는 config | 4일 |
| 3.7 | MPC 오프라인 점검 | rosbag의 pose·경로로 열린 루프 QP 풀이 시간(Jetson)과 해 검사, 단위 테스트 | 1.5일 |
| 3.8 | MPC 실차 튜닝, B0 | 바퀴 띄움 → 바닥 저속 → 목표 속도. 측면 오차·풀이 시간 기록, MPC 숫자 동결 | 3일 |
| 3.9 | P: Confidence → MPC 목표 속도 | 목표 속도만 바뀌고 비용·제약은 같음을 기록으로 확인 | 1일 |
| 3.10 | B1 보정 | L2에서 P 평균 속도 측정, B1 속도 동결·커밋 | 1일 |

## M4 pilot과 보고 (1월 중순)

| # | 작업 | 완료 기준 | 예상 |
|---|---|---|---|
| 4.1 | pilot 프로토콜 동결 | d_min 규칙(차량 외형, 충돌 0, 결측), 실패 규칙, 블록 수·순서, 측정 구간 통과 시간 정의를 커밋 | 1일 |
| 4.2 | pilot: L2에서 P vs B1 (+B0), 약 5블록 | 블록마다 세 조건 무작위 순서, 모든 trial을 CSV·bag으로 남김(실패 포함) | 2일 |
| 4.3 | 분석과 보고 | 탐색적 결과로 보고(검정 결과처럼 쓰지 않음), 제목·방법은 실제 구현(MPC, 직선 코스) 기준, 계획서 변경점 정리 | 3일 |

## 합계와 위험

| 마일스톤 | 예상 작업일 |
|---|---|
| M1 | 3.5일 |
| M2 | 7일 |
| M3 | 15.5일 |
| M4 | 6일 |
| 합계 | 32일 |

- 가장 큰 위험은 3.6~3.8(MPC)이다. 일정이 밀리면 임시 Pure Pursuit 결과를 본 결과로 쓰지 않는다는 원칙은 유지하고,
  pilot 블록 수를 줄이는 쪽으로 조정한다(결정은 결과를 보기 전에 기록).
- Phase 5 NO-GO면 M3, M4의 제어·pilot은 하지 않는다.

## 향후 과제 (이번 프로젝트 범위 밖)

내용은 [experiment_design.md 10절](experiment_design.md#10-향후-과제)에 있다. 이번 일정에는 넣지 않는다.

- S자 코스(박스 2개 시케인), 직선 → S자 전환 기준, 박스 조건과 운영. course.yaml에 비활성으로 남김
- L1, B3, M1 보조 검증, P-shuffled, 검정력 시뮬레이션과 N 결정, 본실험
- Confidence 유효성의 앞뒤 위치·AMCL 점프 검증, L자 코너
