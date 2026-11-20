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
           min_beams=3, scan_timeout=0.3)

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
    """한 번 걸리면 자동으로 풀리지 않는다. 해제는 try_reset()뿐이다."""

    def clear(self, estop, now=0.0):
        """장애물 없고 scan 살아 있는 상태에서 사람이 푼 것으로 만든다."""
        ok, _ = estop.try_reset(now, 0, 0.02)
        self.assertTrue(ok)
        self.assertFalse(estop.latched)

    def test_starts_latched_before_any_scan(self):
        # 라이다를 모르는 채로 달리지 않는다
        estop = ForwardEstop(CFG)
        self.assertTrue(estop.latched)
        self.assertEqual(REASON_STARTUP, estop.reason)
        latched, reason = estop.update(0.0, 0, None)
        self.assertTrue(latched)
        self.assertEqual(REASON_SCAN_LOST, reason)

    def test_startup_latch_needs_manual_reset(self):
        # scan이 정상으로 들어와도 스스로 풀리지 않는다
        estop = ForwardEstop(CFG)
        for t in (0.0, 1.0, 5.0, 60.0):
            self.assertTrue(estop.update(t, 0, 0.02)[0], 't=%r에서 스스로 풀렸다' % (t,))
        self.clear(estop, 60.0)

    def test_obstacle_latches(self):
        estop = ForwardEstop(CFG)
        self.clear(estop)
        latched, reason = estop.update(2.0, 5, 0.02)
        self.assertTrue(latched)
        self.assertEqual(REASON_OBSTACLE, reason)

    def test_does_not_release_when_obstacle_disappears(self):
        # 사람이 비키는 순간 차가 스스로 재출발하면 위험하다
        estop = ForwardEstop(CFG)
        self.clear(estop)
        estop.update(2.0, 5, 0.02)
        for t in (2.5, 5.0, 30.0, 600.0):
            self.assertTrue(estop.update(t, 0, 0.02)[0], 't=%r에서 스스로 풀렸다' % (t,))
        self.assertEqual(REASON_OBSTACLE, estop.reason)

    def test_scan_timeout_latches_and_stays(self):
        estop = ForwardEstop(CFG)
        self.clear(estop)
        latched, reason = estop.update(2.0, 0, 0.5)   # scan_timeout 0.3s 초과
        self.assertTrue(latched)
        self.assertEqual(REASON_SCAN_LOST, reason)
        # scan이 돌아와도 스스로 풀리지 않는다
        self.assertTrue(estop.update(3.0, 0, 0.02)[0])
        self.clear(estop, 3.0)

    def test_scan_lost_wins_over_clear_zone(self):
        estop = ForwardEstop(CFG)
        self.clear(estop)
        self.assertEqual(REASON_SCAN_LOST, estop.update(2.0, 0, None)[1])

    def test_latched_at_records_latest_cause(self):
        # 기록용 시각은 원인이 바뀔 때 갱신된다
        estop = ForwardEstop(CFG)
        self.clear(estop)
        estop.update(2.0, 5, 0.02)
        self.assertAlmostEqual(2.0, estop.latched_at)
        estop.update(3.0, 5, 0.02)
        self.assertAlmostEqual(2.0, estop.latched_at)   # 같은 원인이면 그대로
        estop.update(4.0, 0, None)                      # 원인이 scan_lost로 바뀌면 갱신
        self.assertAlmostEqual(4.0, estop.latched_at)

    def test_is_blocked(self):
        estop = ForwardEstop(CFG)
        self.assertFalse(estop.is_blocked(0, 0.02))
        self.assertFalse(estop.is_blocked(2, 0.02))     # min_beams 아래
        self.assertTrue(estop.is_blocked(3, 0.02))
        self.assertTrue(estop.is_blocked(0, 0.5))
        self.assertTrue(estop.is_blocked(0, None))

    def test_bad_config_rejected(self):
        self.assertRaises(ValueError, ForwardEstop, dict(CFG, min_beams=0))
        self.assertRaises(ValueError, ForwardEstop, dict(CFG, scan_timeout=0.0))


class TestReset(unittest.TestCase):
    def test_reset_refused_while_obstacle_present(self):
        # 원인을 그대로 둔 채 풀면 다음 주기에 다시 걸리고, 그 사이에 명령이 한 번 나갈 수 있다
        estop = ForwardEstop(CFG)
        ok, message = estop.try_reset(1.0, 5, 0.02)
        self.assertFalse(ok)
        self.assertTrue(estop.latched)
        self.assertIn('장애물', message)

    def test_reset_refused_while_scan_lost(self):
        estop = ForwardEstop(CFG)
        ok, message = estop.try_reset(1.0, 0, 0.5)
        self.assertFalse(ok)
        self.assertTrue(estop.latched)
        self.assertIn('scan', message)

        ok, message = estop.try_reset(1.0, 0, None)
        self.assertFalse(ok)
        self.assertTrue(estop.latched)

    def test_reset_succeeds_when_clear(self):
        estop = ForwardEstop(CFG)
        ok, _ = estop.try_reset(1.0, 0, 0.02)
        self.assertTrue(ok)
        self.assertFalse(estop.latched)
        self.assertEqual(REASON_NONE, estop.reason)
        self.assertEqual(1, estop.resets)

    def test_reset_counts_only_real_releases(self):
        estop = ForwardEstop(CFG)
        estop.try_reset(1.0, 0, 0.02)
        self.assertEqual(1, estop.resets)
        ok, message = estop.try_reset(2.0, 0, 0.02)     # 이미 해제 상태
        self.assertTrue(ok)
        self.assertEqual(1, estop.resets)
        self.assertIn('이미', message)
        estop.try_reset(3.0, 5, 0.02)                   # 거부
        self.assertEqual(1, estop.resets)

    def test_relatches_after_reset_if_obstacle_returns(self):
        estop = ForwardEstop(CFG)
        estop.try_reset(1.0, 0, 0.02)
        self.assertFalse(estop.update(1.5, 0, 0.02)[0])
        self.assertTrue(estop.update(2.0, 5, 0.02)[0])
        # 다시 걸린 뒤에도 해제는 사람이 한다
        self.assertTrue(estop.update(10.0, 0, 0.02)[0])
        ok, _ = estop.try_reset(10.5, 0, 0.02)
        self.assertTrue(ok)
        self.assertEqual(2, estop.resets)

    def test_reset_does_not_depend_on_speed(self):
        # 속도 기준은 없앴다. 전방이 비어 있고 scan이 살아 있으면 사람 판단으로 푼다
        estop = ForwardEstop(CFG)
        estop.update(0.0, 5, 0.02)
        ok, _ = estop.try_reset(1.0, 0, 0.02)
        self.assertTrue(ok)


if __name__ == '__main__':
    unittest.main()
