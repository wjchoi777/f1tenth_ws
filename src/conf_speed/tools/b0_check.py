#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""MPC B0 최소 검증(docs/mpc_b0_minimal_check.md)에서 bag 하나에서 볼 숫자를 뽑는다. 분석 전용.

이 검증은 연구 결론에 포함하지 않는다. 엔지니어링 확인용이다.

예) python tools/b0_check.py ~/conf_speed_trials/trial_007_B0_L0.bag --out /tmp/b0_007.json

/mpc/debug만 있으면 돈다. 메시지 정의는 bag 안에 들어 있어서 conf_speed를 빌드하지 않은 환경에서도
읽힌다. 숫자는 config/b0_check.yaml에 두고 코드에 박지 않는다(AGENTS.md).

보는 것: 모드별 주기 수, QP 실패, 풀이 시간 분위수, 횡오차·heading 오차, 조향 명령 평균,
조향 한계 도달 비율과 연속 포화 최장 시간, 속도.
조향 포화는 열화 구간에서 본다("지속적 조향 포화" 정의, docs/mpc_b0_minimal_check.md 2.1절).
그 한 항목만 통과 여부를 같이 내고(sustained), 나머지는 숫자만 낸다. 횡오차는 사전에 합의된
상한이 없으므로 기록만 한다.
"""
from __future__ import division, print_function

import argparse
import collections
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import load_yaml, zone_of  # noqa: E402


def percentile(values, q):
    if not values:
        return None
    s = sorted(values)
    return s[max(0, min(len(s) - 1, int(math.ceil(q / 100.0 * len(s))) - 1))]


def stats(values):
    if not values:
        return dict(n=0, mean=None, max=None, rms=None, p50=None, p95=None, p99=None)
    return dict(n=len(values), mean=sum(values) / len(values), max=max(values),
                rms=math.sqrt(sum(v * v for v in values) / len(values)),
                p50=percentile(values, 50), p95=percentile(values, 95), p99=percentile(values, 99))


def solver_ran(row):
    """이 주기에 OSQP를 실제로 호출했는가.

    MPC가 비활성(`disabled`)이거나 비상 정지(`estop`)인 주기에서는 QP를 아예 풀지 않고
    `solved=false, solver_status=0, iterations=0`으로 기록한다. OSQP는 한 번이라도 풀면
    status가 0이 아니므로(1 solved, 2 solved_inaccurate, -2 max_iter, -3 primal_infeasible ...)
    "status 0이면서 반복 0"을 풀이 미실행으로 가릴 수 있다. 모드 이름으로 거르지 않는 이유는
    모드가 늘어나도 집계가 따라가야 하기 때문이다.
    """
    return not (row['solver_status'] == 0 and row['iterations'] == 0)


def solve_counts(rows):
    """통과 기준 2(QP 실패 0회)에 쓰는 집계.

    2026-11-26 수정: 예전에는 bag의 모든 주기에서 `solved == false`를 셌다. 그러면 녹화가
    enable보다 먼저 시작된 bag에서 **풀이를 하지도 않은 비활성 주기**가 실패로 잡힌다
    (2026-11-23 B0 1회차에서 96건). 실제 실패는 솔버를 호출한 주기에서만 센다.
    원래 집계도 `solve_fail_raw`로 같이 남겨 과거 숫자를 추적할 수 있게 한다.
    """
    attempted = [r for r in rows if solver_ran(r)]
    skipped = [r for r in rows if not solver_ran(r)]
    failed = [r for r in attempted if not r['solved']]
    modes = collections.Counter(r['mode'] for r in skipped)
    fail_modes = collections.Counter(r['mode'] for r in failed)
    status = collections.Counter(r['solver_status'] for r in failed)
    return dict(solve_fail=len(failed),
                solve_fail_raw=sum(1 for r in rows if not r['solved']),
                attempted_cycles=len(attempted),
                not_attempted_cycles=len(skipped),
                not_attempted_modes=dict(modes),
                fail_modes=dict(fail_modes),
                fail_status=dict(status))


def saturation_runs(times, flags):
    """조향 포화가 연속으로 유지된 구간 길이(s) 목록. 가장 긴 것이 '지속적 포화' 판단 재료다.

    길이는 포화가 시작된 시각부터 **해제된 시각**까지로 잰다. 마지막 포화 샘플까지로 재는 것보다
    한 주기(20Hz면 0.05s) 길게 나오는데, 그쪽이 기준을 조금 더 엄하게 만들어서 안전 쪽이다.
    구간이 끝까지 열려 있으면 마지막 샘플 시각까지로 잘라 센다.
    """
    runs, start = [], None
    for t, f in zip(times, flags):
        if f and start is None:
            start = t
        elif not f and start is not None:
            runs.append(t - start)
            start = None
    if start is not None and times:
        runs.append(times[-1] - start)
    return runs


def saturation(rows, limit, sustained_s):
    """조향 포화 요약. sustained가 True면 '지속적 조향 포화'(통과 기준 3 위반)다.

    기준은 결과를 보기 전에 정했다(2026-11-23): 열화 구간에서 |조향| >= limit이 sustained_s 이상 연속.
    """
    flags = [abs(r['steering']) >= limit for r in rows]
    runs = saturation_runs([r['t'] for r in rows], flags)
    longest = max(runs) if runs else 0.0
    return dict(cycles=len(rows), limit_rad=limit, sustained_s=sustained_s,
                frac=sum(1 for f in flags if f) / len(flags) if flags else None,
                longest_s=longest, runs=len(runs),
                positive=sum(1 for r in rows if r['steering'] >= limit),
                negative=sum(1 for r in rows if r['steering'] <= -limit),
                sustained=longest >= sustained_s)


def analyze(bag_path, cfg, course):
    import rosbag
    rows = []
    with rosbag.Bag(bag_path) as bag:
        topics = bag.get_type_and_topic_info().topics
        if cfg['debug_topic'] not in topics:
            raise SystemExit('%s가 bag에 없다: %s' % (cfg['debug_topic'], bag_path))
        for unused, msg, t in bag.read_messages(topics=[cfg['debug_topic']]):
            rows.append(dict(t=t.to_sec(), mode=msg.mode, e_y=msg.e_y, e_psi=msg.e_psi, v=msg.v,
                             steering=msg.steering_cmd, speed_cmd=msg.speed_cmd, solved=bool(msg.solved),
                             solver_status=int(msg.solver_status), iterations=int(msg.iterations),
                             solve_ms=msg.solve_time_ms, slack=bool(msg.slack_used),
                             distance=msg.distance, has_distance=bool(msg.has_distance)))
    if not rows:
        raise SystemExit('%s에 메시지가 없다' % cfg['debug_topic'])
    max_steer = float(course['vehicle']['max_steering'])
    limit = float(cfg['saturation_abs_rad'])
    sustained_s = float(cfg['sustained_s'])
    zone = cfg['zone']
    sel = [r for r in rows if r['mode'] == 'drive']
    zoned = [r for r in sel if r['has_distance'] and zone_of(r['distance'], course['zones']) == zone]
    modes = {}
    for r in rows:
        modes[r['mode']] = modes.get(r['mode'], 0) + 1
    steer = [r['steering'] for r in sel]
    counts = solve_counts(rows)
    out = dict(
        bag=os.path.basename(bag_path), cycles=len(rows), modes=modes,
        drive_cycles=len(sel), zone=zone, zone_cycles=len(zoned),
        # 기준 2는 솔버를 호출한 주기만 센다(solver_ran). 예전 집계는 solve_fail_raw에 남긴다
        solve_fail=counts['solve_fail'],
        solve_fail_raw=counts['solve_fail_raw'],
        solve_attempted_cycles=counts['attempted_cycles'],
        solve_not_attempted_cycles=counts['not_attempted_cycles'],
        solve_not_attempted_modes=counts['not_attempted_modes'],
        solve_fail_modes=counts['fail_modes'],
        solve_fail_status=counts['fail_status'],
        slack_cycles=sum(1 for r in rows if r['slack']),
        solve_time_ms=stats([r['solve_ms'] for r in rows if r['solved']]),
        # 횡오차와 heading 오차는 AMCL pose로 계산한 제어 수렴 지표다. 절대 위치 오차가 아니다
        # (docs/mpc_tuning.md 3절 한계). 기록만 한다.
        abs_e_y=stats([abs(r['e_y']) for r in zoned]),
        abs_e_psi=stats([abs(r['e_psi']) for r in zoned]),
        e_y_signed_mean=sum(r['e_y'] for r in zoned) / len(zoned) if zoned else None,
        steering_mean=sum(steer) / len(steer) if steer else None,
        steering_abs_mean=sum(abs(s) for s in steer) / len(steer) if steer else None,
        steering_min=min(steer) if steer else None, steering_max=max(steer) if steer else None,
        steering_limit_rad=limit, max_steering_rad=max_steer,
        # 통과 기준 3은 열화 구간에서 본다. 한쪽으로만 포화하는지(positive/negative)는
        # 앞바퀴 정렬이 틀어진 상태의 증거가 된다
        saturation=saturation(zoned, limit, sustained_s),
        # 참고: 주행 구간 전체. 판정에 쓰지 않는다
        saturation_drive=saturation(sel, limit, sustained_s),
        speed=stats([r['v'] for r in sel]),
        speed_cmd=stats([r['speed_cmd'] for r in sel]),
        distance_max=max([r['distance'] for r in rows if r['has_distance']] or [None]))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+')
    parser.add_argument('--out', help='JSON 출력 경로')
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'b0_check.yaml'))
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    results = []
    for path in args.bags:
        r = analyze(os.path.expanduser(path), cfg, course)
        results.append(r)
        print('--- %s' % r['bag'])
        print('    주기 %d, drive %d, %s 구간 %d, QP 실패 %d, slack %d'
              % (r['cycles'], r['drive_cycles'], r['zone'], r['zone_cycles'], r['solve_fail'],
                 r['slack_cycles']))
        print('    풀이 호출 %d주기, 미실행 %d주기 %s (미실행은 실패로 세지 않는다. 옛 집계 solve_fail_raw %d)'
              % (r['solve_attempted_cycles'], r['solve_not_attempted_cycles'],
                 r['solve_not_attempted_modes'] or '{}', r['solve_fail_raw']))
        st = r['solve_time_ms']
        print('    풀이 시간 ms: p50 %s, p95 %s, p99 %s, max %s'
              % (fmt(st['p50']), fmt(st['p95']), fmt(st['p99']), fmt(st['max'])))
        print('    |e_y| 평균 %s, 최대 %s (기록만, 절대 위치 오차가 아니다)'
              % (fmt(r['abs_e_y']['mean']), fmt(r['abs_e_y']['max'])))
        print('    |e_psi| 평균 %s, 최대 %s' % (fmt(r['abs_e_psi']['mean']), fmt(r['abs_e_psi']['max'])))
        print('    조향 평균 %s (|.| 평균 %s), 범위 [%s, %s]'
              % (fmt(r['steering_mean']), fmt(r['steering_abs_mean']), fmt(r['steering_min']),
                 fmt(r['steering_max'])))
        sat = r['saturation']
        print('    조향 포화(열화 구간, |조향| >= %s rad): 비율 %s, 최장 연속 %.2fs (%d구간), +%d / -%d'
              % (fmt(sat['limit_rad']), fmt(sat['frac']), sat['longest_s'], sat['runs'],
                 sat['positive'], sat['negative']))
        print('    지속적 조향 포화(>= %.1fs 연속): %s   <- 통과 기준 3'
              % (sat['sustained_s'], 'YES (기준 위반)' if sat['sustained'] else 'no'))
        dsat = r['saturation_drive']
        print('    (참고) 주행 전체 포화 비율 %s, 최장 연속 %.2fs'
              % (fmt(dsat['frac']), dsat['longest_s']))
        print('    속도 평균 %s, 최대 %s, 주행 거리 최대 %s'
              % (fmt(r['speed']['mean']), fmt(r['speed']['max']), fmt(r['distance_max'])))
    if args.out:
        with open(os.path.expanduser(args.out), 'w') as stream:
            json.dump(results, stream, indent=2, sort_keys=True)
        print('-> %s' % args.out)


def fmt(v, digits=4):
    if v is None:
        return '-'
    return ('%.' + str(digits) + 'g') % v


if __name__ == '__main__':
    main()
