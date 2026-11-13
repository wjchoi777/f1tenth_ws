#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""코스 경로 순수 함수 테스트(ROS master, 맵 불필요). python src/conf_speed/tests/test_course.py"""
from __future__ import division, print_function

import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))

from conf_speed.course import (active_boxes, box_clearances, build_path, curvature_limit,  # noqa: E402
                               lateral_at, lateral_keypoints, layout_name, load_course,
                               peak_curvature, resolve_zones, to_world)

PATH = os.path.join(ROOT, 'config', 'course.yaml')


def with_count(n):
    # S자는 chicane 구간이 있는 배치와 같이 써야 한다
    return load_course(PATH, 'chicane_remapped' if n else None, n)


class LayoutTest(unittest.TestCase):
    def test_straight_has_no_curvature(self):
        c = with_count(0)
        self.assertEqual(layout_name(c), 'straight')
        pts = build_path(c)
        self.assertTrue(all(abs(p['curvature']) < 1e-12 and abs(p['lateral']) < 1e-12 for p in pts))
        self.assertAlmostEqual(pts[-1]['s'], c['zones']['stop'][1], places=6)
        self.assertEqual(box_clearances(c, pts), {})

    def test_chicane_within_design_limit(self):
        c = with_count(2)
        self.assertEqual(layout_name(c), 'chicane')
        kdesign = curvature_limit(c['vehicle']) * c['vehicle']['curvature_design_ratio']
        peak = max(abs(p['curvature']) for p in build_path(c))
        self.assertLessEqual(peak, kdesign)
        self.assertGreater(peak, 0.0)

    def test_passes_opposite_side_of_each_box(self):
        c = with_count(2)
        keys = lateral_keypoints(c)
        for box in active_boxes(c):
            lat, _, _ = lateral_at(keys, box['s'])
            self.assertLess(lat * box['lateral'], 0.0)

    def test_box_clearance_matches_geometry(self):
        # 박스 옆에서 경로는 path_offset에 머문다: 여유 = offset + |box lateral| - box 폭/2 - 차 폭/2
        c = with_count(2)
        size, veh = c['boxes']['size'], c['vehicle']
        for name, (clear, _) in box_clearances(c, build_path(c)).items():
            box = [b for b in active_boxes(c) if b['name'] == name][0]
            expect = (c['chicane_path']['path_offset'] + abs(box['lateral'])
                      - size['width'] / 2.0 - veh['width'] / 2.0)
            self.assertAlmostEqual(clear, expect, places=6)

    def test_bad_count_rejected(self):
        c = with_count(2)
        c['boxes']['count'] = 3
        self.assertRaises(ValueError, active_boxes, c)

    def test_default_is_straight(self):
        c = load_course(PATH)
        self.assertEqual(c['boxes']['count'], 0)
        self.assertEqual(layout_name(c), 'straight')

    def test_boxes_need_chicane_preset(self):
        self.assertRaises(ValueError, load_course, PATH, 'straight_mapped', 2)

    def test_all_presets_are_valid(self):
        from conf_speed.trial import validate_zones
        c = load_course(PATH)
        for name in c['zone_presets']:
            c['zones_preset'] = name
            validate_zones(resolve_zones(c))

    def test_degradation_in_featureless_section_for_straight(self):
        # 직선 배치의 열화 구간은 특징 없는 구간(station 3.1 ~ 9.5) 안
        c = load_course(PATH)
        for name in ('straight_mapped', 'straight_remapped'):
            d = c['zone_presets'][name]['degradation']
            self.assertTrue(3.1 <= d[0] < d[1] <= 9.5)


class GeometryTest(unittest.TestCase):
    def test_peak_curvature_formula(self):
        # 코사인 전이의 최대 곡률을 수치 미분과 비교(작은 기울기)
        keys = [(0.0, 0.0), (3.0, 0.2)]
        k_num = max(abs(lateral_at(keys, 0.01 * i)[2]) for i in range(301))
        self.assertAlmostEqual(k_num, peak_curvature(0.2, 3.0), places=4)

    def test_to_world_left_is_left(self):
        # 서쪽(yaw = pi)으로 갈 때 왼쪽(+lateral)은 -y다
        x, y = to_world([0.0, 0.0, math.pi], 1.0, 0.5)
        self.assertAlmostEqual(x, -1.0)
        self.assertAlmostEqual(y, -0.5)


if __name__ == '__main__':
    unittest.main()
