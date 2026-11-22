#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""북쪽 기둥을 지나는 시점으로 speed_to_erpm_gain을 독립적으로 교차 확인한다. 분석 전용이다.

왜 이 방법인가: 복도가 긴 직선이라 스캔 정합은 복도 방향(x)으로 정보가 거의 없다(그래서 이 실험의
열화 구간을 거기에 뒀다). 그래서 정합으로 이동 거리를 재면 특징 없는 구간에서 멈춰 버린다.
대신 맵에서 x를 아는 기둥(북쪽 벽에서 0.4m 돌출)을 지나는 순간만 /scan_raw로 찾고,
기둥 사이의 맵 거리와 그 사이 ERPM 적분 거리를 비교한다. 기둥 간 거리는 줄자 실측과 맞춘 값이다
(course.yaml 주석: 첫째 기둥 가까운 면 -> 둘째 기둥 가까운 면 900cm).

  g_true = g_used * (ERPM 적분 거리) / (맵 기둥 간 거리)

진행 방향(맵 +x = 서쪽)에서 북쪽은 차의 오른쪽이다(course.yaml: +y가 남쪽 = 진행 방향 왼쪽).
그래서 오른쪽(-y) 빔으로 북쪽 벽까지 거리를 재고, 기둥에서 약 0.4m 줄어드는 곳을 찾는다.

예) python tools/pillar_gain.py ~/f1tenth_ws/bags/corrected/20261120 --out /tmp/pillar.json
"""
from __future__ import division, print_function

import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.course import load_course  # noqa: E402

# 북쪽 기둥(맵 x, 가까운 면 ~ 먼 면). course.yaml 주석의 "특징(맵 x)"과 같다.
PILLARS = [(3.73, 4.63), (12.78, 13.68), (21.9, 22.8)]


def wall_profile(msg, half_window, laser_x):
    """오른쪽(북쪽) 벽까지의 수직 거리 중앙값. 기둥에서 약 0.4m 줄어든다."""
    n = len(msg.ranges)
    rng = np.asarray(msg.ranges, dtype=np.float64)
    ang = msg.angle_min + np.arange(n) * msg.angle_increment
    # 오른쪽 정면(-pi/2) 주변 빔만 쓴다. 수직 거리 = -r*sin(angle).
    sel = (ang > -math.pi / 2 - half_window) & (ang < -math.pi / 2 + half_window)
    sel &= np.isfinite(rng) & (rng > 0.05) & (rng < 6.0)
    if sel.sum() < 5:
        return float('nan')
    return float(np.median(-rng[sel] * np.sin(ang[sel])))


def crossings(station, lateral, drop, min_gap):
    """벽 거리가 drop 이상 줄어든 구간들의 중앙 station. 기둥을 지난 구간이다."""
    lat = np.asarray(lateral)
    st = np.asarray(station)
    ok = np.isfinite(lat)
    lat, st = lat[ok], st[ok]
    if len(lat) < 20:
        return []
    base = float(np.median(lat))
    inside = lat < base - drop
    out = []
    i = 0
    while i < len(inside):
        if not inside[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(inside) and inside[j + 1]:
            j += 1
        if st[j] - st[i] >= min_gap:
            out.append(dict(s_mid=float(0.5 * (st[i] + st[j])), s_in=float(st[i]), s_out=float(st[j]),
                            width=float(st[j] - st[i]), depth=float(base - np.min(lat[i:j + 1]))))
        i = j + 1
    return out, base


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+', help='보정 bag 파일 또는 폴더')
    parser.add_argument('--out', required=True)
    parser.add_argument('--gain-used', dest='gain_used', type=float, default=7630.0)
    parser.add_argument('--half-window', dest='half_window', type=float, default=0.25,
                        help='오른쪽 정면 기준 각도 창(rad)')
    parser.add_argument('--drop', type=float, default=0.22, help='기둥으로 볼 벽 거리 감소(m)')
    parser.add_argument('--min-width', dest='min_width', type=float, default=0.35,
                        help='기둥으로 볼 최소 구간 길이(m)')
    args = parser.parse_args()

    import rosbag
    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    from conf_speed.trial import load_yaml
    laser_x = float(load_yaml(os.path.join(PKG, 'config', 'car_bringup.yaml'))['laser_static_tf']['x'])

    paths = []
    for p in args.bags:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                paths += [os.path.join(base, f) for f in files if f.endswith('.bag')]
        else:
            paths.append(p)

    centers = [0.5 * (a + b) for a, b in PILLARS]
    print('pillar centers (map x): %s' % ', '.join('%.2f' % c for c in centers))
    print('pillar gaps (map, m):   1-2 %.2f, 2-3 %.2f, 1-3 %.2f'
          % (centers[1] - centers[0], centers[2] - centers[1], centers[2] - centers[0]))
    out, gains = {}, []
    for path in sorted(set(paths)):
        name = os.path.basename(path)
        st, lat = [], []
        with rosbag.Bag(path) as bag:
            dist = [(t.to_sec(), m.data) for u, m, t in bag.read_messages(topics=['/trial/distance'])]
            if not dist:
                print('%s: no /trial/distance' % name)
                continue
            dt = [p[0] for p in dist]
            dv = [p[1] for p in dist]
            for unused, msg, t in bag.read_messages(topics=['/scan_raw']):
                st.append(float(np.interp(t.to_sec(), dt, dv)))
                lat.append(wall_profile(msg, args.half_window, laser_x))
        found, base = crossings(st, lat, args.drop, args.min_width)
        # station -> 맵 x (course.yaml: station = 맵 x + 1.77)
        shift = -course['start_pose'][0]
        rows = [dict(f, map_x_from_station=round(f['s_mid'] - shift, 3)) for f in found]
        print('--- %s  (wall base %.3f m, %d pillar-like dips)' % (name, base, len(rows)))
        for r in rows:
            print('      station %7.2f  (map x %6.2f)  width %.2f  depth %.2f'
                  % (r['s_mid'], r['map_x_from_station'], r['width'], r['depth']))
        est = None
        if len(rows) >= 2:
            # 앞의 두 기둥만 쓴다. 세 번째는 정지 구간 뒤라 맵 품질이 떨어진다.
            ds = rows[1]['s_mid'] - rows[0]['s_mid']
            dx = centers[1] - centers[0]
            est = args.gain_used * ds / dx
            gains.append(est)
            print('      pillar 1->2: odom %.3f m vs map %.3f m -> gain %.0f' % (ds, dx, est))
        out[name] = dict(wall_base=base, dips=rows, gain_estimate=est)
    if gains:
        g = np.array(gains)
        print('\ngain from pillar 1->2 over %d bags: mean %.0f, std %.0f (CV %.1f%%), min %.0f, max %.0f'
              % (len(g), g.mean(), g.std(), 100 * g.std() / g.mean(), g.min(), g.max()))
        print('assumed in correction: %.0f -> ratio %.4f' % (args.gain_used, g.mean() / args.gain_used))
    with open(os.path.expanduser(args.out), 'w') as stream:
        json.dump(dict(gain_used=args.gain_used, pillars=PILLARS, bags=out), stream, indent=2, sort_keys=True)
    print('-> %s' % args.out)


if __name__ == '__main__':
    main()
