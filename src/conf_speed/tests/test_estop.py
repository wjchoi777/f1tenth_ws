#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""전방 비상 정지 판정 테스트(ROS master 불필요). python src/conf_speed/tests/test_estop.py"""
from __future__ import division, print_function

import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed.estop import (REASON_NONE, REASON_OBSTACLE, REASON_SCAN_LOST,  # noqa: E402
                              REASON_STARTUP, ForwardEstop, beam_angle_limit, scan_zone,
                              stopping_distance, zone_bounds)

# config/estop.yaml의 초기값과 같게 맞춘다. 숫자가 갈라지면 테스트가 실차 설정을 못 지킨다.
CFG = dict(car_width=0.27, lateral_margin=0.10, front_offset=0.21,
           decel=2.0, reaction_time=0.15, margin=0.25,
           min_beams=3, hold_s=1.0, release_speed=0.05, scan_timeout=0.3)

# Hokuyo UST-10LX: 270도, 1081빔
ANGLE_MIN = -2.35619449
ANGLE_INC = 2.0 * 2.35619449 / 1080.0
N_BEAMS = 1081
RANGE_MIN = 0.06
RANGE_MAX = 10.0

# 복도(course.yaml): 폭 2.875m, 차가 중심선에 있으면 벽은 좌우 1.4375m
CORRIDOR_HALF = 2.875 / 2.0


def corridor_scan(lateral_offset=0.0, front_wall_x=None, extra=()):
    """복도 안에서 본 scan을 만든다. extra는 (x, y) 점 목록(laser frame)."""
    ranges = []
    for i in range(N_BEAMS):
        angle = ANGLE_MIN + i * ANGLE_INC
        cos_a, sin_a = math.cos(angle), math.sin(angle)
        hits = []
        # 좌우 벽 (y = +(half - offset), y = -(half + offset))
        for wall_y in (CORRIDOR_HALF - lateral_offset, -(CORRIDOR_HALF + lateral_offset)):
            if abs(sin_a) > 1e-9:
                r = wall_y / sin_a
                if r > 0:
                    hits.append(r)
        if front_wall_x is not None and cos_a > 1e-9:
            hits.append(front_wall_x / cos_a)
        for px, py in extra:
            # 점 장애물: 그 점을 지나는 빔에만 넣는다(각도 허용오차 안)
            pr = math.hypot(px, py)
            pa = math.atan2(py, px)
            if pr > 1e-9 and abs(angle - pa) < ANGLE_INC:
                hits.append(pr)
        valid = [r for r in hits if RANGE_MIN <= r <= RANGE_MAX]
        ranges.append(min(valid) if valid else float('inf'))
    return ranges


def zone_beams(ranges, speed):
    x_min, x_max, half = zone_bounds(speed, CFG)
    return scan_zone(ranges, ANGLE_MIN, ANGLE_INC, RANGE_MIN, RANGE_MAX, x_min, x_max, half)


class TestZone(unittest.TestCase):
    def test_stopping_distance_grows_with_speed(self):
        self.assertAlmostEqual(0.25, stopping_distance(0.0, CFG))
        # 2.0m/s: 반응 0.3 + 제동 1.0 + 여유 0.25
        self.assertAlmostEqual(1.55, stopping_distance(2.0, CFG))
        self.assertGreater(stopping_distance(2.0, CFG), stopping_distance(1.0, CFG))

    def test_stopping_distance_ignores_negative_speed(self):
        self.assertAlmostEqual(0.25, stopping_distance(-1.0, CFG))

    def test_zone_bounds(self):
        x_min, x_max, half = zone_bounds(2.0, CFG)
        self.assertAlmostEqual(0.21, x_min)
        self.assertAlmostEqual(0.21 + 1.55, x_max)
        # 반폭 = 차 반폭 0.135 + 여유 0.10
        self.assertAlmostEqual(0.235, half)

    def test_zone_never_zero_length_at_standstill(self):
        x_min, x_max, _ = zone_bounds(0.0, CFG)
        self.assertGreater(x_max, x_min)

    def test_beam_angle_limit(self):
        self.assertAlmostEqual(math.atan2(0.235, 0.21), beam_angle_limit(0.21, 0.235))
        # 구역이 원점을 포함하면 각도를 좁힐 근거가 없다
        self.assertAlmostEqual(math.pi, beam_angle_limit(0.0, 0.235))

    def test_bad_config_rejected(self):
        bad = dict(CFG, decel=0.0)
        self.assertRaises(ValueError, stopping_distance, 1.0, bad)
        bad = dict(CFG, car_width=0.0, lateral_margin=0.0)
        self.assertRaises(ValueError, zone_bounds, 1.0, bad)


