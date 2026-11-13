# 진행 현황과 다음 작업

기준일: 2026-11-13 (KST). (2026-11-09 작성, 2~8단계 진행 반영) 팀 공유 기준 브랜치는 `main`이다.
이 문서는 저장소 구현과 검증 기록에 근거한 다음 작업 제안이다.
원래 계획서의 Phase 전체는 저장소에 없으므로 새 Phase 번호는 부여하지 않는다.
담당자와 일정은 아직 미정이다.

## 완료한 작업

- [x] AGENTS.md와 CLAUDE.md 심볼릭 링크로 공통 작업 규칙 통일
- [x] 시뮬 scan을 270°, 1081빔, 약 40Hz로 설정
- [x] `/scan`을 원본 `/scan_raw`와 localization 전용 `/scan_loc`로 분리
- [x] 각도 구간 masking + seed 기반 랜덤 빔 탈락 구현
- [x] L0/L1/L2 프리셋, 실행 중 레벨 변경, `/scan_mask/state` 기록 구현
- [x] Lichtblick 기본 레이아웃에 원본/열화 scan 비교 설정 추가
- [x] Melodic 컨테이너에서 catkin_make와 통합 검증 통과
- [x] 구간 판정 선택지와 장단점 문서화; 현재 구현은 항상 적용

