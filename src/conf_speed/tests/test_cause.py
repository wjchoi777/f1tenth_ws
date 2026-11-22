# -*- coding: utf-8 -*-
"""원인 분석 순수 함수 단위 테스트(src/conf_speed/cause.py). Python 2 호환."""
from __future__ import division

import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src'))
from conf_speed import cause  # noqa: E402


def synth_scan(wall_distance, n=1081, angle_min=-2.356, increment=0.00436):
    """오른쪽(y 음수) 벽이 수직 거리 d에 있는 scan. 수직 거리 = -r sin(a)이므로 r = d / -sin(a)."""
    ranges = []
    for i in range(n):
        a = angle_min + i * increment
        s = -math.sin(a)
        ranges.append(wall_distance / s if s > 0.05 else float('inf'))
    return ranges, angle_min, increment


class WallDistanceTest(unittest.TestCase):
    def test_flat_wall(self):
        ranges, a0, inc = synth_scan(1.4)
        d = cause.wall_distance(ranges, a0, inc, 0.25, 0.05, 6.0, 5)
        self.assertAlmostEqual(d, 1.4, places=6)

    def test_all_invalid_returns_none(self):
        ranges = [float('inf')] * 1081
        self.assertIsNone(cause.wall_distance(ranges, -2.356, 0.00436, 0.25, 0.05, 6.0, 5))

    def test_out_of_range_beams_dropped(self):
        ranges, a0, inc = synth_scan(7.0)
        self.assertIsNone(cause.wall_distance(ranges, a0, inc, 0.25, 0.05, 6.0, 5))


class PillarDipsTest(unittest.TestCase):
    def series(self, base=1.4, depth=0.4, lo=5.0, hi=6.0, step=0.02, end=10.0):
        stations, dists = [], []
        s = 0.0
        while s < end:
            stations.append(s)
            dists.append(base - depth if lo <= s <= hi else base)
            s += step
        return stations, dists

    def test_single_dip_midpoint(self):
        st, ds = self.series()
        dips, base = cause.pillar_dips(st, ds, 0.22, 0.35)
        self.assertAlmostEqual(base, 1.4, places=6)
        self.assertEqual(len(dips), 1)
        self.assertAlmostEqual(dips[0]['s_mid'], 5.5, places=1)
        self.assertAlmostEqual(dips[0]['depth'], 0.4, places=6)

    def test_shallow_dip_ignored(self):
        st, ds = self.series(depth=0.1)
        dips, unused = cause.pillar_dips(st, ds, 0.22, 0.35)
        self.assertEqual(dips, [])

    def test_narrow_dip_ignored(self):
        st, ds = self.series(lo=5.0, hi=5.1)
        dips, unused = cause.pillar_dips(st, ds, 0.22, 0.35)
        self.assertEqual(dips, [])

    def test_missing_samples_skipped(self):
        st, ds = self.series()
        ds[10] = None
        dips, unused = cause.pillar_dips(st, ds, 0.22, 0.35)
        self.assertEqual(len(dips), 1)

    def test_too_few_samples(self):
        dips, base = cause.pillar_dips([0.0, 1.0], [1.4, 1.0], 0.22, 0.35)
        self.assertEqual(dips, [])
        self.assertIsNone(base)


class MatchDipsTest(unittest.TestCase):
    pillars = [{'name': 'pillar_1', 'x': [3.73, 4.63]}, {'name': 'pillar_2', 'x': [12.78, 13.68]}]

    def test_matches_by_expected_station(self):
        # start_x -1.77, laser_x 0.24 → 예상 station 5.71과 14.76
        dips = [dict(s_mid=5.70, s_in=5.4, s_out=6.0, width=0.6, depth=0.4),
                dict(s_mid=14.70, s_in=14.4, s_out=15.0, width=0.6, depth=0.4)]
        got = cause.match_dips(dips, self.pillars, -1.77, 0.24, 0.8)
        self.assertEqual(sorted(got), ['pillar_1', 'pillar_2'])
        self.assertAlmostEqual(got['pillar_1']['expected_station'], 5.71, places=6)
        self.assertAlmostEqual(got['pillar_1']['station_error'], -0.01, places=6)

    def test_far_dip_not_matched(self):
        dips = [dict(s_mid=9.0, s_in=8.7, s_out=9.3, width=0.6, depth=0.4)]
        self.assertEqual(cause.match_dips(dips, self.pillars, -1.77, 0.24, 0.8), {})

    def test_closest_dip_wins(self):
        dips = [dict(s_mid=5.30, s_in=5.0, s_out=5.6, width=0.6, depth=0.4),
                dict(s_mid=5.70, s_in=5.4, s_out=6.0, width=0.6, depth=0.4)]
        got = cause.match_dips(dips, self.pillars, -1.77, 0.24, 0.8)
        self.assertAlmostEqual(got['pillar_1']['s_mid'], 5.70, places=6)


