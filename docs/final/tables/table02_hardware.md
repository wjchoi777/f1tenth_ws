# 표 2. 하드웨어 구성

| 구분 | 항목 | 사양 | 출처 |
|---|---|---|---|
| 플랫폼 | 차량 | F1TENTH 1/10 스케일 RC 섀시 | — |
| 연산 | 임베디드 보드 | **NVIDIA Jetson Nano** (t210, L4T R32.6.1, 전원 모드 MAXN) | `jetson/env/system.txt` |
| 연산 | CPU | 4코어, governor `schedutil`, 1.2 ~ 1.479 GHz | `jetson/env/jetson_solvetime_20261123.txt` |
| 구동 | 모터 드라이버 | VESC (FW **6.2**), `/dev/ttyACM0` | `jetson/src/robo/config/vesc.yaml` |
| 구동 | 모터 명령 범위 | ±5000 ERPM (launch 제한), 기동 하한 2000 ERPM | `jetson/src/robo/launch/inha.launch` |
| 구동 | 조향 서보 | 0.27 ~ 0.80 (중앙 0.5304), ±0.21 rad | 같음 |
| 센서 | 2D 라이다 | **Hokuyo UST-10LX** 270°, **1081빔**, 약 40 Hz, 이더넷 192.168.0.10 | `scan_mask.yaml`, `README.md` |
| 센서 | 오도메트리 | VESC tachometer (`vesc_to_odom`, 약 50 Hz) | `car_bringup.yaml` |
| 전원 | 배터리 | 3S LiPo (세션 중 11.5 ~ 12.2 V) | `bags/trials_20261123.csv` |
| 기하 | wheelbase / 차 폭 / laser x | 0.33 / 0.27 / 0.24 m | 표 1 |
| 속도 | 실제 범위 | **0.26 ~ 0.66 m/s** (2000 / 7630 ~ 5000 / 7630) | `docs/mpc_b0_minimal_check.md` 0절 |
| 네트워크 | Jetson eth0 | 192.168.0.15 고정, `ROS_MASTER_URI=http://127.0.0.1:11311` | `jetson/env/interfaces`, `jetson/env/bashrc` |

## 알려진 기계 상태 (고치지 않았다)

| 항목 | 상태 | 영향 |
|---|---|---|
| 앞바퀴 정렬 | **틀어져 있다** | B0 주행에서 횡오차가 한쪽으로만 6 ~ 9 cm 쌓였다(표 8) |
| 서보 중립값 0.5304 | 그대로 둠 | 조향 명령이 한쪽으로만 나온다. 11/20 bag 6개와 11/23 주행 3회 모두 같은 양상 |

이 둘을 고치지 않은 것은 **결정 사항**이다(`CLAUDE.md` 현재 상태). 영향은 보고서 한계에 적는다.
