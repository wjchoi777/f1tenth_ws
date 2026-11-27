#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Odometry-free motion estimate: scan-to-scan point-to-point ICP on /scan_raw (numpy only).
Usage: icp_motion.py BAG [step_scans]"""
from __future__ import print_function
import sys, math
import numpy as np
import rosbag

def pts(m):
    r = np.array(m.ranges, dtype=float)
    a = m.angle_min + np.arange(len(r)) * m.angle_increment
    ok = np.isfinite(r) & (r > 0.1) & (r < 15.0)
    p = np.c_[r[ok]*np.cos(a[ok]), r[ok]*np.sin(a[ok])]
    return p[::3]

def icp(src, dst, T0=None, it=30):
    R = np.eye(2); t = np.zeros(2)
    if T0 is not None: R, t = T0
    for _ in range(it):
        s = src.dot(R.T) + t
        d2 = ((s[:,None,:]-dst[None,:,:])**2).sum(-1)
        j = d2.argmin(1); dd = d2[np.arange(len(s)), j]
        keep = dd < 0.3**2
        if keep.sum() < 20: break
        A = s[keep]; B = dst[j[keep]]
        ma, mb = A.mean(0), B.mean(0)
        H = (A-ma).T.dot(B-mb); U,S,Vt = np.linalg.svd(H)
        dR = Vt.T.dot(U.T)
        if np.linalg.det(dR) < 0: Vt[1]*=-1; dR = Vt.T.dot(U.T)
        dt = mb - dR.dot(ma)
        R = dR.dot(R); t = dR.dot(t) + dt
        if np.hypot(*dt) < 1e-4: break
    s = src.dot(R.T) + t
    d2 = ((s[:,None,:]-dst[None,:,:])**2).sum(-1).min(1)
    return R, t, float(np.sqrt(d2[d2<0.3**2].mean())) if (d2<0.3**2).any() else float('nan'), float((d2<0.1**2).mean())

path = sys.argv[1]; step = int(sys.argv[2]) if len(sys.argv) > 2 else 8
b = rosbag.Bag(path); t0 = b.get_start_time()
scans = [(t.to_sec()-t0, m) for _, m, t in b.read_messages(topics=['/scan_raw'])]
b.close()
X = np.zeros(2); th = 0.0; s_along = 0.0; out = []
prev_t, prev_p = scans[0][0], pts(scans[0][1])
nxt = 0.0
print('%6s %8s %8s %7s %8s %7s %6s' % ('t','x_icp','y_icp','th','s_fwd','rms','inl'))
for k in range(step, len(scans), step):
    tt, m = scans[k]; p = pts(m)
    # transform new scan into previous frame: new pose relative to prev
    R, t, rms, inl = icp(p, prev_p)
    dth = math.atan2(R[1,0], R[0,0])
    c, s = math.cos(th), math.sin(th)
    X = X + np.array([c*t[0]-s*t[1], s*t[0]+c*t[1]]); th += dth
    s_along += t[0]
    if tt >= nxt:
        print('%6.1f %8.2f %8.2f %7.3f %8.2f %7.3f %6.2f' % (tt, X[0], X[1], th, s_along, rms, inl)); nxt += 4.0
    prev_p = p
print('END x %.2f y %.2f th %.3f s_fwd %.2f' % (X[0], X[1], th, s_along))
