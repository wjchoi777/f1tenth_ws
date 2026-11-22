#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""재생한 L0 실행에서 AMCL이 주행 거리를 따라오는지 본다(docs/replay.md 7절 1번, roadmap 2.1).

기준(2026-11-20 사후 보정 절차): 주행 거리 1, 5, 10 m에서 AMCL x가 기댓값 +-tol 안에 있어야 한다.
기댓값은 "그 bag의 녹화 시작 위치 + 주행 거리"다(복도가 맵 +x와 거의 같은 방향이라 x로 본다).
열화 구간 끝까지 벗어나지 않는지도 같이 본다. 판정(GO/NO-GO)과는 별개의 연결 점검이다.

AMCL이 못 따라오면 L2 재생으로 넘어가지 않는다.

예) python tools/check_amcl_track.py ~/conf_speed_replay_corrected --out /tmp/amcl_track.json
"""
from __future__ import division, print_function

import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.trial import zone_of  # noqa: E402


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def find_runs(root):
    out = []
    for base, dirs, files in os.walk(os.path.expanduser(root)):
        if 'manifest.json' in files and 'replay.bag' in files:
            out.append(base)
    return sorted(out)


def series(run_dir):
    import rosbag
    with open(os.path.join(run_dir, 'manifest.json')) as stream:
        m = json.load(stream)
    amcl, dist = [], []
    with rosbag.Bag(os.path.join(run_dir, 'replay.bag')) as bag:
        for topic, msg, t in bag.read_messages(topics=['/amcl_pose', '/trial/distance']):
            if topic == '/amcl_pose':
                p = msg.pose.pose
                amcl.append((msg.header.stamp.to_sec(), p.position.x, p.position.y,
                             yaw_of(p.orientation)))
            else:
                dist.append((t.to_sec(), float(msg.data)))
    return m, amcl, dist


def at_distance(amcl, dist, target):
    """주행 거리가 target을 처음 넘은 시각에 가장 가까운 AMCL pose."""
    hit = next((t for t, s in dist if s >= target), None)
    if hit is None or not amcl:
        return None
    return min(amcl, key=lambda r: abs(r[0] - hit))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', help='replay_bags.py --out 폴더')
    parser.add_argument('--out')
    parser.add_argument('--tol', type=float, default=0.3, help='허용 오차(m)')
    parser.add_argument('--at', type=float, nargs='+', default=[1.0, 5.0, 10.0])
    parser.add_argument('--level', default='L0')
    args = parser.parse_args()

    results, failures = {}, []
    for run_dir in find_runs(args.root):
        m, amcl, dist = series(run_dir)
        if m.get('level') != args.level:
            continue
        name = m['run_id']
        init = m['start_pose']
        zones = m['zones']
        if not amcl:
            print('%-40s NO /amcl_pose' % name)
            failures.append(name)
            results[name] = dict(ok=False, reason='no /amcl_pose')
            continue
        checks, ok = [], True
        for target in args.at:
            row = at_distance(amcl, dist, target)
            if row is None:
                checks.append(dict(s=target, ok=False, reason='distance never reached'))
                ok = False
                continue
            exp = init[0] + target * math.cos(init[2])
            err = row[1] - exp
            good = abs(err) <= args.tol
            ok = ok and good
            checks.append(dict(s=target, amcl_x=round(row[1], 3), expected_x=round(exp, 3),
                               error=round(err, 3), ok=good))
        # 열화 구간 끝까지 본다. 구간 안 모든 AMCL 표본의 x 오차 최대값.
        deg = zones['degradation']
        worst, worst_s = 0.0, None
        for t, s in dist:
            if not deg[0] <= s < deg[1]:
                continue
            row = min(amcl, key=lambda r: abs(r[0] - t))
            err = abs(row[1] - (init[0] + s * math.cos(init[2])))
            if err > worst:
                worst, worst_s = err, s
        deg_ok = worst <= args.tol
        ok = ok and deg_ok
        results[name] = dict(ok=ok, checks=checks, deg_worst_error=round(worst, 3),
                             deg_worst_s=round(worst_s, 2) if worst_s is not None else None,
                             deg_ok=deg_ok, start_pose=init, degradation=deg,
                             amcl_x_first=round(amcl[0][1], 3), amcl_x_last=round(amcl[-1][1], 3),
                             amcl_yaw_last=round(amcl[-1][3], 4), n_amcl=len(amcl),
                             max_distance=round(max(s for unused, s in dist), 2))
        print('%-40s %s' % (name, 'OK' if ok else 'FAIL'))
        for c in checks:
            if 'amcl_x' in c:
                print('    s=%5.1f m  AMCL x %8.3f  expected %8.3f  err %+6.3f  %s'
                      % (c['s'], c['amcl_x'], c['expected_x'], c['error'], 'ok' if c['ok'] else 'OUT'))
            else:
                print('    s=%5.1f m  %s' % (c['s'], c['reason']))
        print('    degradation [%.2f, %.2f]: worst |err| %.3f m at s=%s  %s'
              % (deg[0], deg[1], worst, worst_s, 'ok' if deg_ok else 'OUT'))
        if not ok:
            failures.append(name)
    n = len(results)
    print('\n%d / %d %s runs track within %.2f m' % (n - len(failures), n, args.level, args.tol))
    if failures:
        print('FAILED: %s' % ', '.join(failures))
    if args.out:
        with open(os.path.expanduser(args.out), 'w') as stream:
            json.dump(dict(tol=args.tol, at=args.at, level=args.level, runs=results), stream,
                      indent=2, sort_keys=True)
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
