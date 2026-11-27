#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Global scan-to-map matching (likelihood field, brute-force grid) for the first and last
/scan_raw of a bag, plus the x-profile of best score to show along-track ambiguity.
Usage: mapmatch.py MAP_YAML BAG [BAG...]"""
from __future__ import print_function
import sys, math, os
import numpy as np
import rosbag

def load_map(yaml_path):
    meta = {}
    for line in open(yaml_path):
        if ':' in line:
            k, v = line.split(':', 1); meta[k.strip()] = v.strip()
    res = float(meta['resolution']); org = [float(x) for x in meta['origin'].strip('[]').split(',')]
    f = open(os.path.join(os.path.dirname(yaml_path), meta['image']), 'rb').read()
    parts = []; i = 0
    while len(parts) < 4:
        while f[i:i+1].isspace(): i += 1
        if f[i:i+1] == b'#':
            while f[i:i+1] != b'\n': i += 1
            continue
        j = i
        while not f[j:j+1].isspace(): j += 1
        parts.append(f[i:j]); i = j
    i += 1; w, h = int(parts[1]), int(parts[2])
    img = np.frombuffer(f[i:i+w*h], dtype=np.uint8).reshape(h, w)[::-1]  # row 0 = y min
    occ = img < 100
    # chamfer distance transform (cells), two passes, vectorised per row
    INF = 1e6; d = np.where(occ, 0.0, INF)
    a, bdiag = 1.0, math.sqrt(2)
    for y in range(h):
        if y > 0:
            d[y] = np.minimum(d[y], d[y-1] + a)
            d[y, 1:] = np.minimum(d[y, 1:], d[y-1, :-1] + bdiag)
            d[y, :-1] = np.minimum(d[y, :-1], d[y-1, 1:] + bdiag)
        for x in range(1, w): d[y, x] = min(d[y, x], d[y, x-1] + a)
    for y in range(h-1, -1, -1):
        if y < h-1:
            d[y] = np.minimum(d[y], d[y+1] + a)
            d[y, 1:] = np.minimum(d[y, 1:], d[y+1, :-1] + bdiag)
            d[y, :-1] = np.minimum(d[y, :-1], d[y+1, 1:] + bdiag)
        for x in range(w-2, -1, -1): d[y, x] = min(d[y, x], d[y, x+1] + a)
    dist = d * res
    free = img > 250
    return dist, free, res, org

def scan_pts(m, laser_x=0.24):
    r = np.array(m.ranges, float); a = m.angle_min + np.arange(len(r))*m.angle_increment
    ok = np.isfinite(r) & (r > 0.1) & (r < 15.0)
    p = np.c_[r[ok]*np.cos(a[ok]) + laser_x, r[ok]*np.sin(a[ok])]  # in base_link
    return p[::4]

def score(p, dist, res, org, xs, ys, ths, sigma=0.1):
    H, W = dist.shape; best = np.full((len(xs),), -1.0); arg = [None]*len(xs)
    for th in ths:
        c, s = math.cos(th), math.sin(th)
        q = np.c_[c*p[:,0]-s*p[:,1], s*p[:,0]+c*p[:,1]]
        for yi, y in enumerate(ys):
            gx = ((xs[:,None] + q[None,:,0] - org[0]) / res).astype(int)
            gy = ((y + q[None,:,1] - org[1]) / res).astype(int)
            gy = np.repeat(gy, len(xs), 0)
            inside = (gx >= 0) & (gx < W) & (gy >= 0) & (gy < H)
            dd = np.where(inside, dist[np.clip(gy,0,H-1), np.clip(gx,0,W-1)], 1.0)
            sc = np.exp(-(dd**2)/(2*sigma**2)).mean(1)
            upd = sc > best
            best[upd] = sc[upd]
            for k in np.where(upd)[0]: arg[k] = (xs[k], y, th)
    return best, arg

def match(p, dist, free, res, org):
    xs = np.arange(-1.5, 51.0, 0.1); ys = np.arange(-1.2, 1.21, 0.1); ths = np.arange(-0.3, 0.301, 0.03)
    best, arg = score(p, dist, res, org, xs, ys, ths)
    k = int(best.argmax()); x0, y0, t0 = arg[k]
    # refine
    xs2 = np.arange(x0-0.2, x0+0.201, 0.02); ys2 = np.arange(y0-0.1, y0+0.101, 0.02); ths2 = np.arange(t0-0.03, t0+0.031, 0.005)
    b2, a2 = score(p, dist, res, org, xs2, ys2, ths2)
    kk = int(b2.argmax())
    # ambiguity: second-best local peak at least 2 m away
    far = np.abs(xs - x0) > 2.0
    k2 = int(np.where(far, best, -1).argmax())
    return a2[kk], float(b2[kk]), (float(xs[k2]), float(best[k2])), xs, best

if __name__ == '__main__':
    dist, free, res, org = load_map(sys.argv[1])
    print('map loaded', dist.shape)
    for bag in sys.argv[2:]:
        b = rosbag.Bag(bag); t0 = b.get_start_time()
        sc = [(t.to_sec()-t0, m) for _, m, t in b.read_messages(topics=['/scan_raw'])]; b.close()
        name = bag.split('/')[-1]
        res_ = {}
        for lab, (tt, m) in [('first', sc[0]), ('last', sc[-1])]:
            pose, s, (x2, s2), xs, best = match(scan_pts(m), dist, free, res, org)
            res_[lab] = pose
            prof = ' '.join('%.0f:%.2f' % (xs[i], best[i]) for i in range(0, len(xs), 25))
            print('%s %-5s t=%.2f pose x=%.2f y=%.2f th=%.3f score=%.3f | 2nd peak (>2m) x=%.1f score=%.3f' % (name, lab, tt, pose[0], pose[1], pose[2], s, x2, s2))
            print('     x-profile best score: ' + prof)
        print('%s MAP displacement first->last: dx=%.2f m' % (name, res_['last'][0]-res_['first'][0]))
