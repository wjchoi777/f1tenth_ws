#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""목표 속도(v_ref) 계산 테스트(ROS master 불필요). python src/conf_speed/tests/test_mpc_speed.py"""
from __future__ import division, print_function

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed.mpc_speed import VrefShaper, f_min, f_of_c  # noqa: E402


def cfg(**over):
    base = dict(
        v_base=2.0, v_min=1.0, v_max=2.0,
        f_of_c=dict(points=[[0.0, 0.5], [0.3, 0.5], [0.7, 1.0], [1.0, 1.0]]),
        rate_limit=dict(decel=2.0, accel=0.5),
        hysteresis=dict(down_threshold=0.4, up_threshold=0.55, hold_s=0.5),
        v_b1=None)
    base.update(over)
    return base


POINTS = cfg()['f_of_c']['points']


class TestFofC(unittest.TestCase):
    def test_piecewise_linear(self):
        self.assertAlmostEqual(0.5, f_of_c(0.0, POINTS))
        self.assertAlmostEqual(0.5, f_of_c(0.3, POINTS))
        self.assertAlmostEqual(0.75, f_of_c(0.5, POINTS))
        self.assertAlmostEqual(1.0, f_of_c(0.7, POINTS))
        self.assertAlmostEqual(1.0, f_of_c(1.0, POINTS))

    def test_does_not_extrapolate(self):
        # 범위 밖을 외삽하면 설정에 없는 배율이 나와 숫자를 동결한 의미가 없어진다.
        self.assertAlmostEqual(0.5, f_of_c(-1.0, POINTS))
        self.assertAlmostEqual(1.0, f_of_c(2.0, POINTS))

    def test_rejects_bad_points(self):
        self.assertRaises(ValueError, f_of_c, 0.5, [[0.7, 1.0], [0.3, 0.5]])
        self.assertRaises(ValueError, f_of_c, 0.5, [[0.0, 0.5], [1.5, 1.0]])
        self.assertRaises(ValueError, f_of_c, 0.5, [])

    def test_f_min(self):
        self.assertAlmostEqual(0.5, f_min(POINTS))


class TestConditions(unittest.TestCase):
    def test_b0_ignores_confidence(self):
        shaper = VrefShaper('B0', cfg())
        self.assertAlmostEqual(2.0, shaper.target(1.0, True, 0.0)[0])
        self.assertAlmostEqual(2.0, shaper.target(0.0, True, 0.0)[0])
        # Confidence가 아예 없어도 B0는 영향을 받지 않는다
        self.assertAlmostEqual(2.0, shaper.target(0.0, False, 0.0)[0])

    def test_b1_requires_calibrated_speed(self):
        # 보정 전 임의 값으로 달리면 P와의 평균 속도 비교가 틀어진다
        self.assertRaises(ValueError, VrefShaper, 'B1', cfg())
        shaper = VrefShaper('B1', cfg(v_b1=1.4))
        self.assertAlmostEqual(1.4, shaper.target(0.0, True, 0.0)[0])
        self.assertAlmostEqual(1.4, shaper.target(1.0, True, 0.0)[0])

    def test_b1_rejects_speed_outside_range(self):
        self.assertRaises(ValueError, VrefShaper, 'B1', cfg(v_b1=3.0))

    def test_unknown_condition(self):
        self.assertRaises(ValueError, VrefShaper, 'B2', cfg())

    def test_p_scales_with_confidence(self):
        self.assertAlmostEqual(2.0, VrefShaper('P', cfg()).target(1.0, True, 0.0)[0])
        self.assertAlmostEqual(2.0, VrefShaper('P', cfg()).target(0.7, True, 0.0)[0])
        self.assertAlmostEqual(2.0 * 0.875, VrefShaper('P', cfg()).target(0.6, True, 0.0)[0])
        self.assertAlmostEqual(1.0, VrefShaper('P', cfg()).target(0.0, True, 0.0)[0])

    def test_p_clamps_to_v_min(self):
        # f=0.2면 v_base*f=0.4지만 v_min 1.0으로 올린다. 2000 ERPM 아래로는 모터가 안 돈다
        shaper = VrefShaper('P', cfg(f_of_c=dict(points=[[0.0, 0.2], [1.0, 1.0]])))
        self.assertAlmostEqual(1.0, shaper.target(0.0, True, 0.0)[0])

    def test_config_validation(self):
        self.assertRaises(ValueError, VrefShaper, 'P', cfg(v_min=2.5))
        self.assertRaises(ValueError, VrefShaper, 'P', cfg(
            hysteresis=dict(down_threshold=0.6, up_threshold=0.5, hold_s=0.5)))
        self.assertRaises(ValueError, VrefShaper, 'P', cfg(
            rate_limit=dict(decel=0.0, accel=0.5)))


