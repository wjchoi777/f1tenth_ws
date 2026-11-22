# 부록 A2. 전방 비상 정지

> 엔지니어링 기록이다. 브랜치 `feature/estop`(PR #5). 출처: `docs/estop.md`, `config/estop.yaml`,
> `src/conf_speed/src/conf_speed/estop.py`.

## A2.1 왜 d_min을 쓸 수 없는가

`d_min_node.py`는 270° 전체의 최소 거리(`/safety/d_min`)를 낸다. 복도 반폭이 약 1.44 m라
**측면 벽이 항상 가까워서 그 값을 비상 정지 기준으로 쓰면 계속 걸린다.**

`d_min`은 안전 지표(분석용)로 그대로 두고, 비상 정지는 전방 직사각형 구역만 보는 별도 노드가 한다.
`d_min_node.py`는 고치지 않았다.

## A2.2 구역

laser frame 기준 직사각형이다. `x`가 전방, `y`가 왼쪽이다.

| 항목 | 값 |
|---|---|
| `x` 시작 | `zone.front_offset` = **0.16 m** (2026-11-22 줄자 실측. 이전 추정값 0.21 m) |
| `x` 끝 | `front_offset` + 반응거리(`reaction_time` 0.15 s) + 제동거리(`decel` 2.0 m/s²) + 고정여유(`margin` 0.25 m) |
| 반폭 | 차 반폭 0.135 + `lateral_margin` 0.10 = **0.235 m** |

| 속도 | 구역 `x` |
|---|---|
| 2.0 m/s | 0.16 ~ 1.71 m |
| 0.45 m/s (B0 검증 제안 속도) | 0.16 ~ 0.46 m |
| 정지 | 0.16 ~ 0.41 m |

- **길이가 속도에 비례한다.** 고정 여유가 0이 아니라서 정지 상태에서도 구역이 0이 되지 않는다
- **조향을 따라 휘게 하지 않는다.** 조향 명령이 틀렸을 때 안전망이 같이 무너지면 안 된다
- 입력은 **반드시 `/scan_raw`**(열화 없는 원본)다. `/scan_loc`을 쓰면 열화 조건에서만 안전망이 약해진다
- 무반사(`inf`/`nan`)와 센서 범위 밖 값은 장애물로 보지 않는다

복도 기하 확인(단위 테스트): 중심선 주행 측면 1.44 m, 중심선에서 0.5 m 벗어나도 0.94 m,
벽에서 0.4 m 돌출한 기둥도 1.04 m. 모두 구역 반폭 0.235 m 밖이라 걸리지 않는다.

## A2.3 래치 — 자동으로 풀리지 않는다

- **걸리는 조건**: 구역 안 유효 빔 >= `min_beams` 3개, 또는 scan이 `scan_timeout` 0.3 s보다 오래 안 옴.
  라이다를 한 번도 못 받은 상태(`startup`)에서도 **걸린 채로 시작한다**
- **해제는 사람만 한다.** `/safety/estop_reset`(`std_srvs/Trigger`) 또는 `start_trial.py`가 trial 시작 때 호출
- **해제 요청을 거부하는 경우**: 전방에 장애물이 있거나 scan이 끊긴 상태. `success: false`와 이유를 돌려준다
- 장애물이 사라져도, 차가 멈춰도 **스스로 풀리지 않는다**

자동 해제를 두지 않는 이유: (1) 사람이 비키는 순간 차가 스스로 재출발하면 위험하다,
(2) pilot 규칙상 비상 정지가 발동한 trial은 실패로 끝나야 하는데 자동으로 풀리면 그 구분이 흐려진다.

## A2.4 MPC와의 연결

```
estop_node.py --/safety/estop (Bool, latch)--> mpc_node
```

- `mpc_node`는 이 토픽이 true면 **다른 어떤 계산보다 먼저** 속도 0, 조향 0을 낸다
- **래치와 해제는 estop 노드만 한다.** `mpc_node`는 받은 값을 그대로 쓴다. 다시 띄워도 풀리지 않는다
- 이 노드가 죽으면 `mpc_node`가 `estop_timeout` 1.0 s 뒤 `estop_lost`로 정지한다.
  마지막 `false`가 남아 보호가 조용히 사라지는 것을 막는다

## A2.5 기록

`/safety/estop_state`(`conf_speed/EstopState`)에 이유(`''`/`startup`/`obstacle`/`scan_lost`),
구역 안 최소 거리와 빔 수, 그때 쓴 구역, 속도, scan 나이, 해제 누적 횟수를 남긴다.
구역이 속도에 비례하므로 속도와 구역을 같이 봐야 판정을 재현할 수 있다.

분석 규칙: 한 trial의 bag에서 `/safety/estop`이 한 번이라도 true면 그 trial은 실패다.

## A2.6 검증 상태

| 항목 | 상태 |
|---|---|
| 단위 테스트 (`test_estop.py`) | 통과 (구역, 래치, 복도 벽, 장애물, 타임아웃) |
| 실차 확인 | **미실행.** 절차는 `docs/estop.md` 6절, 최소판은 `mpc_b0_minimal_check.md` 1.5 / 1.6 |
| `estop.yaml status` | **DRAFT.** 실차 확인 후 FROZEN으로 바꾼다 |
| 아직 실측 전 | `zone.reaction_time`, `zone.margin`, `latch.min_beams` |
