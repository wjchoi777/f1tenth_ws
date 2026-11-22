#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""/scan_raw를 맵에 맞춰(scan matching) 차의 맵 좌표를 독립적으로 추정한다. 분석·점검 전용이다.

쓰는 곳(2026-11-20 기본 bag 사후 보정):
  1) 녹화 시작 위치 교차 확인. 오도메트리로 환산한 "출발 마커 x + 녹화 전 이동 거리"와 맞는지 본다
  2) 주행 중 실제 방향(heading) 확인. 서보 명령을 적분한 odom yaw가 믿을 만한지 본다
  3) gain 교차 확인. 맵 정합으로 잰 이동 거리와 ERPM 적분 거리의 비율을 본다

AMCL과 독립적이다(AMCL은 쓰지 않는다). 다만 같은 라이다에서 나온 값이라 완전한 참값은 아니다
(docs/experiment_design.md 6.4절과 같은 한계). 제어 로직에는 넣지 않는다(CLAUDE.md 코드 규칙).

예) python tools/match_scan_map.py ~/f1tenth_ws/bags/20261120 --guess-from-report \
        ~/f1tenth_ws/bags/corrected/20261120/correction_report.json --out /tmp/match.json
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
from conf_speed.trial import load_yaml  # noqa: E402


def read_pgm(path):
    """P5 PGM(map_server가 쓰는 형식). 주석(#) 줄을 건너뛴다."""
    with open(path, 'rb') as stream:
        data = stream.read()
    fields, i = [], 0
    while len(fields) < 4:
        if data[i:i + 1] == b'#':
            while data[i:i + 1] not in (b'\n', b''):
                i += 1
        elif data[i:i + 1].isspace():
            i += 1
        else:
            j = i
            while not data[j:j + 1].isspace():
                j += 1
            fields.append(data[i:j])
            i = j
    i += 1
    magic, width, height, maxval = fields[0], int(fields[1]), int(fields[2]), int(fields[3])
    if magic != b'P5':
        raise ValueError('%s is not a binary PGM (P5)' % path)
    img = np.frombuffer(data[i:i + width * height], dtype=np.uint8).reshape(height, width)
    return img, maxval


def edt_1d(f):
    """Felzenszwalb & Huttenlocher 1차원 제곱거리 변환. scipy 없이 정확한 EDT를 만들려고 쓴다."""
    n = len(f)
    d = np.empty(n)
    v = np.zeros(n, dtype=np.intp)
    z = np.empty(n + 1)
    k = 0
    v[0] = 0
    z[0] = -np.inf
    z[1] = np.inf
    for q in range(1, n):
        while True:
            p = v[k]
            s = ((f[q] + q * q) - (f[p] + p * p)) / (2.0 * q - 2.0 * p)
            if s <= z[k]:
                k -= 1
            else:
                break
        k += 1
        v[k] = q
        z[k] = s
        z[k + 1] = np.inf
    k = 0
    for q in range(n):
        while z[k + 1] < q:
            k += 1
        p = v[k]
        d[q] = (q - p) * (q - p) + f[p]
    return d


def squared_edt(mask):
    """mask가 True인 칸까지의 제곱 유클리드 거리(칸 단위). 분리 가능 알고리즘으로 두 축을 차례로 돈다."""
    big = float(mask.size) * 4.0
    f = np.where(mask, 0.0, big)
    out = np.empty_like(f)
    for col in range(f.shape[1]):
        out[:, col] = edt_1d(f[:, col])
    res = np.empty_like(out)
    for row in range(out.shape[0]):
        res[row, :] = edt_1d(out[row, :])
    return res