class AlongReferenceTest(unittest.TestCase):
    def anchors(self, s1=5.70, s2=14.70):
        return [dict(name='pillar_1', s_mid=s1, center_x=4.18, station_error=-0.02),
                dict(name='pillar_2', s_mid=s2, center_x=13.23, station_error=-0.06)]

    def test_perfect_anchors_agree(self):
        # 두 닻 간격이 맵 간격(9.05)과 같으면 불일치 0
        ref = cause.AlongReference(self.anchors(5.70, 14.75), 0.24)
        self.assertAlmostEqual(ref.anchor_disagreement(), 0.0, places=6)
        # 닻 station에서 기준값은 (중심 - laser_x)
        self.assertAlmostEqual(ref.at(5.70), 4.18 - 0.24, places=6)

    def test_disagreement_is_gain_residual(self):
        ref = cause.AlongReference(self.anchors(5.70, 14.70), 0.24)
        self.assertAlmostEqual(ref.anchor_disagreement(), 0.05, places=6)
        # 평균 track이므로 각 닻에서 절반씩 어긋난다
        self.assertAlmostEqual(ref.at(5.70), 4.18 - 0.24 + 0.025, places=6)

    def test_common_bias_is_mean_station_error(self):
        ref = cause.AlongReference(self.anchors(), 0.24)
        self.assertAlmostEqual(ref.common_bias(), -0.04, places=6)

    def test_needs_anchor(self):
        self.assertRaises(ValueError, cause.AlongReference, [], 0.24)

    def test_shift_is_linear_in_s(self):
        ref = cause.AlongReference(self.anchors(), 0.24)
        self.assertAlmostEqual(ref.at(10.0) - ref.at(9.0), 1.0, places=9)


class WrapAngleTest(unittest.TestCase):
    def test_wraps(self):
        self.assertAlmostEqual(cause.wrap_angle(math.pi + 0.1), -math.pi + 0.1, places=9)
        self.assertAlmostEqual(cause.wrap_angle(0.3), 0.3, places=9)


class BlockMeanTest(unittest.TestCase):
    def test_mean_over_repeats(self):
        got = cause.block_mean({'b1': {'L0': [1.0, 2.0, 3.0], 'L2': [4.0]}})
        self.assertAlmostEqual(got['b1']['L0'], 2.0)
        self.assertAlmostEqual(got['b1']['L2'], 4.0)

    def test_missing_level_dropped(self):
        got = cause.block_mean({'b1': {'L0': [None, None]}})
        self.assertEqual(got['b1'], {})


class VerdictTest(unittest.TestCase):
    cfg = {'min_blocks_both': 5, 'required_blocks': 6, 'norm_ratio': 1.5}

    def build(self, n_both, ratio):
        abs_err, sigma, norm = {}, {}, {}
        for i in range(6):
            b = 'b%d' % i
            both = i < n_both
            abs_err[b] = {'L0': 0.10, 'L2': 0.12 if both else 0.08}
            sigma[b] = {'L0': 0.08, 'L2': 0.06 if both else 0.09}
            norm[b] = {'L0': 1.0, 'L2': ratio}
        return abs_err, sigma, norm

    def test_strong(self):
        a, s, n = self.build(6, 2.0)
        got = cause.overconfidence_verdict(a, s, n, 'L0', 'L2', self.cfg)
        self.assertEqual(got['verdict'], 'STRONG')
        self.assertTrue(got['condition_1'] and got['condition_2'])

    def test_condition_1_fails(self):
        a, s, n = self.build(4, 2.0)
        got = cause.overconfidence_verdict(a, s, n, 'L0', 'L2', self.cfg)
        self.assertEqual(got['verdict'], 'WEAK_OR_NONE')
        self.assertFalse(got['condition_1'])

    def test_condition_2_fails(self):
        a, s, n = self.build(6, 1.2)
        got = cause.overconfidence_verdict(a, s, n, 'L0', 'L2', self.cfg)
        self.assertEqual(got['verdict'], 'WEAK_OR_NONE')
        self.assertFalse(got['condition_2'])

    def test_too_few_blocks_undetermined(self):
        a, s, n = self.build(6, 2.0)
        for d in (a, s, n):
            d.pop('b5')
        got = cause.overconfidence_verdict(a, s, n, 'L0', 'L2', self.cfg)
        self.assertEqual(got['verdict'], 'UNDETERMINED')


class FeasibilityTest(unittest.TestCase):
    cfg = {'mpc_horizon_n': 20, 'mpc_dt': 0.05, 'v_max': 0.66, 'lateral_margin': 1.03,
           'lateral_margin_geom': 1.0025}

    def test_horizon_and_lateral(self):
        got = cause.feasibility_rows({'L0': 0.03, 'L2': 0.0372}, {'L0': 0.03, 'L2': 0.04}, 'L0', self.cfg)
        self.assertAlmostEqual(got['horizon_m'], 0.66, places=9)
        row = [r for r in got['rows'] if r['level'] == 'L2'][0]
        self.assertAlmostEqual(row['d_sigma_yaw'], 0.0072, places=9)
        self.assertAlmostEqual(row['lat_from_d_sigma_yaw'], 0.66 * math.tan(0.0072), places=12)
        self.assertAlmostEqual(row['lat_from_d_sigma_yaw_frac_margin'],
                               0.66 * math.tan(0.0072) / 1.03, places=12)

    def test_baseline_deltas_are_zero(self):
        got = cause.feasibility_rows({'L0': 0.03}, {'L0': 0.03}, 'L0', self.cfg)
        self.assertAlmostEqual(got['rows'][0]['d_sigma_yaw'], 0.0, places=12)


if __name__ == '__main__':
    unittest.main()
