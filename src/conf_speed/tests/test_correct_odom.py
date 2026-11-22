# -*- coding: utf-8 -*-
"""tools/correct_odom.py의 순수 함수 단위 테스트. ROS master와 bag이 필요 없다."""
from __future__ import division

import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'tools'))
sys.path.insert(0, os.path.join(PKG, 'src'))

import correct_odom as C  # noqa: E402
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import validate_zones  # noqa: E402

DIST = {'max_step_m': 0.5, 'min_speed': 0.02}
# car_vesc.yaml과 같은 값. 서보 0.5304가 조향 0이다.
SERVO_GAIN, SERVO_OFFSET = -1.2135, 0.5304


def straight(erpm, dur=10.0, hz=50.0, gain=7630.0, servo=SERVO_OFFSET):
    n = int(dur * hz)
    core = [(i / hz, erpm) for i in range(n)]
    cmd = [(i / hz, servo) for i in range(n)]
    return C.integrate(core, cmd, gain, 0.0, -1.0, SERVO_GAIN, SERVO_OFFSET, 0.33, 0.21, DIST)


class IntegrateTest(unittest.TestCase):
    def test_forward_is_negative_erpm(self):
        traj = straight(-3815.0)
        self.assertGreater(traj.x[-1], 0.0)
        self.assertAlmostEqual(traj.v[0], 0.5, places=6)

    def test_distance_matches_gain(self):
        # 10초 동안 0.5 m/s면 5 m다. gain이 바뀌면 거리도 그 비율로 바뀐다.
        traj = straight(-3815.0, dur=10.0)
        self.assertAlmostEqual(traj.s[-1], 5.0, delta=0.12)
        half = straight(-3815.0, dur=10.0, gain=2 * 7630.0)
        self.assertAlmostEqual(half.s[-1], 2.5, delta=0.06)

    def test_zero_steering_keeps_yaw(self):
        traj = straight(-3815.0)
        self.assertAlmostEqual(traj.yaw[-1], 0.0, places=9)
        self.assertAlmostEqual(abs(traj.y[-1]), 0.0, places=9)

    def test_one_sided_steering_accumulates_yaw(self):
        """2026-11-20 bag에서 본 문제. 한쪽 조향이 계속 들어가면 yaw가 크게 쌓인다."""
        traj = straight(-3815.0, dur=100.0, servo=SERVO_OFFSET - 0.0121)
        delta = (SERVO_OFFSET - 0.0121 - SERVO_OFFSET) / SERVO_GAIN
        self.assertGreater(delta, 0.0)
        # 50 m를 delta로 돌면 yaw = tan(delta)/L * s 다.
        self.assertAlmostEqual(traj.yaw[-1], math.tan(delta) / 0.33 * traj.s[-1], delta=0.1)
        self.assertGreater(traj.yaw[-1], 1.0)

    def test_reverse_lowers_distance(self):
        traj = straight(3815.0, dur=5.0)
        self.assertLess(traj.x[-1], 0.0)
        self.assertLess(traj.s[-1], 0.0)

    def test_steering_is_clipped(self):
        # 서보가 한계를 넘어도 max_steering으로 자른다(ackermann_to_vesc 안전망과 같은 값).
        traj = straight(-3815.0, dur=5.0, servo=0.0)
        self.assertLessEqual(abs(traj.wz[0]), abs(0.5 * math.tan(0.21) / 0.33) + 1e-9)

    def test_time_gap_is_skipped(self):
        # 기록이 끊긴 구간(2초 공백)은 이동으로 보지 않는다.
        core = [(0.0, -3815.0), (0.02, -3815.0), (2.5, -3815.0), (2.52, -3815.0)]
        cmd = [(0.0, SERVO_OFFSET)]
        traj = C.integrate(core, cmd, 7630.0, 0.0, -1.0, SERVO_GAIN, SERVO_OFFSET, 0.33, 0.21, DIST)
        self.assertLess(traj.s[-1], 0.05)


class TrajectoryTest(unittest.TestCase):
    def test_at_interpolates_and_clamps(self):
        traj = straight(-3815.0, dur=4.0)
        mid = traj.at(2.0)
        self.assertAlmostEqual(mid[0], 1.0, delta=0.03)
        self.assertAlmostEqual(traj.at(-5.0)[0], traj.x[0], places=9)
        self.assertAlmostEqual(traj.at(1e6)[0], traj.x[-1], places=9)

    def test_quaternion_roundtrip(self):
        for yaw in (-2.0, -0.3, 0.0, 0.5, 3.0):
            qx, qy, qz, qw = C.yaw_to_quat(yaw)

            class Q(object):
                pass
            q = Q()
            q.x, q.y, q.z, q.w = qx, qy, qz, qw
            self.assertAlmostEqual(C.quat_to_yaw(q), yaw, places=9)


class ShiftCourseTest(unittest.TestCase):
    """bag마다 "녹화 전 이동 거리"만큼 당긴 구간 경계."""

    def setUp(self):
        self.path = os.path.join(PKG, 'config', 'course.yaml')
        self.base = load_course(self.path)['zones']

    def test_zero_shift_is_identity(self):
        unused, zones = C.shift_course(self.path, 0.0)
        for name in C.SEQUENCE:
            self.assertAlmostEqual(zones[name][0], self.base[name][0], places=6)
            self.assertAlmostEqual(zones[name][1], self.base[name][1], places=6)

    def test_boundaries_move_by_pre_move(self):
        pre = 2.228
        unused, zones = C.shift_course(self.path, pre)
        # 열화 구간은 정확히 pre_move만큼 당겨진다(맵 위 위치는 그대로라는 뜻이다).
        self.assertAlmostEqual(zones['degradation'][0], self.base['degradation'][0] - pre, places=5)
        self.assertAlmostEqual(zones['degradation'][1], self.base['degradation'][1] - pre, places=5)
        self.assertAlmostEqual(zones['stop'][1], self.base['stop'][1] - pre, places=5)

    def test_accel_is_shortened_not_shifted(self):
        # validate_zones가 accel이 s=0에서 시작할 것을 요구한다.
        unused, zones = C.shift_course(self.path, 2.228)
        self.assertEqual(zones['accel'][0], 0.0)
        self.assertEqual(zones['start_zone'][1], 0.0)
        self.assertAlmostEqual(zones['accel'][1], self.base['accel'][1] - 2.228, places=5)
        validate_zones(zones)

    def test_all_measured_pre_moves_validate(self):
        for pre in (0.876, 0.977, 1.296, 2.015, 2.110, 2.228):
            unused, zones = C.shift_course(self.path, pre)
            validate_zones(zones)
            self.assertGreater(zones['degradation'][0], 0.0)

    def test_pre_move_past_accel_is_rejected(self):
        self.assertRaises(ValueError, C.shift_course, self.path, 99.0)

    def test_note_records_pre_move(self):
        course, unused = C.shift_course(self.path, 1.296)
        self.assertAlmostEqual(course['_corrected']['pre_move_m'], 1.296, places=4)


if __name__ == '__main__':
    unittest.main()