class MapField(object):
    """맵의 장애물까지의 거리장(m). 맵 좌표 -> 거리를 이중선형 보간 없이 가장 가까운 칸으로 읽는다."""

    def __init__(self, map_yaml, pkg):
        cfg = load_yaml(map_yaml)
        img, maxval = read_pgm(os.path.join(os.path.dirname(map_yaml), cfg['image']))
        self.res = float(cfg['resolution'])
        self.origin = cfg['origin']
        # map_server 규약(negate 0): 점유 확률 p = (maxval - 값) / maxval
        p = (float(maxval) - img.astype(np.float64)) / float(maxval)
        if int(cfg.get('negate', 0)):
            p = 1.0 - p
        occ = p > float(cfg['occupied_thresh'])
        # PGM은 위에서 아래로 저장되고 맵 y는 아래에서 위로 올라간다.
        self.occ = np.flipud(occ)
        self.dist = np.sqrt(squared_edt(self.occ)) * self.res
        self.h, self.w = self.occ.shape

    def distance(self, xs, ys):
        """맵 좌표 배열 -> 장애물까지 거리(m). 맵 밖은 큰 값으로 둬서 정합에서 불리하게 만든다."""
        cx = np.floor((xs - self.origin[0]) / self.res).astype(np.intp)
        cy = np.floor((ys - self.origin[1]) / self.res).astype(np.intp)
        inside = (cx >= 0) & (cx < self.w) & (cy >= 0) & (cy < self.h)
        out = np.full(xs.shape, 5.0)
        out[inside] = self.dist[cy[inside], cx[inside]]
        return out


def scan_points(msg, stride, max_range):
    """scan -> 라이다 좌표계 점 배열. inf/nan과 범위를 벗어난 빔은 버린다."""
    rng = np.asarray(msg.ranges[::stride], dtype=np.float64)
    idx = np.arange(0, len(msg.ranges), stride)
    ang = msg.angle_min + idx * msg.angle_increment
    lo = msg.range_min if msg.range_min > 0 else 0.05
    hi = min(msg.range_max, max_range)
    ok = np.isfinite(rng) & (rng > lo) & (rng < hi)
    rng, ang = rng[ok], ang[ok]
    return np.vstack([rng * np.cos(ang), rng * np.sin(ang)])


def cost(field, pts, laser_x, pose, cap):
    """정합 비용: 스캔 점에서 가장 가까운 장애물까지 거리의 평균(대문자 cap으로 자른다).

    자른 거리를 쓰는 이유는 맵에 없는 물체(사람, 치운 물건)가 몇 개 섞여도 전체가 끌려가지 않게 하려는 것이다.
    """
    x, y, a = pose
    ca, sa = math.cos(a), math.sin(a)
    # 라이다는 base_link에서 x축으로 laser_x만큼 앞에 있다(회전 없음, tf_static).
    px = x + ca * (pts[0] + laser_x) - sa * pts[1]
    py = y + sa * (pts[0] + laser_x) + ca * pts[1]
    d = np.minimum(field.distance(px, py), cap)
    return float(np.mean(d * d))


def refine(field, pts, laser_x, pose, cap, steps):
    """패턴 탐색. 축마다 +-step을 시도해 좋아지면 받아들이고, 안 되면 step을 줄인다."""
    best = list(pose)
    bc = cost(field, pts, laser_x, best, cap)
    for dx, da in steps:
        improved = True
        while improved:
            improved = False
            for axis, step in ((0, dx), (1, dx), (2, da)):
                for sign in (1.0, -1.0):
                    cand = list(best)
                    cand[axis] += sign * step
                    cc = cost(field, pts, laser_x, cand, cap)
                    if cc < bc - 1e-12:
                        best, bc, improved = cand, cc, True
                        break
    return tuple(best), bc


