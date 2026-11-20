# AMCL Quality 후보 신호. Confidence로 바꾸기 전의 원래 값이며 제어기는 쓰지 않는다.
# 어떤 후보를 Phase 5 primary로 쓸지는 config/phase5_criteria.yaml에서 결과를 보기 전에 정한다.
# header.stamp는 입력 /amcl_pose의 시각이다(재생 분석에서 같은 시각축을 쓰려고).
Header header
# 위치 2x2 공분산의 최대 고유값 std(m). Confidence가 쓰는 값과 같다.
float64 sigma_xy
# yaw std(rad)
float64 sigma_yaw
# 위치 공분산을 복도 축으로 나눈 std(m). along은 진행 방향, cross는 좌우.
float64 sigma_along
float64 sigma_cross
# /particlecloud 균등 가중 분포. 파티클을 아직 못 받았으면 count 0, 나머지 nan.
int32 particle_count
float64 spread_along
float64 spread_cross
float64 spread_yaw
# 마지막 파티클 메시지가 이 pose보다 얼마나 오래됐는지(s). 못 받았으면 -1.
float64 cloud_age
# AMCL pose의 복도 중심선 기준 좌우 위치(m, 진행 방향 왼쪽 +). /scan_raw 벽 맞춤과 비교하는 분석용이다.
float64 lateral
