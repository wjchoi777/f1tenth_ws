#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Odometry-independent motion check from /scan_raw. Usage: scan_motion.py BAG"""
from __future__ import print_function
import sys, math
import rosbag

def idx(m, ang):
    return int(round((ang - m.angle_min) / m.angle_increment))

def med(v):
    v = sorted(x for x in v if 0.05 < x < 30 and not math.isinf(x) and not math.isnan(x))
    return v[len(v)//2] if v else float('nan')

def sector(m, ang, half=0.03):
    i0, i1 = idx(m, ang-half), idx(m, ang+half)
    return med(m.ranges[max(0,i0):min(len(m.ranges),i1+1)])

for path in sys.argv[1:]:
    b = rosbag.Bag(path); t0 = b.get_start_time()
    first = None; prev = None; rows = []; diffs = []
    for _, m, t in b.read_messages(topics=['/scan_raw']):
        tt = t.to_sec() - t0
        r = list(m.ranges)
        if first is None: first = r; print(path.split('/')[-1], 'n_beams', len(r), 'angle_min %.3f max %.3f' % (m.angle_min, m.angle_max))
        # mean abs diff vs first scan (valid beams)
        def mad(a, c):
            d = [abs(x-y) for x,y in zip(a,c) if 0.05<x<30 and 0.05<y<30]
            return sum(d)/len(d) if d else float('nan')
        rows.append((tt, sector(m,0.0), sector(m,math.pi/2), sector(m,-math.pi/2), sector(m, 2.2), sector(m,-2.2), mad(r, first)))
    b.close()
    print('%6s %8s %8s %8s %8s %8s %10s' % ('t','front','left','right','rearL','rearR','|scan-scan0|'))
    nxt = 0.0
    for row in rows:
        if row[0] >= nxt:
            print('%6.1f %8.2f %8.2f %8.2f %8.2f %8.2f %10.3f' % row); nxt += 4.0
    fr = [r[1] for r in rows]; lf=[r[2] for r in rows]; rt=[r[3] for r in rows]; md=[r[6] for r in rows]
    rng = lambda v: (min(x for x in v if x==x), max(x for x in v if x==x))
    print('front range min/max %.2f/%.2f ; left %.2f/%.2f ; right %.2f/%.2f ; max |scan-scan0| %.3f m' % (rng(fr)+rng(lf)+rng(rt)+(max(md),)))
    print()
