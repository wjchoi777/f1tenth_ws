#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""trial 운영 순수 함수 테스트(ROS master 불필요). python src/conf_speed/tests/test_trial.py"""
from __future__ import division, print_function

import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed.trial import (DistanceAccumulator, initialpose_values, load_trial_config,  # noqa: E402
                              pose_error, validate_zones, zone_of)

CFG = load_trial_config(os.path.join(ROOT, 'config', 'trial.yaml'), ROOT)
ZONES = CFG['course']['zones']


class DistanceTest(unittest.TestCase):
    def test_forward_and_reverse(self):
        acc = DistanceAccumulator(max_step=0.5, min_speed=0.02)
        acc.update(0.0, 0.0, 1.0)
        for k in range(1, 11):
            acc.update(0.1 * k, 0.0, 1.0)
        self.assertAlmostEqual(acc.s, 1.0)
        # 후진하면 s가 줄고, 실제 이동량(travel)은 계속 늘어난다
        acc.update(0.9, 0.0, -0.5)
        self.assertAlmostEqual(acc.s, 0.9)
        self.assertAlmostEqual(acc.travel, 1.1)

    def test_path_length_not_displacement(self):
        # 곡선을 따라가면 직선 변위보다 긴 주행 거리를 센다
        acc = DistanceAccumulator(max_step=0.5, min_speed=0.02)
        n = 100
        for k in range(n + 1):
            a = math.pi * k / n
            acc.update(math.cos(a), math.sin(a), 1.0)
        self.assertAlmostEqual(acc.s, math.pi, places=3)

    def test_jump_and_still_are_ignored(self):
        acc = DistanceAccumulator(max_step=0.5, min_speed=0.02)
        acc.update(0.0, 0.0, 1.0)
        acc.update(5.0, 0.0, 1.0)
        self.assertEqual(acc.s, 0.0)
        self.assertEqual(acc.skipped, 1)
        acc.update(5.01, 0.0, 0.0)
        self.assertEqual(acc.s, 0.0)
        acc.update(5.11, 0.0, 1.0)
        self.assertAlmostEqual(acc.s, 0.1)

    def test_reset(self):
        acc = DistanceAccumulator(max_step=0.5, min_speed=0.02)
        acc.update(0.0, 0.0, 1.0)
        acc.update(0.3, 0.0, 1.0)
        acc.reset()
        self.assertEqual((acc.s, acc.travel, acc.skipped), (0.0, 0.0, 0))
        # 리셋 직후 첫 메시지는 기준점이 되고 거리에 더하지 않는다
        acc.update(0.6, 0.0, 1.0)
        self.assertEqual(acc.s, 0.0)


class ZoneTest(unittest.TestCase):
    def test_config_is_valid(self):
        validate_zones(ZONES)
        self.assertEqual(CFG['start_pose'], CFG['course']['start_pose'])

    def test_zone_names(self):
        z = ZONES
        self.assertEqual(zone_of(-0.5, z), 'start_zone')
        self.assertEqual(zone_of(0.0, z), 'accel')
        self.assertEqual(zone_of(z['entry'][0], z), 'entry')
        self.assertEqual(zone_of(z['degradation'][0], z), 'degradation')
        if 'chicane' in z:
            self.assertEqual(zone_of(z['chicane'][0], z), 'degradation+chicane')
        self.assertEqual(zone_of(z['recovery'][0], z), 'recovery')
        self.assertEqual(zone_of(z['stop'][1], z), 'beyond_stop')

    def test_gap_is_rejected(self):
        z = dict(ZONES)
        z['recovery'] = [z['recovery'][0] + 0.5, z['recovery'][1]]
        self.assertRaises(ValueError, validate_zones, z)

    def test_chicane_outside_degradation_is_rejected(self):
        z = dict(ZONES)
        z['chicane'] = [z['degradation'][0] - 1.0, z['degradation'][1]]
        self.assertRaises(ValueError, validate_zones, z)


class InitialPoseTest(unittest.TestCase):
    def test_values(self):
        v = initialpose_values([1.0, -2.0, math.pi / 2], 0.01, 0.02)
        self.assertAlmostEqual(2 * math.atan2(v['qz'], v['qw']), math.pi / 2)
        self.assertEqual((v['covariance'][0], v['covariance'][7], v['covariance'][35]), (0.01, 0.01, 0.02))
        self.assertEqual(sum(1 for c in v['covariance'] if c), 3)

    def test_pose_error_wraps_yaw(self):
        d, dyaw = pose_error([0.0, 0.0, math.pi - 0.05], 0.3, 0.4, -math.pi + 0.05)
        self.assertAlmostEqual(d, 0.5)
        self.assertAlmostEqual(dyaw, 0.1)


if __name__ == '__main__':
    unittest.main()
