#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Odometry-free scan-to-map tracker. Uses only /scan_raw and the map (no /odom, no ERPM).
Start: global match of first scan (must be unambiguous). Then every STEP scans: local grid search
around a constant-velocity prediction (velocity estimated from the tracker's own past poses),
with a weak Gaussian prior on x so flat (featureless) sections coast instead of jumping.
Flags FLAT where the score profile along x is nearly flat (along-track unobservable).
Also integrates /sensors/core ERPM on the same time base.
Usage: maptrack.py MAP_YAML BAG OUT_PREFIX [STEP=10]"""
from __future__ import print_function
import sys, math, json
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 같은 폴더의 mapmatch.py
import numpy as np
import rosbag
from mapmatch import load_map, scan_pts, match

def local(p, dist, res, org, xp, yp, tp, sig_x=0.3):
    H, W = dist.shape
    xs = np.arange(xp-0.6, xp+0.601, 0.02); best = None; prof = np.full(len(xs), -1.0)
    for th in np.arange(tp-0.06, tp+0.061, 0.01):
        c, s = math.cos(th), math.sin(th)
        q = np.c_[c*p[:,0]-s*p[:,1], s*p[:,0]+c*p[:,1]]
        for y in np.arange(yp-0.2, yp+0.201, 0.02):
            gx = ((xs[:,None] + q[None,:,0] - org[0]) / res).astype(int)
            gy = np.repeat(((y + q[None,:,1] - org[1]) / res).astype(int), len(xs), 0)
            ins = (gx >= 0) & (gx < W) & (gy >= 0) & (gy < H)
            dd = np.where(ins, dist[np.clip(gy,0,H-1), np.clip(gx,0,W-1)], 1.0)
            sc = np.exp(-(dd**2)/(2*0.1**2)).mean(1)
            prof = np.maximum(prof, sc)
            post = sc - 0.02*((xs-xp)/sig_x)**2
            k = int(post.argmax())
            if best is None or post[k] > best[0]: best = (post[k], xs[k], y, th, sc[k])
    flat = float(prof.max() - prof.min())
    return best[1], best[2], best[3], best[4], flat

mp, bag, out = sys.argv[1], sys.argv[2], sys.argv[3]; STEP = int(sys.argv[4]) if len(sys.argv) > 4 else 10
dist, free, res, org = load_map(mp)
b = rosbag.Bag(bag); t0 = b.get_start_time(); t1 = b.get_end_time()
sc = []; core = []
for tp_, m, t in b.read_messages(topics=['/scan_raw', '/sensors/core']):
    if tp_ == '/scan_raw': sc.append((t.to_sec()-t0, m))
    else: core.append((t.to_sec()-t0, m.state.speed))
b.close()
pose, s0, (x2, s2), _, _ = match(scan_pts(sc[0][1]), dist, free, res, org)
x, y, th = pose; v = 0.0; tprev = sc[0][0]
rows = [(sc[0][0], x, y, th, s0, 0.0)]
hist = [(tprev, x)]
for k in range(STEP, len(sc), STEP):
    tt, m = sc[k]; dt = tt - tprev
    xp = x + v*dt*math.cos(th)
    x, y, th, s, flat = local(scan_pts(m), dist, res, org, xp, y, th)
    hist.append((tt, x)); tprev = tt
    # velocity from last ~1 s of tracker poses
    old = [h for h in hist if h[0] >= tt - 1.0]
    if len(old) >= 2 and old[-1][0] > old[0][0]: v = (old[-1][1]-old[0][1])/(old[-1][0]-old[0][0])
    rows.append((tt, x, y, th, s, flat))
with open(out + '_track.csv', 'w') as f:
    f.write('t,x,y,th,score,flat\n')
    for r in rows: f.write(','.join('%.4f' % z for z in r) + '\n')
def integ(ser, lo, hi):
    s = 0.0
    for i in range(1, len(ser)):
        if ser[i-1][0] >= lo and ser[i][0] <= hi:
            s += 0.5*(ser[i][1]+ser[i-1][1])*(ser[i][0]-ser[i-1][0])
    return s
end_still = [e for tt, e in core if tt > (t1-t0) - 3.0]
off = sum(end_still)/len(end_still)
I = integ(core, rows[0][0], rows[-1][0]); Ioff = I - off*(rows[-1][0]-rows[0][0])
path = sum(math.hypot(rows[i][1]-rows[i-1][1], rows[i][2]-rows[i-1][2]) for i in range(1, len(rows)))
summ = dict(bag=bag.split('/')[-1], start_pose=rows[0][1:4], start_score=s0, start_2nd=[x2, s2],
            end_pose=rows[-1][1:4], end_score=rows[-1][4], disp_x=rows[-1][1]-rows[0][1], path=path,
            erpm_int=I, erpm_int_minus_off=Ioff, erpm_still_off=off,
            n=len(rows), n_flat=sum(1 for r in rows if r[5] < 0.03), min_score=min(r[4] for r in rows))
json.dump(summ, open(out + '_track.json', 'w'))
for r in rows[::20]: print('%6.1f x %7.2f y %6.2f th %6.3f score %.3f flat %.3f%s' % (r + ('  FLAT' if r[5] < 0.03 else '',)))
print(json.dumps(summ))
