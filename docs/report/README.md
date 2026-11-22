# 보고서 뼈대

> 상태: **뼈대**. 각 절의 숫자는 아래 "숫자 출처"에만 있는 것을 쓴다. 없는 숫자는 `TODO`로 둔다.
> **지어내지 않는다.** 인용(관련 연구)도 실제로 읽고 확인한 것만 적는다. 아직 전부 `TODO`다.

연구 결론: Phase 5에서 Confidence metric이 사전 기준을 통과하지 못해 제어 실험으로 진행하지 않았고,
원인 분석과 실현 가능성 검토로 그 판단을 뒷받침했다.

## 절 구성

| 파일 | 절 | 상태 |
|---|---|---|
| [01_introduction.md](01_introduction.md) | 1. 서론 | 뼈대 |
| [02_related_work.md](02_related_work.md) | 2. 관련 연구 | 뼈대, 인용 전부 TODO |
| [03_system.md](03_system.md) | 3. 시스템 구성 | 뼈대, 숫자 있음 |
| [04_localization_quality.md](04_localization_quality.md) | 4. Localization과 Quality | 뼈대, 숫자 있음 |
| [05_method.md](05_method.md) | 5. 실험 방법 | 뼈대, 숫자 있음 |
| [06_results.md](06_results.md) | 6. 결과 (Phase 5 NO-GO, 판정 검증) | 뼈대, 숫자 있음 |
| [07_cause_analysis.md](07_cause_analysis.md) | 7. 원인 분석 | 뼈대, 숫자 있음 |
| [08_feasibility.md](08_feasibility.md) | 8. 실현 가능성 (v2를 하지 않은 이유) | 뼈대, 숫자 있음 |
| [09_discussion.md](09_discussion.md) | 9. 논의 | 뼈대 |
| [10_limitations.md](10_limitations.md) | 10. 한계 | 뼈대 |
| [11_conclusion.md](11_conclusion.md) | 11. 결론 | 초안 문단 있음 |
| [A1_mpc.md](A1_mpc.md) | 부록 A1. MPC 구현 | 뼈대 |
| [A2_estop.md](A2_estop.md) | 부록 A2. 비상 정지 | 뼈대 |
| [A3_b0_check.md](A3_b0_check.md) | 부록 A3. B0 최소 검증 | 뼈대, 결과는 세션 후 |

## 숫자 출처 (이 밖에서 가져오지 않는다)

| 출처 | 무엇이 있는가 |
|---|---|
| `docs/phase5_result_20261120.md` | 판정 NO-GO, 조건별 근거, 블록별 `sigma_along`, 보조 신호, 판정 검증 6항목 |
| `docs/phase5_cause_analysis.md` | 0절 사전 기준, 기준 정확도, 조건별 비교, 실현 가능성 |
| `docs/bag_correction_20261120.md` | 사후 보정 절차와 교차 확인, gain 7627 ± 16 |
| `bags/corrected_replay/results/` | `metrics.csv`, `summary.md`, `phase5.md`, `phase5.json`, `plots/` |
| `bags/corrected_replay/cause_analysis/` | `cause_analysis.md`, `cause_analysis.json`, `cause_metrics.csv`, `plots/` |
| `src/conf_speed/config/*.yaml` | 설계 숫자(코스, 열화 강도, Confidence 매핑, MPC, estop, gain) |
| `docs/mpc_tuning.md`, `docs/estop.md`, `docs/osqp_jetson.md` | 구현과 절차, 노트북 풀이 시간 참고값 |
| `docs/mpc_b0_minimal_check.md` | B0 최소 검증 절차와 통과 기준 (branch `docs/close-out`) |

`bags/`는 gitignore다. 보고서에 넣을 그림은 그 폴더에서 골라 따로 복사한다.

## 쓰면서 지킬 것

- 판정 기준과 열화 강도는 결과를 보기 전에 동결했다. 그 순서를 보고서에 그대로 적는다
- `sigma_cross`·`sigma_yaw` 결과는 **탐색적**이다. 검정 결과처럼 쓰지 않는다
- 기준(`/scan_raw` 벽 맞춤, 기둥)은 GT가 아니다. 모든 오차 숫자에 이 한계를 붙인다
- 사후 보정 데이터의 한계 3종을 결과를 인용하는 모든 곳에 같이 쓴다
