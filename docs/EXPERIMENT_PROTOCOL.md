# 실험 프로토콜 (7단계: 조건 동결안)

> **2026-11-13: 실험 공간이 루프 트랙에서 복도 S자 편도(trial)로 바뀌었고, 시뮬레이션은 더 쓰지 않는다.**
> 개발과 검증은 실차와 rosbag으로만 한다. 이 문서의 루프·랩·시뮬 기준 내용(경로, 구간, 측정 구간, 지표, 절차, GT 격리)은
> [experiment_design.md](experiment_design.md)로 대체될 예정이다. 이 문서는 과거 시뮬 파일럿 기록으로만 남기고(결론에 쓰지 않는다),
> trial 기준 프로토콜은 다시 쓴다.

> **상태: DRAFT.** 아래 숫자는 제안값이고 아직 팀이 동결하지 않았다.
> 동결은 9절 체크리스트를 팀이 확인하고 `config/experiment.yaml`의 `status`를 `FROZEN`으로
> 바꿔 커밋하는 것으로 한다. `run_experiment.py`는 `FROZEN`이 아니면 main 단계 실행을 거부한다.

## 1. 질문과 주장 범위

- 질문: localization 품질 기반 Confidence로 속도를 바꾸는 P가, 평균 속도를 맞춘 고정 감속 B1보다
  열화 구간에서 더 안전한가.
- Confidence는 AMCL 공분산에서 만든 **제어용 지표**다. 실제 위치 오차의 추정치라고 주장하지 않는다.
  주장 범위는 "통제된 열화(M2 masking)에 일관되게 반응한다"까지다.
- 시뮬에서만 GT를 평가에 쓴다. 제어 경로에는 GT가 들어가지 않는다(4절).

## 2. 시스템 구성 (시뮬)

```
/sim/scan_full ─drop→ /scan ─scan_mask→ /scan_raw ──→ d_min ──→ /safety/d_min      (안전 지표)
                                     └→ /scan_loc ──→ AMCL ──→ /amcl_pose ─→ confidence ─→ /confidence
/sim/odom_true ─odom_noise→ /odom, TF odom→base_link        AMCL → TF map→odom
TF map→base_link + /confidence ─speed_controller→ /ackermann_cmd ─relay→ /nav ─mux→ /drive ─→ 시뮬
/gt_pose ─segment_trigger→ /scan_mask/set_level (구간 안 L2, 밖 L0), GT lap   (실험 장치)
```

시뮬 전용 토픽: `/gt_pose`, `/sim/scan_full`, `/sim/odom_true`.
이 토픽은 실험 장치(odom_noise, segment_trigger)와 분석에만 쓴다.

## 3. 조건과 레벨

| 조건 | 목표 속도 | 비고 |
|---|---|---|
| B0 | `v_nominal` (2.0 m/s) | 표준 |
| B1 | `v_b1[level]` 고정 | 같은 레벨 P의 평균 속도로 보정(6절) |
| P | `v_min + (v_nominal − v_min) × C` | C = Confidence ∈ [0, 1] |

세 조건 모두 같은 경로(levine 루프 61.7m), 같은 pure pursuit(lookahead 1.0m),
같은 클리핑(조향 ±0.21rad, 속도 [1.0, 2.0] m/s)을 쓴다. 다른 것은 목표 속도 함수 하나뿐이다.

| 레벨 | 열화 구간 안 | 열화 구간 밖 |
|---|---|---|
| L0 | L0 (무변경) | L0 |
| L2 | L2 (±0.8rad masking + 잔여 빔 30% 탈락) | L0 |

열화 구간은 s = 12.0 ~ 26.0 m다. 오른쪽 복도 중간부터 가장 좁은 코너(벽 여유 0.43m)를 지나
위 복도 7m까지다.

## 4. GT 격리

| 노드 | GT 입력 | 용도 |
|---|---|---|
| odom_noise | `/sim/odom_true` | 시뮬 차량의 휠 odom 흉내(플랜트 일부) |
| segment_trigger | `/gt_pose` | 열화 구간 판정, 실행 종료용 lap 계수 |
| analyze_runs.py | `/gt_pose` | 평균 속도, 측면 이탈, AMCL 오차 평가 |
| speed_controller, confidence, AMCL | 없음 | 제어 경로 |

## 5. 지표 (결과를 보기 전에 정의, 2026-11-13)

d_min은 `/scan_raw`(laser 위치, 270도 전체)의 scan별 최소 유효 거리다.
측정 구간은 enable 시점부터 GT 기준 2바퀴 완주, 충돌, timeout 중 먼저 오는 시점까지다.