def match_bag(path, field, laser_x, guess, course, args):
    import rosbag
    rows = []
    with rosbag.Bag(path) as bag:
        t0 = bag.get_start_time()
        scans = [(t.to_sec() - t0, msg) for unused, msg, t in bag.read_messages(topics=[args.scan_topic])]
    if not scans:
        raise SystemExit('%s: no %s' % (path, args.scan_topic))
    want = [0.0] + [t for t in np.arange(args.every, scans[-1][0], args.every)]
    picked, used = [], set()
    for target in want:
        i = min(range(len(scans)), key=lambda k: abs(scans[k][0] - target))
        if i not in used:
            used.add(i)
            picked.append(scans[i])
    corr = course['corridor']
    prev = None
    for rel, msg in picked:
        pts = scan_points(msg, args.stride, args.max_range)
        if pts.shape[1] < 50:
            continue
        if prev is None:
            # 첫 스캔만 넓게 찾는다. 출발 추정이 1~2m 틀릴 수 있어서 x를 훑는다.
            best, bc = None, None
            for dx in np.arange(-args.search, args.search + 1e-9, 0.25):
                x0 = guess[0] + dx
                seed = (x0, corr['slope'] * x0 + corr['intercept'], corr['heading'])
                cand, cc = refine(field, pts, laser_x, seed, args.cap,
                                  [(0.20, 0.04), (0.05, 0.01)])
                if bc is None or cc < bc:
                    best, bc = cand, cc
        else:
            best, bc = refine(field, pts, laser_x, prev, args.cap,
                              [(0.20, 0.04), (0.05, 0.01), (0.01, 0.002)])
        prev = best
        rows.append(dict(t=round(rel, 3), x=round(best[0], 4), y=round(best[1], 4),
                         yaw=round(best[2], 5), cost=round(bc, 5), n=int(pts.shape[1])))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+')
    parser.add_argument('--out', required=True)
    parser.add_argument('--guess-from-report', help='correct_odom.py의 correction_report.json')
    parser.add_argument('--scan-topic', dest='scan_topic', default='/scan_raw')
    parser.add_argument('--every', type=float, default=2.0, help='정합할 스캔 간격(s)')
    parser.add_argument('--stride', type=int, default=4, help='빔 몇 개마다 쓸지')
    parser.add_argument('--max-range', dest='max_range', type=float, default=10.0)
    parser.add_argument('--cap', type=float, default=0.5, help='정합 비용에서 자를 거리(m)')
    parser.add_argument('--search', type=float, default=2.5, help='첫 스캔 x 탐색 범위(m)')
    args = parser.parse_args()

    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    field = MapField(os.path.join(PKG, course['map']['yaml']), PKG)
    bringup = load_yaml(os.path.join(PKG, 'config', 'car_bringup.yaml'))
    laser_x = float(bringup['laser_static_tf']['x'])
    print('map %dx%d res %.3f, obstacles %d cells, laser x %.3f'
          % (field.w, field.h, field.res, int(field.occ.sum()), laser_x))

    guesses = {}
    if args.guess_from_report:
        with open(args.guess_from_report) as stream:
            rep = json.load(stream)
        for b in rep['bags']:
            guesses[os.path.basename(b['source'])] = b

    paths = []
    for p in args.bags:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                paths += [os.path.join(base, f) for f in files
                          if f.endswith('.bag') and not f.endswith('_corrected.bag')]
        else:
            paths.append(p)
    out = {}
    for path in sorted(set(paths)):
        name = os.path.basename(path)
        g = guesses.get(name)
        guess = g['start_pose_map'] if g else course['start_pose']
        rows = match_bag(path, field, laser_x, guess, course, args)
        first = rows[0]
        exp = guess[0]
        print('--- %s' % name)
        print('    first scan match x=%.3f y=%.3f yaw=%.4f cost=%.4f (odom guess x=%.3f, diff %+.3f m)'
              % (first['x'], first['y'], first['yaw'], first['cost'], exp, first['x'] - exp))
        yaws = [r['yaw'] for r in rows]
        xs = [r['x'] for r in rows]
        print('    matched %d scans, x %.2f -> %.2f, yaw min %+.3f max %+.3f'
              % (len(rows), xs[0], xs[-1], min(yaws), max(yaws)))
        out[name] = dict(expected_start_x=exp, rows=rows,
                         pre_move_m=g['pre_move_m'] if g else None,
                         recorded_s_m=g['recorded_s_m'] if g else None)
    with open(os.path.expanduser(args.out), 'w') as stream:
        json.dump(out, stream, indent=2, sort_keys=True)
    print('\n-> %s' % args.out)


if __name__ == '__main__':
    main()
