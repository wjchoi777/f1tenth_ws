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


class SaturationTest(unittest.TestCase):
    """통과 기준 3: 열화 구간에서 |조향| >= 0.20 rad가 1.0초 이상 연속이면 '지속적 포화'다."""

    def rows(self, pairs):
        return [dict(t=t, steering=d) for t, d in pairs]

    def test_no_saturation(self):
        got = b0_check.saturation(self.rows([(0.0, 0.0), (0.05, 0.1)]), 0.20, 1.0)
        self.assertFalse(got['sustained'])
        self.assertAlmostEqual(0.0, got['frac'])
        self.assertAlmostEqual(0.0, got['longest_s'])

    def test_short_burst_is_not_sustained(self):
        # 20Hz에서 10주기 포화. 길이는 포화 시작부터 해제 시각까지로 재므로 0.50s다
        pairs = [(0.05 * i, 0.21 if i < 10 else 0.0) for i in range(40)]
        got = b0_check.saturation(self.rows(pairs), 0.20, 1.0)
        self.assertAlmostEqual(0.50, got['longest_s'], places=9)
        self.assertFalse(got['sustained'])

    def test_one_second_is_sustained(self):
        pairs = [(0.05 * i, 0.21 if i < 20 else 0.0) for i in range(40)]
        got = b0_check.saturation(self.rows(pairs), 0.20, 1.0)
        self.assertAlmostEqual(1.0, got['longest_s'], places=9)
        self.assertTrue(got['sustained'])

    def test_just_under_one_second_is_not_sustained(self):
        pairs = [(0.05 * i, 0.21 if i < 19 else 0.0) for i in range(40)]
        got = b0_check.saturation(self.rows(pairs), 0.20, 1.0)
        self.assertAlmostEqual(0.95, got['longest_s'], places=9)
        self.assertFalse(got['sustained'])

    def test_counts_sign(self):
        got = b0_check.saturation(self.rows([(0.0, 0.21), (0.05, -0.21), (0.1, 0.0)]), 0.20, 1.0)
        self.assertEqual(1, got['positive'])
        self.assertEqual(1, got['negative'])
        self.assertAlmostEqual(2.0 / 3.0, got['frac'])

    def test_threshold_is_inclusive(self):
        got = b0_check.saturation(self.rows([(0.0, 0.20)]), 0.20, 1.0)
        self.assertEqual(1, got['positive'])

    def test_empty(self):
        got = b0_check.saturation([], 0.20, 1.0)
        self.assertIsNone(got['frac'])
        self.assertFalse(got['sustained'])


class SolveCountsTest(unittest.TestCase):
    """통과 기준 2: QP 실패는 **솔버를 호출한 주기**에서만 센다(2026-11-26 수정).

    근거: 2026-11-23 B0 1회차 bag은 녹화가 enable보다 4.6초 먼저 시작돼 비활성(disabled)
    주기 96개가 들어갔고, 옛 집계가 그것을 전부 실패로 셌다.
    """

    def row(self, mode, solved, status, iterations):
        return dict(mode=mode, solved=solved, solver_status=status, iterations=iterations)

    def test_inactive_cycles_are_not_failures(self):
        rows = ([self.row('disabled', False, 0, 0)] * 96 +
                [self.row('drive', True, 1, 25)] * 842)
        got = b0_check.solve_counts(rows)
        self.assertEqual(0, got['solve_fail'])
        self.assertEqual(96, got['solve_fail_raw'])        # 옛 집계도 같이 남긴다
        self.assertEqual(96, got['not_attempted_cycles'])
        self.assertEqual(842, got['attempted_cycles'])
        self.assertEqual({'disabled': 96}, got['not_attempted_modes'])

    def test_estop_cycles_are_not_failures(self):
        # 비상 정지 중에도 QP를 풀지 않는다(204 회차에서 396주기)
        rows = [self.row('estop', False, 0, 0)] * 396 + [self.row('drive', True, 1, 30)] * 328
        got = b0_check.solve_counts(rows)
        self.assertEqual(0, got['solve_fail'])
        self.assertEqual(396, got['solve_fail_raw'])
        self.assertEqual({'estop': 396}, got['not_attempted_modes'])

    def test_real_failure_is_counted(self):
        # 실제 실패는 솔버가 돌고 status가 0이 아니다(-3 primal_infeasible, 2 solved_inaccurate)
        rows = [self.row('drive', True, 1, 20),
                self.row('drive', False, -3, 4000),
                self.row('drive', False, 2, 180),
                self.row('disabled', False, 0, 0)]
        got = b0_check.solve_counts(rows)
        self.assertEqual(2, got['solve_fail'])
        self.assertEqual(3, got['solve_fail_raw'])
        self.assertEqual({'drive': 2}, got['fail_modes'])
        self.assertEqual({-3: 1, 2: 1}, got['fail_status'])

    def test_status_zero_with_iterations_still_counts(self):
        # status가 0인데 반복이 있으면 풀이를 한 것으로 본다(보수적으로 실패로 센다)
        rows = [self.row('drive', False, 0, 7)]
        got = b0_check.solve_counts(rows)
        self.assertEqual(1, got['solve_fail'])

    def test_empty(self):
        got = b0_check.solve_counts([])
        self.assertEqual(0, got['solve_fail'])
        self.assertEqual(0, got['solve_fail_raw'])
        self.assertEqual(0, got['attempted_cycles'])


class SolverRanTest(unittest.TestCase):
    def test_not_run(self):
        self.assertFalse(b0_check.solver_ran(dict(solver_status=0, iterations=0)))

    def test_run(self):
        self.assertTrue(b0_check.solver_ran(dict(solver_status=1, iterations=25)))
        self.assertTrue(b0_check.solver_ran(dict(solver_status=-3, iterations=4000)))


class FormatTest(unittest.TestCase):
    def test_none_is_dash(self):
        self.assertEqual('-', b0_check.fmt(None))

    def test_rounds(self):
        self.assertEqual('0.1235', b0_check.fmt(0.12345678))


if __name__ == '__main__':
    unittest.main()