- **주 지표**: 열화 구간 안 d_min의 5퍼센타일 (`d_min_p05_segment`). 클수록 안전하다.
- 보조 지표: 열화 구간 안 d_min 최소, d < d_safe(0.25m) 비율, 충돌 사건 수(1초 이상 떨어진
  시뮬 `Collision detected`), 전체 구간 같은 지표, GT 측면 이탈 최대
- 속도: GT 이동거리 / 측정 시간. 충돌 실행은 충돌까지의 값이다.
- Confidence 반응: 구간 안/밖 평균 Confidence, 같은 구간의 AMCL-GT 오차(해석 보조용)

## 6. 절차

1. **동결**: 9절 확인, `status: FROZEN` 커밋. 이후 config 변경은 새 동결로 보고 처음부터 다시 한다.
2. **보정(calibration)**: P × {L0, L2}, seed 1~5. `calibrate_b1.py`로 레벨별 평균 속도를 구해
   `config/b1_calibration.yaml`로 커밋한다. 완주한 실행만 평균에 쓰고, 제외한 실행은 파일에 남는다.
3. **본 실험(main)**: 6셀 × seed 101~110 = 60회. 순서는 `order_seed: 3`으로 섞는다.
4. **분석**: `analyze_runs.py --phase main`. 보정 데이터(seed 1~5)는 본 결과에 섞지 않는다.

```bash
export ROS_MASTER_URI=http://localhost:11312     # 기존 시뮬(11311)과 분리
T=src/conf_speed/tools
python $T/run_experiment.py --phase calibration --out ~/conf_speed_runs
python $T/calibrate_b1.py ~/conf_speed_runs/calibration --out src/conf_speed/config/b1_calibration.yaml
git commit ...   # B1 보정값 동결
python $T/run_experiment.py --phase main --out ~/conf_speed_runs --b1-file src/conf_speed/config/b1_calibration.yaml
python $T/analyze_runs.py ~/conf_speed_runs --phase main
```

## 7. 실행 처리 규칙

- 충돌·timeout은 결과다. 다시 돌리지 않고 그대로 표에 넣는다.
- 출발 전에 도구가 실패한 실행(`outcome: error`, 예: 파이프라인 준비 timeout)만 같은 seed로 다시 돌린다.
  실패한 기록도 지우지 않는다.
- B1-P 평균 속도 차이가 5%를 넘으면 표에 "불일치"로 표시하고 결과는 그대로 보고한다.
  보정을 다시 하려면 새 보정 seed로 하고 그 사실을 기록한다.
- 결과를 본 뒤 열화 강도, 구간, 매핑, 제어 파라미터를 바꾸지 않는다.

## 8. 동결 대상 파일

| 파일 | 내용 |
|---|---|
| `config/scan_mask.yaml` | L0/L2 강도, seed 정책, 무반사 처리 |
| `config/segment_trigger.yaml` | s_start / s_end |
| `config/amcl.yaml` | 모델(likelihood_field, diff-corrected), alpha, 빔 수 |
| `config/odom_noise.yaml` | 시뮬 odom 오차 모델 |
| `config/confidence.yaml` | σ 경계, 필터, timeout |
| `config/controller.yaml` | v_nominal, v_min, v_max, lookahead, 조향 제한 |
| `config/paths/levine_loop.csv` | 기준 경로 |
| `config/experiment.yaml` | 지표, seed, 반복, 순서, 바퀴 수 |
| `config/b1_calibration.yaml` | B1 속도(보정 후) |

### 동결 전 변경 기록

| 날짜 | 변경 | 근거 | 본 데이터 |
|---|---|---|---|
| 2026-11-13 | AMCL `diff` → `diff-corrected`, alpha 재계산 | B0/L0 점검에서 위 복도 끝 추정 오차 0.55m로 코너 충돌. 구버전 diff 모델은 노이즈가 너무 작아 odom 스케일 오차를 못 따라감 | 없음. L0/B0만 보고 바꿈 |

## 9. 동결 체크리스트 (팀 확인)

- [ ] odom 노이즈 모델 사용 여부와 값(2% 스케일, 0.005rad/m 등)이 연구 질문에 맞는가
- [ ] L2 강도와 열화 구간이 정해졌는가 (현재 임시값)
- [ ] Confidence 매핑 경계(σ_xy 0.05~0.30m, σ_yaw 0.03~0.15rad)와 필터(τ=0.3s)
- [ ] v_nominal=2.0, v_min=1.0 (실차 gain 보정 후 v_min 재결정 필요)
- [ ] 주 지표와 d_safe, 반복 수(셀당 10회), seed 집합
- [ ] 파일럿 결과는 파이프라인 점검용이며 결론에 쓰지 않는다는 데 동의
- [ ] 동결 커밋 해시 기록: `________`

