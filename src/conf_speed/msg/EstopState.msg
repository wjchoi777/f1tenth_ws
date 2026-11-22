# 전방 비상 정지 상태 기록. 왜 걸렸는지와 그때 구역이 어땠는지를 같이 남긴다.
# 구역은 laser frame 직사각형이고 길이가 속도에 비례하므로, 속도와 구역을 같이 봐야 판정을 재현할 수 있다.
Header header

# /safety/estop으로 낸 값과 같다
bool latched
# '' | startup | obstacle | scan_lost
string reason

# 구역 안 유효 빔 수와 최소 거리(m). 유효 빔이 없으면 min_range는 NaN
int32 beams_in_zone
float32 min_range
# 걸린 판정 기준(min_beams). 설정을 바꿨을 때 bag만 보고 알 수 있게 같이 남긴다
int32 min_beams

# 이 주기에 쓴 구역(laser frame, m)
float32 zone_x_min
float32 zone_x_max
float32 zone_half_width

# 해제된 횟수(노드가 뜬 뒤 누적). 어느 trial에서 몇 번 걸렸는지 bag만 보고 알 수 있게 남긴다
int32 resets

# 판정에 쓴 입력
float32 speed
# 마지막 scan의 나이(s). 한 번도 못 받았으면 -1
float32 scan_age
