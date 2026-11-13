# Confidence는 실제 위치 오차가 아니라 속도 제어용 지표다.
Header header
# 필터를 거친 최종 값 [0, 1]. 제어기는 이 값만 쓴다.
float64 confidence
# 필터 전 값 [0, 1]. 입력이 끊기면 0이다.
float64 raw
# AMCL 공분산에서 뽑은 원래 품질 신호. 같은 로그로 재계산할 수 있게 함께 남긴다.
float64 sigma_xy
float64 sigma_yaw
# 마지막 AMCL pose의 나이(s). 아직 한 번도 못 받았으면 -1.
float64 pose_age
bool stale