## 10. 알려진 한계

- 시뮬 odom 오차 모델은 가정이다. 실차 odom 오차는 별도 측정이 필요하다.
- 시뮬 lidar 노이즈(σ 0.01m)와 맵이 완벽하게 일치하므로 실차보다 localization이 쉽다.
- AMCL 공분산은 파티클 분포의 퍼짐이고 실제 오차와 다를 수 있다. 구버전 diff 모델에서는
  0.55m 오차에도 Confidence가 1에 가까웠다(8절 기록).
- 실차는 GT 구간 트리거가 없어 always 모드만 지원한다. 실차 트리거 방식은 README의 선택지 표를 본다.

## 11. DRAFT 파일럿 관찰 (2026-11-13)

> 파이프라인 점검용이다. DRAFT 설정, 셀당 1~5회라 결론에 쓰지 않는다. 동결 결정을 위한 참고 자료다.
> 커밋 6288984, Apple Silicon 노트북 컨테이너. 결과 사본: `conf_speed_runs/draft_20261113/` (Git 제외, bag 제외).

| 단계 | 조건 | 레벨 | n | 완주 | 충돌 | 평균 속도 | d_min p05 (구간) | Confidence 구간 / 밖 |
|---|---|---|---|---|---|---|---|---|
| calibration | P | L0 | 5 | 4 | 1 | 1.669 ± 0.019 | 0.537 ± 0.013 | 0.852 / 0.636 |
| calibration | P | L2 | 5 | 4 | 1 | 1.639 ± 0.080 | 0.506 ± 0.037 | 0.827 / 0.621 |
| pilot | B0 | L0 / L2 | 1 / 1 | 1 / 1 | 0 / 0 | 1.984 / 1.984 | 0.571 / 0.539 | 0.850 / 0.831 (구간) |
| pilot | B1 | L0 / L2 | 1 / 1 | 1 / 1 | 0 / 0 | 1.663 / 1.664 | 0.555 / 0.552 | |
| pilot | P | L0 / L2 | 1 / 1 | 1 / 1 | 0 / 0 | 1.687 / 1.644 | 0.564 / 0.553 | 0.866 / 0.800 (구간) |

B1 보정값(DRAFT): L0 1.6732, L2 1.6747 m/s. 파일럿 B1-P 평균 속도 차는 −1.4% / +1.2%였다.

관찰 (팀 결정 필요):

1. **L2 열화가 Confidence를 거의 움직이지 못한다.** 구간 안 Confidence가 L0 0.85, L2 0.83이다.
   반면 구간 **밖**(긴 복도, 진행 방향 불확실성)에서는 0.62~0.64로 더 낮다. 그래서 P는 열화 구간보다
   긴 복도에서 더 감속하고, P의 레벨별 평균 속도도 거의 같다. 이대로 동결하면 P와 B1의 차이는
   주로 복도 형상에서 나오고 통제된 열화와는 관계가 약하다.
   (직진만 하는 verify_amcl에서는 L2가 AMCL 오차 평균을 0.034→0.088m로 늘렸으므로 열화의 효과가 없지는 않다.)
2. **충돌 2/10 (보정 P 실행)은 모두 열화 구간 밖, 왼쪽 위 코너에서 났다.**
   - P/L0 seed 1: 두 번째 바퀴 위 복도에서 AMCL이 **모양이 같은 아래 복도로 잘못 수렴**했다(추정-GT 약 13m).
     Confidence는 0으로 떨어져 P가 최저 속도로 줄였지만, 조향이 틀린 pose를 따라 벽에 닿았다.
   - P/L2 seed 4: 위 복도 끝에서 진행 방향 추정 오차 약 0.5m로 코너를 일찍 꺾었다(구버전 diff 모델 때와 같은 양상).
   B0는 점검 1회 + 파일럿 2회만 돌려서 같은 실패율인지 알 수 없다.
3. 위 관찰을 본 뒤에는 조건 숫자를 바꾸지 않았다. 바꾸려면 팀이 이 표를 근거로 결정하고,
   이 파일럿 seed(1~5, 900)와 다른 seed로 새 보정부터 다시 한다.

동결 전에 검토할 선택지(제안, 미적용): L2 강도 또는 AMCL 빔 수, 열화 구간 위치(긴 복도 포함 여부),
Confidence에 진행 방향/측면 분리 반영 여부, 구간 밖 실패를 실험에서 어떻게 셀지(주 지표는 구간 안 d_min).
