# -*- coding: utf-8 -*-
"""B0 최소 검증 추출 도구의 순수 함수 단위 테스트(tools/b0_check.py). Python 2 호환.

bag을 읽는 부분(analyze)은 /mpc/debug가 있는 실차 bag이 아직 없어서 테스트하지 않는다.
docs/mpc_b0_minimal_check.md 3절.
"""
from __future__ import division

import os
import sys
import unittest

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, 'tools'))
sys.path.insert(0, os.path.join(PKG, 'src'))
import b0_check  # noqa: E402


class PercentileTest(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(b0_check.percentile([], 95))

    def test_nearest_rank(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        self.assertAlmostEqual(3.0, b0_check.percentile(values, 50))
        self.assertAlmostEqual(5.0, b0_check.percentile(values, 95))
        self.assertAlmostEqual(1.0, b0_check.percentile(values, 1))


class StatsTest(unittest.TestCase):
    def test_empty_keeps_keys(self):
        got = b0_check.stats([])
        self.assertEqual(0, got['n'])
        for k in ('mean', 'max', 'rms', 'p50', 'p95', 'p99'):
            self.assertIsNone(got[k])

    def test_values(self):
        got = b0_check.stats([0.0, 3.0, 4.0])
        self.assertEqual(3, got['n'])
        self.assertAlmostEqual(7.0 / 3.0, got['mean'])
        self.assertAlmostEqual(4.0, got['max'])
        self.assertAlmostEqual((25.0 / 3.0) ** 0.5, got['rms'])


class SaturationRunsTest(unittest.TestCase):
    def test_no_saturation(self):
        self.assertEqual([], b0_check.saturation_runs([0.0, 0.1, 0.2], [False, False, False]))

    def test_single_run_closed(self):
        runs = b0_check.saturation_runs([0.0, 0.1, 0.2, 0.3], [False, True, True, False])
        self.assertEqual(1, len(runs))
        self.assertAlmostEqual(0.2, runs[0], places=9)

    def test_run_open_at_end_uses_last_time(self):
        runs = b0_check.saturation_runs([0.0, 0.1, 0.2], [False, True, True])
        self.assertAlmostEqual(0.1, runs[0], places=9)

    def test_two_runs(self):
        runs = b0_check.saturation_runs([0.0, 0.1, 0.2, 0.3, 0.4],
                                        [True, False, True, True, False])
        self.assertEqual(2, len(runs))
        self.assertAlmostEqual(0.1, runs[0], places=9)
        self.assertAlmostEqual(0.2, runs[1], places=9)

    def test_empty_input(self):
        self.assertEqual([], b0_check.saturation_runs([], []))


class FormatTest(unittest.TestCase):
    def test_none_is_dash(self):
        self.assertEqual('-', b0_check.fmt(None))

    def test_rounds(self):
        self.assertEqual('0.1235', b0_check.fmt(0.12345678))


if __name__ == '__main__':
    unittest.main()
