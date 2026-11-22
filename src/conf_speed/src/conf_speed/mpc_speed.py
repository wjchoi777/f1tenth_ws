# -*- coding: utf-8 -*-
u"""MPC 목표 속도(v_ref) 계산. ROS에 의존하지 않아서 단위 테스트에서 그대로 쓴다.

세 조건의 차이는 목표 속도 함수 하나뿐이다(docs/experiment_design.md 1.3).
  B0: v_base 고정. Confidence를 쓰지 않는다
  B1: 보정된 고정 속도 v_b1. Confidence를 쓰지 않는다
  P : v_base * f(C)를 v_min~v_max로 자른 값

MPC의 비용 가중치와 제약은 세 조건에서 완전히 같다. 이 모듈은 목표 속도만 만들고,
그 값이 MPC 노드의 v_ref 토픽으로 들어간다. 그래서 조건 간 차이를 이 노드 로그만 보고 확인할 수 있다.

Quality -> Confidence 변환 숫자는 Phase 5(M2) 이후에 정한다. f_of_c의 점들은 전부 임시값이다.
"""
from __future__ import division

CONDITIONS = ('B0', 'B1', 'P')


def f_of_c(c, points):
    u"""조각별 선형 보간. points는 (C, f) 쌍이고 C 오름차순이어야 한다.

    범위 밖은 양 끝 값으로 고정한다(외삽하지 않는다). 외삽하면 Confidence가 0이나 1 근처에서
    설정에 없는 배율이 나와 실험 숫자를 동결한 의미가 없어진다.
    """
    if not points:
        raise ValueError('f_of_c points가 비었다')
    prev_x = None
    for x, y in points:
        if prev_x is not None and x <= prev_x:
            raise ValueError('f_of_c points의 C가 오름차순이 아니다')
        if not 0.0 <= x <= 1.0:
            raise ValueError('f_of_c의 C는 0~1이어야 한다: %r' % (x,))
        if y < 0.0:
            raise ValueError('f_of_c의 f가 음수다: %r' % (y,))
        prev_x = x

    if c <= points[0][0]:
        return float(points[0][1])
    if c >= points[-1][0]:
        return float(points[-1][1])
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        if x0 <= c <= x1:
            if x1 == x0:
                return float(y1)
            return float(y0 + (y1 - y0) * (c - x0) / (x1 - x0))
    return float(points[-1][1])


def f_min(points):
    u"""가장 느린 배율. Confidence가 끊겼거나 히스테리시스가 걸렸을 때 쓴다."""
    return float(min(y for _, y in points))


class VrefShaper(object):
    u"""Confidence -> 목표 속도. 변화율 제한과 히스테리시스를 담는다."""

    def __init__(self, condition, cfg):
        if condition not in CONDITIONS:
            raise ValueError('모르는 조건: %r' % (condition,))
        self.condition = condition
        self.cfg = cfg

        v_min = float(cfg['v_min'])
        v_max = float(cfg['v_max'])
        v_base = float(cfg['v_base'])
        if not 0.0 < v_min <= v_base <= v_max:
            raise ValueError('0 < v_min <= v_base <= v_max 여야 한다')
        self.points = [(float(x), float(y)) for x, y in cfg['f_of_c']['points']]
        f_of_c(0.5, self.points)  # 잘못된 매핑이면 시작할 때 바로 실패시킨다

        self.v_b1 = cfg.get('v_b1')
        if self.v_b1 in (None, '', 'none'):
            self.v_b1 = None
        else:
            self.v_b1 = float(self.v_b1)
        # B1 속도가 보정되지 않았으면 주행 전에 멈춘다. 임의 값으로 달리면 P와의 비교가 틀어진다.
        if condition == 'B1' and self.v_b1 is None:
            raise ValueError('B1은 v_b1(보정된 고정 속도)이 있어야 한다. tools/calibrate_b1.py로 정한다')
        if self.v_b1 is not None and not v_min <= self.v_b1 <= v_max:
            raise ValueError('v_b1이 v_min~v_max 밖이다')

        self.down = float(cfg['hysteresis']['down_threshold'])
        self.up = float(cfg['hysteresis']['up_threshold'])
        self.hold_s = float(cfg['hysteresis']['hold_s'])
        if not self.down < self.up:
            raise ValueError('히스테리시스는 down_threshold < up_threshold 여야 한다')
        self.decel = float(cfg['rate_limit']['decel'])
        self.accel = float(cfg['rate_limit']['accel'])
        if self.decel <= 0.0 or self.accel <= 0.0:
            raise ValueError('변화율 제한은 0보다 커야 한다')

        self.slow_latched = False
        self.above_up_since = None
        self.v_ref = None
        self.last_t = None

    def target(self, c, confidence_ok, now):
        u"""변화율 제한 전의 목표 속도와 쓰인 배율을 돌려준다."""
        if self.condition == 'B0':
            return float(self.cfg['v_base']), None
        if self.condition == 'B1':
            return self.v_b1, None

        # Confidence가 끊기면 가장 느린 쪽으로 본다. 모르면 느리게 가는 것이 안전하다.
        if not confidence_ok:
            self.slow_latched = True
            self.above_up_since = None
            f = f_min(self.points)
            return self._clamp(float(self.cfg['v_base']) * f), f

        # 히스테리시스: 아래로는 바로 걸고, 위로는 up_threshold를 hold_s 동안 넘겨야 푼다.
        # 경계에서 Confidence가 떨릴 때 목표 속도가 왕복하면 그 자체가 위험하다.
        if c < self.down:
            self.slow_latched = True
            self.above_up_since = None
        elif self.slow_latched:
            if c > self.up:
                if self.above_up_since is None:
                    self.above_up_since = now
                elif now - self.above_up_since >= self.hold_s:
                    self.slow_latched = False
                    self.above_up_since = None
            else:
                self.above_up_since = None

        f = f_of_c(c, self.points)
        if self.slow_latched:
            # 걸려 있는 동안은 가장 느린 배율로 고정한다. 중간 구간의 비례 반응은 풀린 뒤에 살아난다.
            f = min(f, f_min(self.points))
        return self._clamp(float(self.cfg['v_base']) * f), f

    def _clamp(self, v):
        return max(float(self.cfg['v_min']), min(float(self.cfg['v_max']), v))

    def update(self, c, confidence_ok, now):
        u"""한 주기 진행. (v_ref, 상태 dict)를 돌려준다."""
        target, f = self.target(c, confidence_ok, now)
        if self.v_ref is None:
            # 출발 직후에는 변화율 제한을 걸지 않는다. 가속 구간의 가속은 MPC의 가속 한계가
            # 담당하고, 이 변화율 제한은 Confidence 변화에 대한 반응 속도를 정하는 값이다.
            self.v_ref = target
        else:
            dt = 0.0 if self.last_t is None else max(0.0, now - self.last_t)
            if target < self.v_ref:
                self.v_ref = max(target, self.v_ref - self.decel * dt)
            else:
                self.v_ref = min(target, self.v_ref + self.accel * dt)
        self.last_t = now
        return self.v_ref, dict(condition=self.condition, v_ref=self.v_ref, v_target=target,
                                f_used=f, confidence_used=None if not confidence_ok else c,
                                confidence_ok=bool(confidence_ok),
                                slow_latched=self.slow_latched)

    def reset(self):
        u"""출발(enable) 때 호출한다. 지난 trial의 값이 남아 램프가 엉키지 않게 한다."""
        self.v_ref = None
        self.last_t = None
        self.slow_latched = False
        self.above_up_since = None
