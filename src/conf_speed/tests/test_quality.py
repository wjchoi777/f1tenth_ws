#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""M2 순수 함수 테스트(ROS master 불필요): Quality, 벽 맞춤, 거리 트리거, Phase 5 판정.

python src/conf_speed/tests/test_quality.py
"""
from __future__ import division, print_function

import math
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed.course import load_course  # noqa: E402
from conf_speed.lateral import feature_stations, fit_wall, wall_offset  # noqa: E402
from conf_speed.phase5 import evaluate, median  # noqa: E402
from conf_speed.quality import (corridor_lateral, corridor_station, particle_spread,  # noqa: E402
                                project_covariance)
from conf_speed.trial import DegradationTrigger, load_yaml  # noqa: E402

COURSE = load_course(os.path.join(ROOT, 'config', 'course.yaml'))
LAT = load_yaml(os.path.join(ROOT, 'config', 'lateral.yaml'))
LAT['expected_width'] = COURSE['corridor']['width']


def cov_from(var_x, var_y, cxy=0.0, var_yaw=0.0):
    c = [0.0] * 36
    c[0], c[1], c[6], c[7], c[35] = var_x, cxy, cxy, var_y, var_yaw
    return c


def corridor_scan(offset, yaw, width, laser=(0.24, 0.0, 0.0), n=1081, fov=4.7124, gaps=()):
    """폭 width 직선 복도에서 차가 중심선 왼쪽 offset, 복도 대비 yaw만큼 돌아 있을 때의 scan(레이 캐스팅).

    gaps: 벽에 뚫린 구멍 [(side, x0, x1)] (복도 좌표 x, 차 기준). 구멍으로 나간 빔은 벽 1m 뒤에 맞는다.
    """
    lx, ly, lyaw = laser
    # 차(base_link)의 복도 좌표: (0, offset), 방향 yaw. laser는 그 앞 lx.
    ox = lx * math.cos(yaw) - ly * math.sin(yaw)
    oy = offset + lx * math.sin(yaw) + ly * math.cos(yaw)
    inc = fov / (n - 1)
    ranges = []
    for i in range(n):
        a = -fov / 2 + i * inc + yaw + lyaw
        dy = math.sin(a)
        r = float('inf')
        for side, wall_y in (('left', width / 2.0), ('right', -width / 2.0)):
            if dy == 0 or (wall_y - oy) / dy <= 0:
                continue
            t = (wall_y - oy) / dy
            hit_x = ox + t * math.cos(a)
            if any(g[0] == side and g[1] <= hit_x <= g[2] for g in gaps):
                t = (wall_y + math.copysign(1.0, wall_y) - oy) / dy
            r = min(r, t)
        ranges.append(r if r < 30.0 else float('inf'))
    return dict(ranges=ranges, angle_min=-fov / 2, angle_increment=inc, range_min=0.02, range_max=30.0)


class QualityTest(unittest.TestCase):
    def test_project_covariance_axes(self):
        # 진행 방향이 +x면 along = x, cross = y
        a, c = project_covariance(cov_from(0.04, 0.01), 0.0)
        self.assertAlmostEqual(a, 0.2)
        self.assertAlmostEqual(c, 0.1)
        # 진행 방향이 서쪽(pi)이어도 축 크기는 같다
        a, c = project_covariance(cov_from(0.04, 0.01), math.pi)
        self.assertAlmostEqual(a, 0.2)
        self.assertAlmostEqual(c, 0.1)
        # 45도: 상관 없는 등방 분산은 그대로
        a, c = project_covariance(cov_from(0.01, 0.01), math.pi / 4)
        self.assertAlmostEqual(a, 0.1)
        self.assertAlmostEqual(c, 0.1)

    def test_particle_spread(self):
        rng = random.Random(1)
        xs = [rng.gauss(0, 0.3) for _ in range(4000)]
        ys = [rng.gauss(5, 0.05) for _ in range(4000)]
        yaws = [math.pi + rng.gauss(0, 0.02) for _ in range(4000)]
        s = particle_spread(xs, ys, yaws, math.pi)
        self.assertEqual(s['count'], 4000)
        self.assertAlmostEqual(s['along'], 0.3, delta=0.02)
        self.assertAlmostEqual(s['cross'], 0.05, delta=0.005)
        # ±pi 경계를 걸친 yaw도 작게 나와야 한다
        self.assertAlmostEqual(s['yaw'], 0.02, delta=0.003)
        self.assertEqual(particle_spread([], [], [], 0.0)['count'], 0)

    def test_corridor_lateral_sign(self):
        # 동쪽(+x)으로 가면 왼쪽은 +y, 서쪽(-x)으로 가면 왼쪽은 -y. 맵마다 진행 방향이 달라도 부호가 맞아야 한다.
        for heading, left_dy in ((0.00167, 1.0), (3.1128, -1.0)):
            cor = dict(slope=0.01, intercept=2.0, heading=heading)
            x = 7.0
            yc = cor['slope'] * x + cor['intercept']
            self.assertAlmostEqual(corridor_lateral(x, yc, cor), 0.0, places=9)
            self.assertGreater(corridor_lateral(x, yc + 0.3 * left_dy, cor), 0.29)
            self.assertLess(corridor_lateral(x, yc - 0.3 * left_dy, cor), -0.29)

    def test_course_corridor_passes_start(self):
        # course.yaml 출발점이 중심선 위에 있어야 lateral 0 기준이 출발 마커와 맞는다
        sp = COURSE['start_pose']
        self.assertLess(abs(corridor_lateral(sp[0], sp[1], COURSE['corridor'])), 0.05)

    def test_corridor_station(self):
        sp = COURSE['start_pose']
        self.assertAlmostEqual(corridor_station(sp[0], sp[1], sp, sp[2]), 0.0)
        x = sp[0] + 5.0 * math.cos(sp[2])
        y = sp[1] + 5.0 * math.sin(sp[2])
        self.assertAlmostEqual(corridor_station(x, y, sp, sp[2]), 5.0)


class WallOffsetTest(unittest.TestCase):
    def test_recovers_offset_and_yaw(self):
        for off, yaw in ((0.0, 0.0), (0.3, 0.0), (-0.25, 0.05), (0.1, -0.08)):
            res, reason = wall_offset(corridor_scan(off, yaw, 2.92), (0.24, 0.0, 0.0), LAT)
            self.assertIsNone(reason)
            self.assertAlmostEqual(res['offset'], off, delta=0.005)
            self.assertAlmostEqual(res['yaw'], yaw, delta=0.005)
            self.assertAlmostEqual(res['width'], 2.92, delta=0.01)

    def test_laser_offset_matters(self):
        # laser가 base_link 앞 0.24m에 있으면 yaw 0.1에서 laser 측면 위치는 0.024m 다르다. base_link 기준이 맞아야 한다.
        res, _ = wall_offset(corridor_scan(0.0, 0.1, 2.92), (0.24, 0.0, 0.0), LAT)
        self.assertAlmostEqual(res['offset'], 0.0, delta=0.005)

    def test_opening_is_rejected(self):
        gaps = [('right', -0.3, 0.5)]
        res, reason = wall_offset(corridor_scan(0.2, 0.0, 2.92, gaps=gaps), (0.24, 0.0, 0.0), LAT)
        self.assertIsNone(reason)
        self.assertAlmostEqual(res['offset'], 0.2, delta=0.01)

    def test_width_mismatch(self):
        res, reason = wall_offset(corridor_scan(0.0, 0.0, 3.5), (0.24, 0.0, 0.0), LAT)
        self.assertIsNone(res)
        self.assertEqual(reason, 'width_mismatch')

    def test_too_few_points(self):
        self.assertIsNone(fit_wall([(0.0, 1.0)] * 5, 0.05, 3, 30))

    def test_feature_stations(self):
        feats = [dict(wall='y_plus', x=[4.68, 5.58]), dict(wall='y_minus', x=[12.78, 13.68])]
        # 동쪽(+x) 진행, 출발 x 0: station = x, y_plus 벽이 왼쪽
        east = feature_stations(feats, [0.0, 0.0, 0.0], 0.0)
        self.assertEqual([f['side'] for f in east], ['left', 'right'])
        self.assertAlmostEqual(east[0]['station'][0], 4.68)
        # 서쪽(-x) 진행, 출발 x -6: station = -6 - x, y_plus 벽이 오른쪽
        west = feature_stations(feats, [-6.0, 0.0, math.pi], math.pi)
        self.assertEqual([f['side'] for f in west], ['right', 'left'])
        self.assertAlmostEqual(west[0]['station'][0], -11.58)
        self.assertAlmostEqual(west[0]['station'][1], -10.68)
        with self.assertRaises(ValueError):
            feature_stations(feats, [0.0, 0.0, 1.57], 1.57)

    def test_configured_features_are_valid(self):
        sp = COURSE['start_pose']
        feats = feature_stations(LAT['features'], sp, COURSE['corridor']['heading'])
        self.assertTrue(all(f['station'][0] < f['station'][1] for f in feats))


class TriggerTest(unittest.TestCase):
    def test_once_per_trial(self):
        t = DegradationTrigger([3.1, 7.6], 'L2', 'L0')
        seq = [0.0, 3.0, 3.1, 5.0, 7.59, 7.6, 8.0]
        self.assertEqual([t.update(s) for s in seq], ['L0', 'L0', 'L2', 'L2', 'L2', 'L0', 'L0'])
        # 구간을 지난 뒤 다시 들어와도(후진, 잡음) 켜지지 않는다
        self.assertEqual(t.update(5.0), 'L0')
        self.assertEqual(t.entries, 1)
        t.reset()
        self.assertEqual(t.update(4.0), 'L2')

    def test_l0_trial_never_degrades(self):
        t = DegradationTrigger([3.1, 7.6], 'L0', 'L0')
        self.assertTrue(all(t.update(s) == 'L0' for s in (0.0, 4.0, 8.0)))

    def test_bad_zone(self):
        with self.assertRaises(ValueError):
            DegradationTrigger([5.0, 5.0], 'L2', 'L0')


def rows_for(blocks):
    """blocks: {name: ([L0 반복값], [L2 반복값])}"""
    out = []
    for b, (base, deg) in blocks.items():
        out += [dict(block=b, level='L0', repeat=i, value=v) for i, v in enumerate(base)]
        out += [dict(block=b, level='L2', repeat=i, value=v) for i, v in enumerate(deg)]
    return out


RULE = dict(baseline_level='L0', degraded_level='L2', worse_when='higher', required_blocks=6,
            min_blocks_worse=5)


class Phase5Test(unittest.TestCase):
    def test_median(self):
        self.assertEqual(median([3, 1, 2]), 2)
        self.assertEqual(median([4, 1, 2, 3]), 2.5)
        self.assertIsNone(median([]))

    def test_go(self):
        blocks = dict(('b%d' % i, ([0.10, 0.11, 0.10], [0.20, 0.21, 0.19])) for i in range(6))
        r = evaluate(rows_for(blocks), RULE)
        self.assertEqual(r['verdict'], 'GO')
        self.assertEqual(r['blocks_worse'], 6)

    def test_no_go_when_effect_within_noise(self):
        # 6블록 모두 나빠지지만 차이(0.005)가 반복 변동(0.04)보다 작다
        blocks = dict(('b%d' % i, ([0.10, 0.14], [0.105, 0.145])) for i in range(6))
        self.assertEqual(evaluate(rows_for(blocks), RULE)['verdict'], 'NO-GO')

    def test_no_go_when_inconsistent(self):
        blocks = dict(('b%d' % i, ([0.10, 0.10], [0.30, 0.30] if i < 4 else [0.05, 0.05])) for i in range(6))
        r = evaluate(rows_for(blocks), RULE)
        self.assertEqual(r['blocks_worse'], 4)
        self.assertEqual(r['verdict'], 'NO-GO')

    def test_lower_is_worse(self):
        blocks = dict(('b%d' % i, ([0.9, 0.9], [0.5, 0.52])) for i in range(6))
        self.assertEqual(evaluate(rows_for(blocks), dict(RULE, worse_when='lower'))['verdict'], 'GO')

    def test_missing_blocks_undetermined(self):
        blocks = dict(('b%d' % i, ([0.1, 0.1], [0.2, 0.2])) for i in range(5))
        blocks['b5'] = ([0.1], [None])
        r = evaluate(rows_for(blocks), RULE)
        self.assertEqual(r['verdict'], 'UNDETERMINED')
        self.assertEqual(r['valid_blocks'], 5)

    def test_no_repeats_undetermined(self):
        blocks = dict(('b%d' % i, ([0.1], [0.2])) for i in range(6))
        self.assertEqual(evaluate(rows_for(blocks), RULE)['verdict'], 'UNDETERMINED')


if __name__ == '__main__':
    unittest.main()