class TestCorridorWalls(unittest.TestCase):
    """복도 벽만 있을 때는 걸리지 않아야 한다. d_min을 쓸 수 없는 이유가 바로 이것이다."""

    def test_centered_corridor_does_not_trigger(self):
        ranges = corridor_scan()
        for speed in (0.0, 1.0, 1.5, 2.0):
            beams, _ = zone_beams(ranges, speed)
            self.assertEqual(0, beams, 'speed=%r에서 벽이 구역에 들어왔다' % (speed,))

    def test_off_center_corridor_does_not_trigger(self):
        # 중심선에서 0.5m 벗어나도 벽은 0.94m 밖이다. 구역 반폭 0.235보다 훨씬 멀다
        for offset in (-0.5, -0.2, 0.2, 0.5):
            ranges = corridor_scan(lateral_offset=offset)
            beams, _ = zone_beams(ranges, 2.0)
            self.assertEqual(0, beams, 'offset=%r에서 벽이 구역에 들어왔다' % (offset,))

    def test_pillar_protruding_from_wall_does_not_trigger(self):
        # 기둥은 벽에서 0.4m 돌출한다(course.yaml). 측면 1.04m라 구역 밖이다
        ranges = corridor_scan(extra=[(1.0, CORRIDOR_HALF - 0.4)])
        beams, _ = zone_beams(ranges, 2.0)
        self.assertEqual(0, beams)

    def test_far_front_wall_does_not_trigger(self):
        # 2.0m/s에서 구역은 x 0.21~1.76m다. 3m 앞 끝벽은 아직 안 걸린다
        ranges = corridor_scan(front_wall_x=3.0)
        beams, _ = zone_beams(ranges, 2.0)
        self.assertEqual(0, beams)


class TestObstacle(unittest.TestCase):
    def test_front_wall_inside_zone_triggers(self):
        # 1.0m 앞 벽은 2.0m/s 구역(1.76m) 안이다
        ranges = corridor_scan(front_wall_x=1.0)
        beams, min_range = zone_beams(ranges, 2.0)
        self.assertGreaterEqual(beams, CFG['min_beams'])
        self.assertAlmostEqual(1.0, min_range, places=2)

    def test_same_wall_not_triggered_at_low_speed(self):
        # 같은 벽이 정지 상태에서는 구역(0.46m) 밖이다. 구역이 속도에 비례한다는 뜻이다
        ranges = corridor_scan(front_wall_x=1.0)
        beams, _ = zone_beams(ranges, 0.0)
        self.assertEqual(0, beams)

    def test_box_in_front_triggers(self):
        # 전방 0.8m에 상자 앞면(폭 0.3m)을 세운 것과 비슷하게 점을 깐다
        box = [(0.8, y / 100.0) for y in range(-15, 16, 2)]
        ranges = corridor_scan(extra=box)
        beams, min_range = zone_beams(ranges, 1.5)
        self.assertGreaterEqual(beams, CFG['min_beams'])
        self.assertAlmostEqual(0.8, min_range, places=1)

    def test_obstacle_just_outside_half_width_ignored(self):
        # 측면 0.30m는 구역 반폭 0.235m 밖이다
        ranges = corridor_scan(extra=[(0.8, 0.30), (0.9, -0.30)])
        beams, _ = zone_beams(ranges, 1.5)
        self.assertEqual(0, beams)

    def test_single_noise_beam_ignored(self):
        # 빔 한두 개는 무시한다(min_beams=3)
        ranges = corridor_scan(extra=[(0.8, 0.0)])
        beams, _ = zone_beams(ranges, 1.5)
        self.assertGreater(beams, 0)
        self.assertLess(beams, CFG['min_beams'])

    def test_no_reflection_is_not_an_obstacle(self):
        # inf/nan은 "멀다"는 뜻이다. 장애물로 보면 유리 복도에서 계속 멈춘다
        ranges = [float('inf')] * N_BEAMS
        beams, min_range = zone_beams(ranges, 2.0)
        self.assertEqual(0, beams)
        self.assertTrue(math.isnan(min_range))
        ranges = [float('nan')] * N_BEAMS
        self.assertEqual(0, zone_beams(ranges, 2.0)[0])

    def test_range_min_values_ignored(self):
        # 센서 최소 범위 아래 값은 믿을 수 없다
        ranges = [RANGE_MIN / 2.0] * N_BEAMS
        self.assertEqual(0, zone_beams(ranges, 2.0)[0])


