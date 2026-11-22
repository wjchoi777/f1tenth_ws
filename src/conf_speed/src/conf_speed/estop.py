# -*- coding: utf-8 -*-
u"""전방 비상 정지 판정. ROS에 의존하지 않아서 단위 테스트에서 그대로 쓴다.

왜 따로 만드는가: 기존 d_min_node.py는 270도 전체의 최소 거리를 낸다. 복도 반폭이 약 1.44m라
측면 벽이 항상 가까워서 그 값을 비상 정지에 쓰면 계속 걸린다. d_min은 안전 지표(분석용)로
그대로 두고, 비상 정지는 전방 직사각형 구역만 보는 이 판정을 쓴다.

입력은 반드시 masking 안 된 /scan_raw다. /scan_loc을 쓰면 열화로 지워진 빔 때문에 장애물이
안 보여서, 열화 조건에서 안전망이 약해진다. 비상 정지는 실험 조건과 무관해야 한다.

구역은 laser frame 기준 직사각형이다. 조향을 따라 휘게 하지 않는다. 조향 명령이 틀렸을 때
구역도 같이 틀려서 안전망이 같이 무너지면 안 되기 때문이다.
"""
from __future__ import division

import math

# 비상 정지 이유. 기록 토픽에 이 문자열이 그대로 들어간다.
REASON_NONE = ''
REASON_OBSTACLE = 'obstacle'
REASON_SCAN_LOST = 'scan_lost'
REASON_STARTUP = 'startup'


def stopping_distance(speed, cfg):
    u"""현재 속도에서 필요한 전방 여유(m). 반응 거리 + 제동 거리 + 고정 여유.

    고정 여유가 0이 아니라서 정지 상태에서도 구역이 0이 되지 않는다. 코 앞에 물체가 있는데
    속도가 0이라서 해제되는 일을 막는다.
    """
    speed = max(0.0, float(speed))
    decel = float(cfg['decel'])
    if decel <= 0.0:
        raise ValueError('decel은 0보다 커야 한다')
    return speed * float(cfg['reaction_time']) + speed * speed / (2.0 * decel) + float(cfg['margin'])


def zone_bounds(speed, cfg):
    u"""(x_min, x_max, half_width). laser frame 기준 직사각형. x는 전방, y는 왼쪽."""
    x_min = float(cfg['front_offset'])
    half_width = float(cfg['car_width']) / 2.0 + float(cfg['lateral_margin'])
    if half_width <= 0.0:
        raise ValueError('구역 반폭이 0 이하다')
    return x_min, x_min + stopping_distance(speed, cfg), half_width


def beam_angle_limit(x_min, half_width):
    u"""구역에 들어갈 수 있는 빔의 최대 |각도|(rad).

    x >= x_min이고 |y| <= half_width인 점만 보면 되므로, 그보다 바깥 각도의 빔은 계산에서 뺀다.
    270도 빔 1081개를 매 scan 전부 도는 것은 Jetson Nano에서 낭비다.
    """
    if x_min <= 0.0:
        # 구역이 라이다 원점을 포함하면 각도를 좁힐 근거가 없다. 전부 본다.
        return math.pi
    return math.atan2(half_width, x_min)


def scan_zone(ranges, angle_min, angle_increment, range_min, range_max,
              x_min, x_max, half_width):
    u"""전방 구역 안의 유효 빔 수와 최소 거리를 돌려준다.

    반환: (beams, min_range). 구역 안에 유효 빔이 없으면 min_range는 nan이다.
    무반사(inf/nan)와 센서 범위 밖 값은 장애물로 보지 않는다. 무반사는 "멀다"는 뜻이다.
    """
    limit = beam_angle_limit(x_min, half_width)
    beams = 0
    best = float('nan')
    for i, r in enumerate(ranges):
        angle = angle_min + i * angle_increment
        if angle < -limit or angle > limit:
            continue
        if math.isnan(r) or math.isinf(r) or r < range_min or r > range_max:
            continue
        x = r * math.cos(angle)
        if x < x_min or x > x_max:
            continue
        if abs(r * math.sin(angle)) > half_width:
            continue
        beams += 1
        if math.isnan(best) or r < best:
            best = r
    return beams, best


class ForwardEstop(object):
    u"""전방 비상 정지 래치. 자동으로 풀리지 않는다.

    걸리는 조건(하나라도 맞으면): 구역 안에 유효 빔이 min_beams개 이상, scan이 끊김.
    라이다를 한 번도 못 받은 상태에서도 걸린 채로 시작한다(센서를 모르는 채로 달리지 않는다).

    해제는 사람이 한다. try_reset()이 유일한 경로이고, 노드에서는 /safety/estop_reset 서비스와
    start_trial.py의 trial 시작이 이것을 부른다.

    자동 해제를 두지 않는 이유:
      - 현장에서 사람이 비키는 순간 차가 스스로 재출발하면 위험하다.
      - pilot 규칙상 비상 정지가 발동한 trial은 실패로 끝나야 한다. 자동으로 풀려서 주행이
        이어지면 그 trial이 실패인지 아닌지가 흐려진다.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.min_beams = int(cfg['min_beams'])
        if self.min_beams < 1:
            raise ValueError('min_beams는 1 이상이어야 한다')
        self.scan_timeout = float(cfg['scan_timeout'])
        if self.scan_timeout <= 0.0:
            raise ValueError('scan_timeout은 0보다 커야 한다')
        self.latched = True
        self.reason = REASON_STARTUP
        # 걸린 시각과 해제 횟수. 기록용이다(어느 trial에서 몇 번 걸렸는지).
        self.latched_at = None
        self.resets = 0

    def update(self, now, beams, scan_age):
        u"""한 주기 진행. (latched, reason) 반환. 여기서는 절대 풀지 않는다.

        beams: 구역 안 유효 빔 수. scan_age: 마지막 scan의 나이(s). 없으면 None.
        """
        if self.is_blocked(beams, scan_age):
            reason = (REASON_SCAN_LOST if self._scan_lost(scan_age) else REASON_OBSTACLE)
            if not self.latched or self.reason != reason:
                self.latched = True
                self.reason = reason
                self.latched_at = now
            elif self.latched_at is None:
                self.latched_at = now
        return self.latched, self.reason

    def _scan_lost(self, scan_age):
        return scan_age is None or scan_age > self.scan_timeout

    def is_blocked(self, beams, scan_age):
        u"""지금 해제를 막는 원인이 있는가. 해제 요청을 받아들일지 판단하는 데도 쓴다."""
        return self._scan_lost(scan_age) or beams >= self.min_beams

    def try_reset(self, now, beams, scan_age):
        u"""해제 요청. (성공, 메시지) 반환.

        전방 구역에 장애물이 있거나 scan이 끊긴 상태에서는 해제하지 않는다. 원인을 그대로 둔 채
        풀면 다음 주기에 다시 걸리고, 그 사이에 명령이 한 번 나갈 수 있다.
        """
        if self._scan_lost(scan_age):
            return False, 'scan이 끊겨 있어 해제하지 않는다 (나이 %s)' % (
                'none' if scan_age is None else '%.3fs' % scan_age)
        if beams >= self.min_beams:
            return False, '전방 구역에 장애물이 있어 해제하지 않는다 (빔 %d >= %d)' % (
                beams, self.min_beams)
        if not self.latched:
            return True, '이미 해제 상태다'
        self.latched = False
        self.reason = REASON_NONE
        self.latched_at = None
        self.resets += 1
        return True, '해제했다 (누적 %d회)' % self.resets
