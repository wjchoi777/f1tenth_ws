# -*- coding: utf-8 -*-
"""복도 직선 편도 trial 운영에 쓰는 순수 함수. ROS master 없이 테스트할 수 있게 rospy를 쓰지 않는다."""
from __future__ import division

import math
import os

import yaml


def load_yaml(path):
    with open(os.path.expanduser(path)) as f:
        return yaml.safe_load(f)


def yaw_from_quaternion(x, y, z, w):
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def wrap_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def initialpose_values(start_pose, cov_xy, cov_yaw):
    """/initialpose 메시지에 넣을 값. 메시지 생성은 호출하는 쪽에서 한다(테스트에서 rospy를 피하려고)."""
    x, y, yaw = [float(v) for v in start_pose]
    cov = [0.0] * 36
    # PoseWithCovariance는 (x, y, z, roll, pitch, yaw) 6x6 행렬이다. AMCL은 x, y, yaw 대각만 쓴다.
    cov[0] = float(cov_xy)
    cov[7] = float(cov_xy)
    cov[35] = float(cov_yaw)
    return dict(x=x, y=y, qz=math.sin(yaw / 2.0), qw=math.cos(yaw / 2.0), covariance=cov)


def pose_error(start_pose, x, y, yaw):
    dx, dy = x - start_pose[0], y - start_pose[1]
    return math.hypot(dx, dy), abs(wrap_angle(yaw - start_pose[2]))


class DistanceAccumulator(object):
    """출발점 리셋 이후 차가 진행 방향으로 움직인 거리 s를 오도메트리로 누적한다.

    열화 구간과 정지 판정에 쓸 값이라 localization pose를 쓰지 않는다. masking이 판정 입력을 바꾸는
    순환을 피하기 위해서다. 후진하면 s가 줄어든다(경계를 다시 넘는 경우를 기록에서 구분하려고).
    """

    def __init__(self, max_step, min_speed):
        self.max_step = max_step
        self.min_speed = min_speed
        self.reset()

    def reset(self):
        self.s = 0.0
        self.travel = 0.0
        self.prev = None
        self.skipped = 0

    def update(self, x, y, vx):
        if self.prev is None:
            self.prev = (x, y)
            return self.s
        step = math.hypot(x - self.prev[0], y - self.prev[1])
        self.prev = (x, y)
        if step > self.max_step:
            # 오도메트리 노드 재시작이나 위치 재설정이다. 실제 주행이 아니므로 더하지 않고 기록만 한다.
            self.skipped += 1
            return self.s
        if abs(vx) < self.min_speed:
            # 정지 중 위치 잡음은 부호를 정할 수 없어서 버린다. 차를 들 때 바퀴가 돌아도 이 경우가 많다.
            return self.s
        self.s += step if vx > 0 else -step
        self.travel += step
        return self.s


def zone_of(s, zones, degradation):
    """기록과 화면 표시용 구간 이름. 판정 로직(열화, 정지)은 다음 작업에서 이 경계를 쓴다."""
    if s <= 0.0:
        return 'start'
    if s < zones['accel_end']:
        return 'accel'
    if s < zones['measure_end']:
        if degradation['s_start'] <= s < degradation['s_end']:
            return 'measure_degradation'
        return 'measure'
    if s < zones['stop_end']:
        return 'stop'
    return 'beyond_stop'


def validate_zones(zones, degradation):
    order = [0.0, zones['accel_end'], degradation['s_start'], degradation['s_end'],
             zones['measure_end'], zones['stop_end']]
    if zones['start_zone_length'] <= 0:
        raise ValueError('start_zone_length must be positive')
    if any(b < a for a, b in zip(order, order[1:])) or not order[1] > 0:
        raise ValueError('zones must satisfy 0 < accel_end <= s_start < s_end <= measure_end < stop_end')
    if not degradation['s_start'] < degradation['s_end'] or not zones['measure_end'] < zones['stop_end']:
        raise ValueError('degradation and stop zones must have positive length')