class TestLatch(unittest.TestCase):
    def test_starts_latched_before_any_scan(self):
        # 라이다를 모르는 채로 달리지 않는다
        estop = ForwardEstop(CFG)
        self.assertTrue(estop.latched)
        self.assertEqual(REASON_STARTUP, estop.reason)
        latched, reason = estop.update(0.0, 0, None, 0.0)
        self.assertTrue(latched)
        self.assertEqual(REASON_SCAN_LOST, reason)

    def test_releases_after_hold_when_stopped_and_clear(self):
        estop = ForwardEstop(CFG)
        estop.update(0.0, 0, 0.02, 0.0)
        self.assertTrue(estop.latched)          # hold_s(1.0s) 전
        self.assertTrue(estop.update(0.9, 0, 0.02, 0.0)[0])
        latched, reason = estop.update(1.1, 0, 0.02, 0.0)
        self.assertFalse(latched)
        self.assertEqual(REASON_NONE, reason)

    def _running_clear(self, estop, t0):
        """장애물 없고 정지 상태로 충분히 두어 래치를 풀어 둔다."""
        estop.update(t0, 0, 0.02, 0.0)
        estop.update(t0 + 1.5, 0, 0.02, 0.0)
        self.assertFalse(estop.latched)

    def test_obstacle_latches(self):
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        latched, reason = estop.update(2.0, 5, 0.02, 1.5)
        self.assertTrue(latched)
        self.assertEqual(REASON_OBSTACLE, reason)

    def test_does_not_release_while_moving(self):
        # 장애물이 사라져도 달리는 중에는 풀지 않는다. 빔이 잠깐 튄 뒤 다시 가속하면 안 된다
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        estop.update(2.0, 5, 0.02, 1.5)
        for t in (3.5, 5.0, 10.0):
            latched, _ = estop.update(t, 0, 0.02, 1.5)
            self.assertTrue(latched, 't=%r에서 달리는 중에 풀렸다' % (t,))
        # 멈추고 hold_s가 지나면 풀린다
        estop.update(10.5, 0, 0.02, 0.0)
        self.assertFalse(estop.update(12.0, 0, 0.02, 0.0)[0])

    def test_does_not_release_while_obstacle_present(self):
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        estop.update(2.0, 5, 0.02, 0.0)
        for t in (3.5, 6.0, 20.0):
            self.assertTrue(estop.update(t, 5, 0.02, 0.0)[0])

    def test_hold_timer_restarts_while_cause_persists(self):
        # 원인이 계속 있는 동안 유지 시간을 다시 세므로, 사라진 뒤 hold_s를 또 기다린다
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        estop.update(2.0, 5, 0.02, 0.0)
        estop.update(5.0, 5, 0.02, 0.0)
        self.assertTrue(estop.update(5.5, 0, 0.02, 0.0)[0])   # 5.0부터 0.5s뿐
        self.assertFalse(estop.update(6.1, 0, 0.02, 0.0)[0])

    def test_scan_timeout_latches(self):
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        latched, reason = estop.update(2.0, 0, 0.5, 1.5)   # scan_timeout 0.3s 초과
        self.assertTrue(latched)
        self.assertEqual(REASON_SCAN_LOST, reason)
        # scan이 돌아오고 멈추면 풀린다
        estop.update(2.1, 0, 0.02, 0.0)
        self.assertFalse(estop.update(3.5, 0, 0.02, 0.0)[0])

    def test_scan_lost_wins_over_clear_zone(self):
        # scan이 끊기면 구역이 비어 보이는 것은 의미가 없다
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        self.assertEqual(REASON_SCAN_LOST, estop.update(2.0, 0, None, 0.0)[1])

    def test_release_speed_threshold(self):
        estop = ForwardEstop(CFG)
        self._running_clear(estop, 0.0)
        estop.update(2.0, 5, 0.02, 0.0)
        estop.update(4.0, 0, 0.02, 0.06)      # release_speed 0.05 초과
        self.assertTrue(estop.latched)
        self.assertFalse(estop.update(5.5, 0, 0.02, 0.04)[0])

    def test_bad_config_rejected(self):
        self.assertRaises(ValueError, ForwardEstop, dict(CFG, min_beams=0))
        self.assertRaises(ValueError, ForwardEstop, dict(CFG, scan_timeout=0.0))


if __name__ == '__main__':
    unittest.main()