검증 결과: `/scan_raw`와 L0는 입력과 header 포함 완전 일치.
L2는 1081빔 중 각도 367 + 랜덤 214 = 581빔을 선택해 masking했다.
두 출력은 약 40Hz, L2 callback 평균 0.99ms / 관측 최대 1.46ms였다.
동일 seed 재현성 및 실행 중 상태 변경도 통과했다.
측정 방법과 한계는 [README](README.md#컨테이너-검증)에 있다.

2026-11-13: AMCL, Confidence, B0/B1/P 제어, d_min, 시뮬 구간 트리거, 실험 러너/분석 도구를
`feat/research-pipeline` 브랜치에 구현했다(README의 "연구 파이프라인" 절).
**모든 숫자는 DRAFT**이며 동결 전이다. 실차·Jetson에서는 아무것도 실행하지 않았다.
DRAFT 설정으로 돌린 보정 10회와 파일럿 6회의 관찰은
[EXPERIMENT_PROTOCOL 11절](docs/EXPERIMENT_PROTOCOL.md#11-draft-파일럿-관찰-2026-11-13)에 있다.
동결 전에 팀이 결정해야 할 문제(열화 강도가 Confidence를 거의 못 움직임, 구간 밖 AMCL 실패 충돌)가 있다.

## 권장 작업 순서와 완료 기준

### 1. 팀원 환경 재현과 시각화 확인

- [ ] 팀원이 main을 받아 컨테이너에서 catkin_make 및 verify_scan_mask.py 실행
- [ ] Lichtblick에서 /scan_raw(빨강)와 /scan_loc(청록)의 겹침과 L2 결손을 직접 확인
- [ ] L0/L2 전환 후 state와 화면이 함께 바뀌는지 확인
- [ ] 기존에 미검증으로 남은 arm64 개발 환경과 초기 위치 클릭/드래그 동작 확인
  - 2026-11-13 Apple Silicon(aarch64) 노트북 컨테이너에서 catkin_make, verify_scan_mask.py, verify_amcl.py 통과(커밋 6288984 기준). 클릭/드래그는 미확인. 다른 팀원 환경은 미확인

완료 기준: 각 환경의 OS/아키텍처, 커밋, 실행 결과를 기록하고 검증용 프로세스를 종료한다.

### 2. AMCL 연결과 localization 기준 동작 확보

- [x] 지도와 map/odom/base_link/laser TF 관계를 확인하고 AMCL launch 구성
- [x] AMCL scan 입력을 /scan_loc로 remap
- [x] 무반사 값을 건너뛰는 likelihood_field 계열 모델 선택 및 설정 기록
- [x] L0에서 localization이 동작하는 기준 로그 확보 (verify_amcl.py, 실험 러너 bag)
- [ ] L2에서 localization 입력만 열화되고 /scan_raw는 유지되는지 확인

완료 기준: AMCL 설정과 TF 구성이 저장소에 있고 L0/L2의 pose 및 scan/state 로그를 비교할 수 있다.
GT는 분석/검증에만 사용한다.

### 3. Confidence 정의와 기록

- [~] 사용할 localization 품질 신호와 필요한 계측 항목 확정 (AMCL 공분산 최대 고유값 + yaw, DRAFT)
- [x] Confidence 계산식, 정규화, 필터, 입력 누락/오래된 데이터 처리 정책 명세 (config/confidence.yaml)
- [x] Confidence와 원래 품질 신호를 timestamp와 함께 기록하는 노드 구현
- [~] 고정한 L0/L2 조건에서 통제된 열화에 일관되게 반응하는지 평가 (DRAFT 파일럿: 반응 작음, 프로토콜 11절)

완료 기준: 같은 로그로 계산 결과를 재현할 수 있고, Confidence를 실제 위치 오차로 해석하지 않는다.
반응이 기대와 달라도 그대로 기록하며 결과에 맞춰 열화 조건을 바꾸지 않는다.

### 4. 주행 기준과 B0/B1/P 속도 제어

- [~] 비교 조건에서 공통으로 사용할 경로와 조향 방법 확정 (levine 루프 + AMCL pose pure pursuit, DRAFT)
- [x] B0(표준), B1(고정 감속), P(Confidence 기반 속도)를 동일 인터페이스로 구현
- [x] 조향 ±0.21rad, 최저 속도와 클리핑을 우리 제어 코드에서 적용
- [ ] 실제 speed_to_erpm_gain 보정 결과를 반영해 최저 속도를 결정
- [ ] 하위 노드가 명령을 추가 변경하는지 확인하고 최종 명령값을 기록

완료 기준: 세 조건이 같은 경로와 조향 조건에서 실행되고 제어 입력/최종 명령/상태를 기록할 수 있다.
실차 모터·서보 구동은 사람이 수행하는 절차로만 제시한다.
현재 gain=2000은 보정 전이므로 확정값으로 취급하지 않는다.

### 5. 안전 지표와 실험 기록 도구

- [x] /scan_raw 기반 d_min의 각도 범위, 유효 거리 처리, 집계 방법 정의 및 구현
- [x] 안전성 주 지표와 보조 지표, 실패/중단 판정, 평균 속도 계산 방법 정의 (DRAFT)
- [x] scan/raw/loc, state, localization 품질, Confidence, 명령 및 주행 상태의 기록 목록 확정 (experiment.yaml, DRAFT)
- [x] 실행 ID, 코드 커밋, 설정, seed, 조건(B0/B1/P), 레벨을 실행 manifest로 보존
- [x] rosbag 분석 스크립트와 조건별 결과표 생성 도구 준비

완료 기준: 같은 bag와 설정에서 같은 지표를 얻고, 실패한 실행도 누락 없이 남긴다.
rosbag와 대용량 결과 파일은 Git에 커밋하지 않는다.

### 6. 구간 열화 방식 결정 및 구현

- [x] s_start~s_end의 기준 경로, 기준점, 경계 판정 규칙 정의 (DRAFT)
- [x] 시뮬 GT 트리거를 제어 로직과 분리하여 실험 장치로 구현
- [ ] 실차는 진입/이탈 마커 또는 기준점 리셋 엔코더/IMU 거리 방식 중 선택
- [ ] 경계 오차 허용치, 이벤트 누락 처리, 반복 lap 정책 및 독립 검증 절차 확정
- [x] always 모드를 보존하면서 구간 적용 상태와 트리거를 기록

완료 기준: localization pose와 독립적으로 구간을 재현하고 트리거를 로그로 검증한다.
선택지의 장단점은 [README](README.md#구간-열화-설계-미구현)에 있다.

### 7. Phase 8 전에 실험 조건 동결

동결안 초안: [docs/EXPERIMENT_PROTOCOL.md](docs/EXPERIMENT_PROTOCOL.md). 팀 확인 전이다.

- [ ] 열화 구간, L0/L2 강도, seed 집합을 사전 확정
- [ ] Confidence 임계값/매핑/필터와 제어 파라미터 동결
- [ ] B1과 P의 평균 속도를 맞추는 별도 보정 절차와 허용 오차 사전 정의
- [ ] 반복 횟수, 조건 실행 순서, 중단/제외 기준, 지표 및 분석 방법 동결
- [ ] 보정용 데이터와 본 실험 데이터를 구분하고 동결 설정을 버전으로 보존

완료 기준: 본 실험 전에 문서와 설정이 커밋되어 있고, 결과를 본 뒤 조건을 조정하지 않는다.

### 8. 본 실험 및 Jetson 검증

시뮬 러너는 준비됨(main은 FROZEN 전 실행 거부). Jetson 절차: [docs/JETSON_VALIDATION.md](docs/JETSON_VALIDATION.md), 미실행.

- [ ] 동결된 B0/B1/P × L0/L2 조건을 정해진 반복/순서대로 실행
- [ ] 평균 속도 매칭과 안전 지표를 함께 보고하고 나쁜 결과/중단도 기록
- [ ] Jetson에서 40Hz 처리 성능과 지연을 별도 측정
- [ ] 실차 센서·시간 동기화와 실제 주행 명령 경로를 절차에 따라 확인

완료 기준: 조건별 재현 자료와 분석 결과가 있고, 노트북 측정값을 Jetson 성능으로 대체하지 않는다.

## 팀원 최신화

진행 중 변경 사항을 먼저 확인한다. 현재 작업을 커밋하거나 별도로 보관한 뒤 아래를 실행한다.

```bash
git fetch origin
git switch main
git pull --ff-only origin main
```

개발은 기능별 브랜치에서 수행하고 검증 후 main에 통합한다.
연구 코드 변경은 저장소 마운트와 catkin_make로 반영하며 Docker 이미지는 환경 변경 때만 갱신한다.
