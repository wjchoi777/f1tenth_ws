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


SEQUENCE = ('accel', 'entry', 'degradation', 'recovery', 'stop')


def zone_of(s, zones):
    """기록과 화면 표시용 구간 이름. 겹치는 구간(열화 안의 S자)은 '+'로 잇는다.

    판정 로직(열화, 정지)은 다음 작업에서 같은 경계를 쓴다.
    """
    names = [name for name in ('start_zone',) + SEQUENCE + ('chicane',)
             if name in zones and zones[name][0] <= s < zones[name][1]]
    if names:
        return '+'.join(names)
    return 'beyond_stop' if s >= zones['stop'][1] else 'outside'


def validate_zones(zones):
    """course.yaml의 zones: 출발 구역은 s=0에서 끝나고, 가속→진입→열화→회복→정지가 빈틈없이 이어진다."""
    for name in ('start_zone',) + SEQUENCE:
        a, b = zones[name]
        if not b > a:
            raise ValueError('zone %s must have positive length' % name)
    if zones['start_zone'][1] != 0.0 or zones['accel'][0] != 0.0:
        raise ValueError('start_zone must end and accel must start at s = 0')
    for prev, cur in zip(SEQUENCE, SEQUENCE[1:]):
        if abs(zones[prev][1] - zones[cur][0]) > 1e-9:
            raise ValueError('zone %s must start where %s ends' % (cur, prev))
    if 'chicane' in zones:
        d, c = zones['degradation'], zones['chicane']
        if not d[0] <= c[0] < c[1] <= d[1]:
            raise ValueError('zone chicane must lie inside degradation')


def load_trial_config(path, pkg):
    """trial.yaml을 읽고 course.yaml의 출발점과 구간을 붙인다. 코스 기하는 course.yaml 한 곳에만 둔다."""
    from conf_speed.course import load_course
    cfg = load_yaml(path)
    course = load_course(os.path.join(pkg, cfg['course_file']))
    validate_zones(course['zones'])
    cfg['course'] = course
    cfg['start_pose'] = course['start_pose']
    return cfg


class DegradationTrigger(object):
    """주행 거리 s로 열화 레벨을 정한다. trial마다 열화 구간을 한 번만 켠다.

    구간 판정에 localization pose를 쓰지 않는 이유는 masking이 판정 입력을 바꾸는 순환을 피하려는 것이다.
    한 번 구간 끝을 지나면(done) s가 잡음이나 후진으로 다시 구간 안에 들어와도 다시 켜지 않는다.
    trial 하나에 열화 노출이 정확히 한 번이어야 조건 간 비교가 같아지기 때문이다. 거리 리셋 때 처음 상태로 돌아간다.
    """

    def __init__(self, zone, active_level, inactive_level):
        if not zone[1] > zone[0]:
            raise ValueError('degradation zone must have positive length')
        self.zone = (float(zone[0]), float(zone[1]))
        self.active = active_level
        self.inactive = inactive_level
        self.reset()

    def reset(self):
        self.inside = False
        self.done = False
        self.entries = 0

    def update(self, s):
        """현재 s에서 낼 레벨. 경계는 [시작, 끝)이다(zone_of와 같다)."""
        inside = (not self.done) and self.zone[0] <= s < self.zone[1]
        if inside and not self.inside:
            self.entries += 1
        if self.inside and not inside and s >= self.zone[1]:
            self.done = True
        self.inside = inside
        return self.active if inside else self.inactive
