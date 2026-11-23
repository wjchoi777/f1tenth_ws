# 부록 A3. MPC B0 최소 검증

> **이 검증은 연구 결론에 포함하지 않는다.** 연구는 Phase 5 NO-GO로 끝났다.
> 여기서 보는 것은 "이미 구현한 선형 MPC가 실차에서 B0로 한 번 돈다"까지다.
> 절차와 통과 기준: `docs/mpc_b0_minimal_check.md`(브랜치 `docs/close-out`).

## A3.1 범위

- **1회 세션, 저속 바닥 주행 3회.** 정교한 튜닝, 속도 상한 확대, 추가 코스는 하지 않는다
- 기준 미달이면 **추가 튜닝 없이** 원인을 로그로 기록하고 종료한다
- **서보 중립값(0.5304)과 앞바퀴 정렬은 수정하지 않는다.** 틀어져 있는 것은 알고 있다(10.5절)

## A3.2 세션 전 결정 사항 (전부 확정)

| 항목 | 상태 |
|---|---|
| B0 목표 속도와 `mpc.yaml`, `v_ref.yaml` 저속 값 | **확정·적용 완료 (2026-11-23).** 목표 속도 **0.45 m/s**, `v_ref.yaml` `v_base` 0.45 / `v_min` 0.30 / `v_max` 0.60, `mpc.yaml` `limits.v_max` 0.60 / `limits.v_min` 0.30 / `failsafe.speed` 0.30. `mpc_b0_minimal_check.md` 0절 |
| "지속적 조향 포화"의 정의 | **확정 (2026-11-23).** 열화 구간에서 `|steering_cmd| >= 0.20 rad`가 **1.0초 이상 연속**. `mpc_b0_minimal_check.md` 2.1절, `config/b0_check.yaml` |
| 횡오차 상한 | **확정 (2026-11-23): 상한을 두지 않고 기록만 한다.** `mpc_tuning.md` 3절의 상한(RMS 5 cm, 최대 15 cm, 10회 연속)은 튜닝·동결 단계를 전제한 기준이라 적용하지 않고, 새 상한도 만들지 않는다. `mpc_b0_minimal_check.md` 2.2절 |

## A3.3 통과 기준 (측정 전에 정했다)

| # | 기준 | 결과 |
|---|---|---|
| 1 | 3 / 3 완주 (비상 정지나 사람 개입 없이 정지 구간 station 17.57 ~ 22.05 안에서 정지) | **TODO** |
| 2 | QP 실패 0회 | **TODO** |
| 3 | 지속적 조향 포화 없음 (열화 구간 \|조향\| >= 0.20 rad가 1.0 s 이상 연속이면 불통과) | **TODO** |
| 4 | 비상 정지 정상 동작 (바퀴 띄움 확인 항목) | **TODO** |
| 5 | Jetson 풀이 시간 p99 < 15 ms | **TODO** |

## A3.4 기록 항목 (`tools/b0_check.py` 출력)

| 항목 | 1회차 | 2회차 | 3회차 |
|---|---|---|---|
| 모드별 주기 수 | TODO | TODO | TODO |
| QP 실패 수 | TODO | TODO | TODO |
| 풀이 시간 p50 / p95 / p99 / max (ms) | TODO | TODO | TODO |
| 횡오차 \|e_y\| 평균 / 최대 / RMS (m) — **기록만** | TODO | TODO | TODO |
| 횡오차 부호 평균 (m) | TODO | TODO | TODO |
| heading 오차 \|e_psi\| 평균 / 최대 (rad) | TODO | TODO | TODO |
| 조향 명령 평균 / 절대 평균 (rad) | TODO | TODO | TODO |
| 지속적 조향 포화 여부 (`saturation.sustained`) | TODO | TODO | TODO |
| 조향 포화 비율 / 최장 연속 (s) / 좌 / 우 (열화 구간) | TODO | TODO | TODO |
| 속도 평균 / 최대 (m/s) | TODO | TODO | TODO |
| 주행 거리 최대 (m) | TODO | TODO | TODO |
| slack 사용 주기 수 | TODO | TODO | TODO |

휠 상태 사진 2장과 조향 0일 때 서보 값: **TODO** (세션에서 남긴다)

## A3.5 미달 시 기록할 것

| 증거 | 적을 내용 |
|---|---|
| 한쪽 조향 한계 반복 | `saturation.positive` / `saturation.negative`, 최장 연속 시간, 그때의 `path_s` |
| 평균 조향 과다 | `steering_mean`(부호 포함), 휠 사진, 서보 값 |
| 횡오차 한쪽 누적 | 부호 평균, 최대값, s에 따른 `e_y` 그래프 |
| QP 실패 | `solver_status`, `iterations`, 실패 직전 v와 e_y |
| 풀이 시간 초과 | 분위수, Release 빌드 여부 |
| 정지 구간 밖 정지 | 주행 거리 최대, 멈춘 자리 줄자 실측 |

**원인을 고치려는 다음 세션을 계획하지 않는다.** 범위는 1회 세션이다.

## A3.6 세션 결과 요약

**TODO** (세션 후에 한 문단으로 적는다. 기준 1 ~ 5의 통과/미달과, 미달이면 그 증거만.
"다음에 이렇게 고치면 될 것 같다"는 쓰지 않는다. 범위 밖이다.)
