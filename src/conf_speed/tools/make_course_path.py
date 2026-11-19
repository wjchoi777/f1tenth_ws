#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""config/course.yaml로 기준 경로 CSV(x, y, yaw, s, curvature)를 만들고 곡률과 여유 거리를 검사한다.

boxes.count가 0이면 직선(중심선), 2면 S자 경로다. 박스 여유는 course.yaml 좌표로 계산하고,
벽 여유는 map.yaml의 맵으로 계산한다(S자로 가면 박스를 놓고 다시 딴 맵으로 바꾼다).
예) python tools/make_course_path.py
    python tools/make_course_path.py --no-map        # 맵 없이 곡률과 박스 여유만
    python tools/make_course_path.py --preset chicane_remapped --boxes 2   # S자 선택지 검사
곡률이 조향 한계를 넘거나 여유가 부족하면 0이 아닌 값으로 끝나고 고칠 방법을 출력한다.
"""
from __future__ import division, print_function

import argparse
import csv
import math
import os
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, 'src'))

from conf_speed.course import (GridMap, box_clearances, build_path, curvature_limit,  # noqa: E402
                               lateral_keypoints, layout_name, load_course, min_transition_length,
                               peak_curvature, transitions)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'course.yaml'))
    parser.add_argument('--no-map', action='store_true', help='맵 벽 여유 계산을 건너뛴다')
    parser.add_argument('--preset', default=None, help='zones_preset 대신 쓸 구간 배치(예: chicane_remapped)')
    parser.add_argument('--boxes', type=int, default=None, help='boxes.count 대신 쓸 박스 수(0 또는 2)')
    parser.add_argument('--out', default=None, help='CSV 경로(기본: course.yaml의 path.csv)')
    args = parser.parse_args()
    course = load_course(args.config, args.preset, args.boxes)
    veh, pcfg = course['vehicle'], course['path']
    kmax = curvature_limit(veh)
    kdesign = kmax * veh['curvature_design_ratio']
    ok = True

    layout = layout_name(course)
    keys = lateral_keypoints(course)
    pts = build_path(course)
    print('layout: %s (boxes.count %d, zones_preset %s)' % (layout, course['boxes']['count'], course['zones_preset']))
    print('zones: ' + ', '.join('%s %.1f..%.1f' % (k, v[0], v[1]) for k, v in
                                sorted(course['zones'].items(), key=lambda kv: kv[1][0])))
    peak = max(pts, key=lambda p: abs(p['curvature']))
    print('vehicle: wheelbase %.3f m, max steering %.3f rad -> curvature limit %.3f 1/m (R_min %.2f m)'
          % (veh['wheelbase'], veh['max_steering'], kmax, 1.0 / kmax))
    print('design limit (x%.2f): %.3f 1/m (R %.2f m)' % (veh['curvature_design_ratio'], kdesign, 1.0 / kdesign))
    print('path: %d points, station 0..%.2f m, path length %.3f m (S-curve adds %.3f m)'
          % (len(pts), pts[-1]['station'], pts[-1]['s'], pts[-1]['s'] - pts[-1]['station']))
    if abs(peak['curvature']) < 1e-9:
        print('max |curvature| 0 (straight path)')
    else:
        print('max |curvature| %.3f 1/m at station %.2f (%.0f%% of limit, R %.2f m)'
              % (abs(peak['curvature']), peak['station'], 100.0 * abs(peak['curvature']) / kmax,
                 1.0 / abs(peak['curvature'])))
    print('lateral keypoints (station, lateral): ' + ', '.join('(%.2f, %+.2f)' % k for k in keys))
    for s0, s1, d in transitions(keys):
        k = peak_curvature(d, s1 - s0)
        need = min_transition_length(d, kdesign)
        flag = 'ok' if k <= kdesign else 'OVER design'
        print('  transition %.2f..%.2f (L %.2f m, dlat %+.2f): peak k %.3f -> %s (L >= %.2f m needed; '
              'or |dlat| <= %.2f m at this L)' % (s0, s1, s1 - s0, d, k, flag, need,
                                                  2.0 * kdesign * (s1 - s0) ** 2 / math.pi ** 2))
        if k > kdesign:
            ok = False
    if abs(peak['curvature']) > kmax:
        ok = False
        print('ERROR: curvature exceeds the steering limit')
    if not ok:
        print('FIX: widen box spacing (s difference) or shorten hold (hold_margin, box length) to lengthen '
              'the transitions above, or reduce path_offset/box lateral to shrink dlat.')

    half_w = veh['width'] / 2.0
    for name, (clear, st) in sorted(box_clearances(course, pts).items()):
        flag = 'ok' if clear >= pcfg['min_box_clearance'] else 'BELOW %.2f' % pcfg['min_box_clearance']
        print('box %s: min clearance (vehicle width %.2f included) %.3f m at station %.2f -> %s'
              % (name, veh['width'], clear, st, flag))
        if clear < pcfg['min_box_clearance']:
            ok = False

    if not args.no_map:
        grid = GridMap(os.path.join(PKG, course['map']['yaml']))
        xy = [(p['x'], p['y']) for p in pts]
        # 미지 셀을 장애물로 볼 때와 아닐 때를 같이 낸다. 차이가 크면 그 구간은 맵이 덜 그려진 곳이다.
        with_unknown = grid.clearances(xy, True, isolated_max_neighbors=pcfg.get('unknown_isolated_max_neighbors', -1))
        occ_only = grid.clearances(xy, False)
        # 출발점 바로 뒤는 매핑을 시작할 때 라이다(270도) 뒤쪽 사각이라 미지로 남는다. 차가 그 자리에 놓여 있던 곳이므로
        # 이 station 앞에서는 미지 셀을 장애물로 보지 않는다(occupied는 그대로 검사).
        s_from = pcfg.get('unknown_check_from_station', None)
        if s_from is not None:
            with_unknown = [o if q['station'] < s_from else u for u, o, q in zip(with_unknown, occ_only, pts)]
            print('unknown cells ignored before station %.2f (lidar blind area behind the start pose)' % s_from)
        print('map %s: min clearance to obstacles per zone (vehicle width included)'
              % os.path.basename(grid.yaml_path))
        print('  %-12s %-13s %26s %26s' % ('zone', 'station', 'occupied only', 'occupied + unknown'))
        for zone, (z0, z1) in sorted(course['zones'].items(), key=lambda kv: kv[1][0]):
            if zone == 'chicane' and layout == 'straight':
                continue
            idx = [j for j, p in enumerate(pts) if z0 <= p['station'] <= z1]
            if not idx:
                continue
            a = min(idx, key=lambda j: occ_only[j])
            b = min(idx, key=lambda j: with_unknown[j])
            print('  %-12s %5.2f..%5.2f   %6.3f m @ st %5.2f x %6.2f   %6.3f m @ st %5.2f x %6.2f'
                  % (zone, z0, z1, occ_only[a] - half_w, pts[a]['station'], pts[a]['x'],
                     with_unknown[b] - half_w, pts[b]['station'], pts[b]['x']))
        cl = with_unknown if pcfg['unknown_is_obstacle'] else occ_only
        i = min(range(len(cl)), key=lambda j: cl[j])
        if cl[i] - half_w < pcfg['min_wall_clearance']:
            ok = False
            print('WARNING: min clearance %.3f m < min_wall_clearance %.2f at station %.2f (x %.2f, y %.2f). '
                  'If it is in an unknown area, re-map that part.'
                  % (cl[i] - half_w, pcfg['min_wall_clearance'], pts[i]['station'], pts[i]['x'], pts[i]['y']))

    out = args.out or os.path.join(PKG, pcfg['csv'].format(layout=layout))
    with open(out, 'w') as f:
        w = csv.writer(f)
        w.writerow(['x', 'y', 'yaw', 's', 'curvature'])
        for p in pts:
            w.writerow(['%.4f' % p['x'], '%.4f' % p['y'], '%.5f' % p['yaw'], '%.4f' % p['s'],
                        '%.5f' % p['curvature']])
    print('wrote %s' % out)
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
