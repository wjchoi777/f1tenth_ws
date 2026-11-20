# MPC 한 주기의 기록. rosbag에 남겨서 튜닝과 사후 분석에 쓴다.
# 명령값은 실제로 /ackermann_cmd로 낸 값 그대로다(자른 뒤 값). 로그와 실제 명령이 다르면 분석이 틀어진다.
Header header

# 상태 기계: estop, disabled, no_pose, stale_pose, stop_hard, solve_fail, stop_zone,
#            no_v_ref, conf_failsafe, drive
string mode
# 그 모드가 된 이유. 비어 있을 수 있다
string note

# 경로 기준 오차(측정값). AMCL pose로 계산한 값이며 참값이 아니다
float64 e_y
float64 e_psi
float64 path_s
float64 curvature
# 지연 보상으로 앞당긴 값. QP에 실제로 들어간 상태다
float64 e_y_predicted
float64 e_psi_predicted
float64 v

# 목표 속도. in은 토픽으로 받은 값, used는 fail-safe와 정지 구간을 반영해 QP에 넣은 값
float64 v_ref_in
float64 v_ref_used
float64 v_ref_age

# 실제로 낸 명령
float64 speed_cmd
float64 steering_cmd
float64 accel_cmd

# 솔버
bool solved
int32 solver_status
int32 iterations
float64 solve_time_ms
int32 solve_fail_count

# 소프트 제약(횡오차)
bool slack_used
float64 slack_max
float64 e_y_limit

# 입력 상태
float64 pose_age
float64 confidence
float64 confidence_age
bool confidence_stale
float64 distance
bool has_distance

# 예측 궤적. 상태는 N+1개, 입력은 N개다
float64[] pred_e_y
float64[] pred_e_psi
float64[] pred_v
float64[] pred_delta
float64[] pred_a
