#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Global scan-to-map match every DT seconds (median of 5 neighbouring scans' best poses not used;
single scan). Prints best and 2nd peak (>2 m away). Usage: mapseries.py MAP_YAML BAG [DT=5]"""
from __future__ import print_function
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 같은 폴더의 mapmatch.py
import rosbag
from mapmatch import load_map, scan_pts, match
dist, free, res, org = load_map(sys.argv[1]); bag = sys.argv[2]
DT = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0
b = rosbag.Bag(bag); t0 = b.get_start_time()
sc = [(t.to_sec()-t0, m) for _, m, t in b.read_messages(topics=['/scan_raw'])]; b.close()
nxt = 0.0
print('%6s %7s %6s %7s %6s | %7s %6s' % ('t', 'x', 'y', 'th', 'score', 'x2nd', 's2nd'))
for tt, m in sc:
    if tt < nxt and tt != sc[-1][0]: continue
    pose, s, (x2, s2), xs, best = match(scan_pts(m), dist, free, res, org)
    print('%6.1f %7.2f %6.2f %7.3f %6.3f | %7.1f %6.3f%s' % (tt, pose[0], pose[1], pose[2], s, x2, s2, '  AMBIG' if s - s2 < 0.08 else ''))
    sys.stdout.flush(); nxt += DT
