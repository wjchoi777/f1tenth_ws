#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Scan-to-scan ICP (point-to-point, numpy only) on /scan_raw with along-track observability.
Also integrates /sensors/core ERPM over the same window. Writes CSV + summary.
Usage: icp2.py BAG OUT_PREFIX [step_scans=8]"""
from __future__ import print_function
import sys, math, json
import numpy as np
import rosbag

RMAX = 15.0

def pts_normals(m):
    r = np.array(m.ranges, dtype=float)
    a = m.angle_min + np.arange(len(r)) * m.angle_increment
    ok = np.isfinite(r) & (r > 0.1) & (r < RMAX)
    p = np.c_[r*np.cos(a), r*np.sin(a)]
    # normals from neighbours i-2,i+2 when both valid and close
    n = np.zeros_like(p); nv = np.zeros(len(r), bool)
    for i in range(2, len(r)-2):
        if ok[i-2] and ok[i+2] and ok[i]:
            d = p[i+2]-p[i-2]; L = math.hypot(*d)
            if 0.005 < L < 0.3:
                n[i] = (-d[1]/L, d[0]/L); nv[i] = True
    sel = np.where(ok)[0][::3]
    return p[sel], n[sel], nv[sel]

def icp(src, dst, it=30):
    R = np.eye(2); t = np.zeros(2); j = None; keep = None
    for _ in range(it):
        s = src.dot(R.T) + t
        d2 = ((s[:,None,:]-dst[None,:,:])**2).sum(-1)
        j = d2.argmin(1); dd = d2[np.arange(len(s)), j]
        keep = dd < 0.3**2
        if keep.sum() < 20: return None
        A = s[keep]; B = dst[j[keep]]
        ma, mb = A.mean(0), B.mean(0)
        U,S,Vt = np.linalg.svd((A-ma).T.dot(B-mb))
        dR = Vt.T.dot(U.T)
        if np.linalg.det(dR) < 0: Vt[1]*=-1; dR = Vt.T.dot(U.T)
        dt = mb - dR.dot(ma); R = dR.dot(R); t = dR.dot(t) + dt
        if math.hypot(*dt) < 1e-4: break
    s = src.dot(R.T) + t
    d2 = ((s[:,None,:]-dst[None,:,:])**2).sum(-1); j = d2.argmin(1); dd = d2[np.arange(len(s)), j]
    keep = dd < 0.3**2
    return R, t, float(np.sqrt(dd[keep].mean())), float((dd < 0.1**2).mean()), j, keep

bag, out = sys.argv[1], sys.argv[2]; step = int(sys.argv[3]) if len(sys.argv) > 3 else 8
b = rosbag.Bag(bag); t0 = b.get_start_time(); t1 = b.get_end_time()
scans = []; core = []; cmd = []
for tp, m, t in b.read_messages(topics=['/scan_raw', '/sensors/core', '/ackermann_cmd']):
    tt = t.to_sec() - t0
    if tp == '/scan_raw': scans.append((tt, m))
    elif tp == '/sensors/core': core.append((tt, m.state.speed))
    else: cmd.append((tt, m.drive.speed))
b.close()

rows = []; X = np.zeros(2); th = 0.0; s_fwd = 0.0
pp, pn, pv = pts_normals(scans[0][1]); pt = scans[0][0]
for k in range(step, len(scans), step):
    tt, m = scans[k]; p, n, v = pts_normals(m)
    res = icp(p, pp)
    if res is None:
        rows.append((tt, float('nan'),)*1 + (float('nan'),)*6); pp, pn, pv, pt = p, n, v, tt; continue
    R, t, rms, inl, j, keep = res
    # along-track observability: mean nx^2 of matched dst normals, in current body frame (x = forward)
    nm = pn[j[keep]]; ok = pv[j[keep]]
    obs_x = float((nm[ok,0]**2).mean()) if ok.any() else 0.0
    obs_y = float((nm[ok,1]**2).mean()) if ok.any() else 0.0
    dth = math.atan2(R[1,0], R[0,0]); c, s = math.cos(th), math.sin(th)
    X = X + np.array([c*t[0]-s*t[1], s*t[0]+c*t[1]]); th += dth; s_fwd += t[0]
    rows.append((tt, t[0], t[1], dth, rms, inl, obs_x, s_fwd))
    pp, pn, pv, pt = p, n, v, tt

with open(out + '_steps.csv', 'w') as f:
    f.write('t,dx,dy,dth,rms,inlier,obs_x,s_fwd\n')
    for r in rows: f.write(','.join('%.5f' % x for x in r) + '\n')

def integ(ser, off=0.0, lo=-1, hi=1e9):
    s = 0.0
    for i in range(1, len(ser)):
        if lo <= ser[i-1][0] and ser[i][0] <= hi:
            s += 0.5*((ser[i][1]-off)+(ser[i-1][1]-off))*(ser[i][0]-ser[i-1][0])
    return s
dur = t1 - t0
end_still = [e for tt, e in core if tt > dur - 3.0]
off_end = sum(end_still)/len(end_still)
# also: ERPM samples while cmd==0 (any time)
def cmd_at(tq):
    last = 0.0
    for tt, v in cmd:
        if tt > tq: break
        last = v
    return last
zero_cmd = [e for tt, e in core if abs(cmd_at(tt)) < 1e-3 and tt > 1.0]
off_zero = sum(zero_cmd)/len(zero_cmd) if zero_cmd else float('nan')
summ = dict(bag=bag.split('/')[-1], duration=dur, n_steps=len(rows),
            n_fail=sum(1 for r in rows if r[1] != r[1]),
            icp_s_fwd=s_fwd, icp_end_xy=[float(X[0]), float(X[1])], icp_end_th=th,
            erpm_int=integ(core), erpm_int_minus_endoff=integ(core, off_end),
            erpm_off_end_mean=off_end, erpm_off_end_max=max(end_still, key=abs), erpm_end_n=len(end_still),
            erpm_off_cmd0_mean=off_zero, erpm_cmd0_n=len(zero_cmd),
            start1s_erpm=[e for tt, e in core if tt < 1.0], start1s_cmd=[v for tt, v in cmd if tt < 1.0])
json.dump(summ, open(out + '_summary.json', 'w'))
print(json.dumps({k: v for k, v in summ.items() if not k.startswith('start1s')}))
