#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only test-trial check: /amcl_pose x when /trial/distance crosses given stations.
Expected x = start_x + s (heading ~0). Usage: amcl_at_s.py BAG [START_X=-1.77] [S ...default 1 5 10]"""
from __future__ import print_function
import sys, rosbag
bag = sys.argv[1]; x0 = float(sys.argv[2]) if len(sys.argv) > 2 else -1.77
S = [float(v) for v in sys.argv[3:]] or [1.0, 5.0, 10.0]
b = rosbag.Bag(bag); t0 = b.get_start_time(); dist = []; amcl = []
for tp, m, t in b.read_messages(topics=['/trial/distance', '/amcl_pose']):
    if tp == '/trial/distance': dist.append((t.to_sec()-t0, m.data))
    else: amcl.append((t.to_sec()-t0, m.pose.pose.position.x, m.pose.pose.position.y, (m.pose.covariance[0]+m.pose.covariance[7])**0.5))
b.close()
print('amcl first: t %.2f x %.2f y %.2f' % amcl[0][:3] if amcl else 'no /amcl_pose')
for s in S:
    tc = next((tt for tt, d in dist if d >= s), None)
    if tc is None: print('s %.1f: not reached' % s); continue
    a = min(amcl, key=lambda r: abs(r[0]-tc))
    print('s %5.1f at t %6.2f: amcl x %6.2f (expected %6.2f, diff %+5.2f) y %5.2f sd %.2f (amcl msg %.2f s away)'
          % (s, tc, a[1], x0+s, a[1]-(x0+s), a[2], a[3], abs(a[0]-tc)))
