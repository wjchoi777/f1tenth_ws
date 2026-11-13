#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ROS master 없이 도는 순수 함수 테스트. python src/conf_speed/tests/test_logic.py"""
from __future__ import division, print_function

import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed import logic  # noqa: E402
from conf_speed.path import LapCounter, LoopPath, in_segment, pure_pursuit  # noqa: E402

CFG = dict(v_nominal=2.0, v_min=1.0, v_max=2.0, v_b1=1.5, max_steering=0.21)
CONF = dict(sigma_xy_good=0.05, sigma_xy_bad=0.30, sigma_yaw_good=0.03, sigma_yaw_bad=0.15)


def square(side=10.0, step=0.1):
    xs, ys = [], []
    n = int(side / step)
    for k in range(n):
        xs.append(k * step); ys.append(0.0)
    for k in range(n):
        xs.append(side); ys.append(k * step)
    for k in range(n):
        xs.append(side - k * step); ys.append(side)
    for k in range(n):
        xs.append(0.0); ys.append(side - k * step)
    return LoopPath(xs, ys)


class LogicTest(unittest.TestCase):
    def test_speed_policy(self):
        self.assertEqual(logic.target_speed('B0', 0.0, CFG), 2.0)
        self.assertEqual(logic.target_speed('B1', 0.0, CFG), 1.5)
        self.assertEqual(logic.target_speed('P', 0.0, CFG), 1.0)
        self.assertEqual(logic.target_speed('P', 1.0, CFG), 2.0)
        self.assertAlmostEqual(logic.target_speed('P', 0.5, CFG), 1.5)
        # 범위를 벗어난 Confidence도 [0, 1]로 자른다.
        self.assertEqual(logic.target_speed('P', 7.0, CFG), 2.0)
        with self.assertRaises(ValueError):
            logic.target_speed('B1', 0.0, dict(CFG, v_b1=None))

    def test_limits(self):
        self.assertEqual(logic.limit_command(0.2, 0.5, CFG), (1.0, 0.21))
        self.assertEqual(logic.limit_command(3.0, -0.5, CFG), (2.0, -0.21))
        self.assertEqual(logic.limit_command(1.5, 0.1, CFG), (1.5, 0.1))

    def test_confidence_mapping(self):
        self.assertEqual(logic.raw_confidence(0.01, 0.01, CONF), 1.0)
        self.assertEqual(logic.raw_confidence(0.5, 0.01, CONF), 0.0)
        self.assertEqual(logic.raw_confidence(0.01, 0.5, CONF), 0.0)
        self.assertAlmostEqual(logic.raw_confidence(0.175, 0.0, CONF), 0.5)

    def test_sigma_uses_largest_direction(self):
        cov = [0.0] * 36
        # x/y 축과 45도 어긋난 길쭉한 분포: 대각 성분만 보면 과소평가된다.
        cov[0] = cov[7] = 0.05
        cov[1] = cov[6] = 0.04
        cov[35] = 0.0004
        sxy, syaw = logic.sigmas_from_covariance(cov)
        self.assertAlmostEqual(sxy, math.sqrt(0.09))
        self.assertAlmostEqual(syaw, 0.02)

    def test_ema(self):
        f = logic.EmaFilter(0.3)
        self.assertEqual(f.update(1.0, 0.0), 1.0)
        f = logic.EmaFilter(0.3, initial=0.0)
        f.update(0.0, 0.0)
        value = f.update(1.0, 0.3)
        self.assertAlmostEqual(value, 1.0 - math.exp(-1.0))

    def test_d_min(self):
        nan, inf = float('nan'), float('inf')
        ranges = [5.0, nan, inf, 0.5, 0.01, 3.0]
        d, angle, valid = logic.d_min_of_scan(ranges, -1.0, 0.4, 0.06, 30.0, -10, 10)
        self.assertEqual((d, valid), (0.5, 3))
        self.assertAlmostEqual(angle, 0.2)
        d, angle, valid = logic.d_min_of_scan([nan, inf], 0.0, 0.1, 0.06, 30.0, -1, 1)
        self.assertTrue(math.isnan(d))
        self.assertEqual(valid, 0)


class PathTest(unittest.TestCase):
    def test_length_and_progress(self):
        path = square()
        self.assertAlmostEqual(path.length, 40.0)
        i = path.nearest(5.0, 0.3)
        self.assertAlmostEqual(path.progress(5.0, 0.3, i), 5.0)
        self.assertAlmostEqual(path.cross_track(5.0, 0.3, i), 0.3)
        for a, b in zip(path.point_at(45.0), path.point_at(5.0)):
            self.assertAlmostEqual(a, b)

    def test_segment_wrap(self):
        self.assertTrue(in_segment(5.0, 3.0, 8.0, 40.0))
        self.assertFalse(in_segment(9.0, 3.0, 8.0, 40.0))
        self.assertTrue(in_segment(39.0, 38.0, 2.0, 40.0))
        self.assertTrue(in_segment(1.0, 38.0, 2.0, 40.0))
        self.assertFalse(in_segment(20.0, 38.0, 2.0, 40.0))

    def test_laps(self):
        lap = LapCounter(40.0)
        for s in [0, 10, 20, 30, 39.9, 0.1, 10]:
            lap.update(s)
        self.assertEqual(lap.laps, 1)
        lap.update(39.0)  # 뒤로 넘어가면 되돌린다
        self.assertEqual(lap.laps, 0)

    def test_pure_pursuit_turns_toward_path(self):
        path = square()
        i = path.nearest(5.0, 0.5)
        # 경로 왼쪽에 있고 +x를 보면 오른쪽(음수)으로 꺾어야 한다.
        steer, unused = pure_pursuit(path, 5.0, 0.5, 0.0, i, 1.0, 0.33)
        self.assertLess(steer, 0.0)
        steer, unused = pure_pursuit(path, 5.0, -0.5, 0.0, i, 1.0, 0.33)
        self.assertGreater(steer, 0.0)
        steer, unused = pure_pursuit(path, 5.0, 0.0, 0.0, i, 1.0, 0.33)
        self.assertAlmostEqual(steer, 0.0)


if __name__ == '__main__':
    unittest.main()
