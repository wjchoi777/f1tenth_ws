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
    u"""전방 비상 정지 래치.

    걸리는 조건(하나라도 맞으면): 구역 안에 유효 빔이 min_beams개 이상, scan이 끊김.
    해제 조건(전부 맞아야 함): hold_s가 지났고, 장애물이 없고, scan이 살아 있고, 속도가 0에 가깝다.

    속도 조건을 두는 이유: 달리는 중에 장애물이 시야에서 사라졌다고 바로 풀면(예: 빔이 잠깐
    튀었을 때) 그대로 다시 가속한다. 사람이 상황을 확인할 수 있도록 멈춘 뒤에만 푼다.
    """

    def __init__(self, cfg):
        self.cfg = cfg
        self.min_beams = int(cfg['min_beams'])
        if self.min_beams < 1:
            raise ValueError('min_beams는 1 이상이어야 한다')
        self.hold_s = float(cfg['hold_s'])
        self.release_speed = float(cfg['release_speed'])
        self.scan_timeout = float(cfg['scan_timeout'])
        if self.scan_timeout <= 0.0:
            raise ValueError('scan_timeout은 0보다 커야 한다')
        # 라이다를 한 번도 못 받은 상태에서는 걸린 채로 시작한다. 센서를 모르는 채로 달리지 않는다.
        self.latched = True
        self.reason = REASON_STARTUP
        self.latched_at = None

    def update(self, now, beams, scan_age, speed):
        u"""한 주기 진행. (latched, reason) 반환.

        beams: 구역 안 유효 빔 수. scan_age: 마지막 scan의 나이(s). 없으면 None.
        """
        if self.latched_at is None:
            self.latched_at = now

        scan_lost = scan_age is None or scan_age > self.scan_timeout
        obstacle = beams >= self.min_beams

        if scan_lost:
            self._latch(now, REASON_SCAN_LOST)
        elif obstacle:
            self._latch(now, REASON_OBSTACLE)
        elif self.latched:
            held = now - self.latched_at >= self.hold_s
            stopped = abs(float(speed)) <= self.release_speed
            if held and stopped:
                self.latched = False
                self.reason = REASON_NONE
        return self.latched, self.reason

    def _latch(self, now, reason):
        # 이미 걸려 있어도 유지 시간을 다시 센다. 원인이 계속 있는 동안은 풀리지 않아야 한다.
        self.latched = True
        self.reason = reason
        self.latched_at = now
