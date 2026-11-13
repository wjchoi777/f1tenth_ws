# -*- coding: utf-8 -*-
"""Confidence 계산과 속도 정책. 노드와 분석 도구가 같은 함수를 써서 로그로 재계산할 수 있게 한다."""
from __future__ import division

import math

CONDITIONS = ('B0', 'B1', 'P')


def clip(value, lo, hi):
    return max(lo, min(hi, value))


def sigmas_from_covariance(cov):
    """AMCL 6x6 공분산(행 우선 36개)에서 위치 최대 표준편차와 yaw 표준편차를 뽑는다.

    위치는 x/y 중 큰 쪽이 아니라 2x2 공분산의 최대 고유값을 쓴다. 복도 방향이 축과
    어긋나도 가장 불확실한 방향을 놓치지 않기 위함이다.
    """
    a, b, c = cov[0], cov[1], cov[7]
    half_trace = (a + c) / 2.0
    radius = math.sqrt(((a - c) / 2.0) ** 2 + b * b)
    return math.sqrt(max(half_trace + radius, 0.0)), math.sqrt(max(cov[35], 0.0))


def linear_score(sigma, good, bad):
    # good 이하이면 1, bad 이상이면 0, 사이는 선형. 매핑을 단순하게 두어 해석과 동결을 쉽게 한다.
    if bad <= good:
        raise ValueError('bad must be larger than good')
    return clip(1.0 - (sigma - good) / (bad - good), 0.0, 1.0)


def raw_confidence(sigma_xy, sigma_yaw, cfg):
    # 위치와 방향 중 나쁜 쪽을 따른다. 한쪽만 좋아도 안전하다고 보지 않기 위함이다.
    return min(linear_score(sigma_xy, cfg['sigma_xy_good'], cfg['sigma_xy_bad']),
               linear_score(sigma_yaw, cfg['sigma_yaw_good'], cfg['sigma_yaw_bad']))


class EmaFilter(object):
    """시간 상수 기반 1차 필터. 제어 주기가 흔들려도 같은 시간 응답을 내기 위해 dt로 계수를 정한다."""

    def __init__(self, tau, initial=0.0):
        if tau < 0:
            raise ValueError('tau must be non-negative')
        self.tau = tau
        self.value = initial
        self.last_t = None

    def update(self, x, t):
        if self.last_t is None or self.tau == 0:
            self.value = x
        else:
            dt = max(t - self.last_t, 0.0)
            alpha = 1.0 - math.exp(-dt / self.tau)
            self.value += alpha * (x - self.value)
        self.last_t = t
        return self.value


def target_speed(condition, confidence, cfg):
    """조건별 클리핑 전 목표 속도. 세 조건은 이 함수만 다르고 조향은 같다."""
    if condition == 'B0':
        return cfg['v_nominal']
    if condition == 'B1':
        if cfg.get('v_b1') is None:
            raise ValueError('B1 speed is not calibrated')
        return cfg['v_b1']
    if condition == 'P':
        return cfg['v_min'] + (cfg['v_nominal'] - cfg['v_min']) * clip(confidence, 0.0, 1.0)
    raise ValueError('Unknown condition: %s' % condition)


def limit_command(speed, steering, cfg):
    """최저 속도와 조향 클리핑. 하위 노드가 아니라 여기서만 한다(로그 명령 = 실제 명령)."""
    return (clip(speed, cfg['v_min'], cfg['v_max']),
            clip(steering, -cfg['max_steering'], cfg['max_steering']))


def d_min_of_scan(ranges, angle_min, angle_increment, range_min, range_max, lo, hi):
    """laser frame 각도 [lo, hi] 안의 유효 빔 최소 거리. 무반사(inf/nan)와 범위 밖 값은 뺀다."""
    best, best_angle, valid = float('nan'), float('nan'), 0
    for i, r in enumerate(ranges):
        angle = angle_min + i * angle_increment
        if angle < lo or angle > hi:
            continue
        if math.isnan(r) or math.isinf(r) or r < range_min or r > range_max:
            continue
        valid += 1
        if math.isnan(best) or r < best:
            best, best_angle = r, angle
    return best, best_angle, valid