class TestMissingConfidence(unittest.TestCase):
    def test_uses_slowest(self):
        # 모르면 느리게 가는 것이 안전하다. C 값이 1이어도 쓰지 않는다
        shaper = VrefShaper('P', cfg())
        speed, factor = shaper.target(1.0, False, 0.0)
        self.assertAlmostEqual(1.0, speed)
        self.assertAlmostEqual(0.5, factor)
        self.assertTrue(shaper.slow_latched)


class TestHysteresis(unittest.TestCase):
    def test_latches_down_and_holds(self):
        shaper = VrefShaper('P', cfg())
        self.assertAlmostEqual(2.0, shaper.target(1.0, True, 0.0)[0])
        # down_threshold(0.4) 아래로 내려가면 바로 가장 느린 배율로 걸린다
        self.assertAlmostEqual(1.0, shaper.target(0.35, True, 1.0)[0])
        self.assertTrue(shaper.slow_latched)
        # up_threshold(0.55)를 넘겨도 hold_s(0.5s) 동안은 안 풀린다
        self.assertAlmostEqual(1.0, shaper.target(0.6, True, 1.1)[0])
        self.assertAlmostEqual(1.0, shaper.target(0.6, True, 1.4)[0])
        self.assertTrue(shaper.slow_latched)
        shaper.target(0.6, True, 1.7)
        self.assertFalse(shaper.slow_latched)
        self.assertAlmostEqual(2.0 * 0.875, shaper.target(0.6, True, 1.8)[0])

    def test_hold_timer_resets_on_dip(self):
        shaper = VrefShaper('P', cfg())
        shaper.target(0.35, True, 0.0)
        shaper.target(0.6, True, 0.1)
        shaper.target(0.5, True, 0.3)   # up_threshold 아래로 내려가면 타이머 초기화
        shaper.target(0.6, True, 0.4)
        shaper.target(0.6, True, 0.7)   # 0.4부터 0.3s밖에 안 지났다
        self.assertTrue(shaper.slow_latched)
        shaper.target(0.6, True, 0.95)
        self.assertFalse(shaper.slow_latched)


class TestRateLimit(unittest.TestCase):
    def test_decel_faster_than_accel(self):
        shaper = VrefShaper('P', cfg())
        shaper.update(1.0, True, 0.0)
        self.assertAlmostEqual(2.0, shaper.v_ref)
        # 감속 2.0m/s^2: 0.1s에 0.2m/s 내려간다
        self.assertAlmostEqual(1.8, shaper.update(0.0, True, 0.1)[0])
        # 가속 0.5m/s^2: 0.1s에 0.05m/s만 올라간다
        other = VrefShaper('P', cfg())
        other.update(0.0, True, 0.0)
        other.slow_latched = False
        self.assertAlmostEqual(1.05, other.update(1.0, True, 0.1)[0])

    def test_first_update_has_no_ramp(self):
        # 출발 직후에는 램프를 걸지 않는다. 가속 구간의 가속은 MPC의 가속 한계가 담당한다
        self.assertAlmostEqual(2.0, VrefShaper('P', cfg()).update(1.0, True, 10.0)[0])

    def test_reset_clears_ramp_and_latch(self):
        shaper = VrefShaper('P', cfg())
        shaper.update(0.0, True, 0.0)
        self.assertTrue(shaper.slow_latched)
        shaper.reset()
        self.assertIsNone(shaper.v_ref)
        self.assertFalse(shaper.slow_latched)
        self.assertAlmostEqual(2.0, shaper.update(1.0, True, 1.0)[0])

    def test_never_leaves_range(self):
        shaper = VrefShaper('P', cfg())
        now = 0.0
        for conf in (1.0, 0.0, 1.0, 0.2, 0.9, 0.0):
            for _ in range(30):
                now += 0.05
                speed = shaper.update(conf, True, now)[0]
                self.assertTrue(1.0 - 1e-9 <= speed <= 2.0 + 1e-9, 'v_ref=%r' % (speed,))


if __name__ == '__main__':
    unittest.main()
