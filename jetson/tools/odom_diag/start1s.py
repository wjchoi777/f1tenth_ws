#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""First 1 s of each bag: ERPM, cmd speed, odom vx; plus time-of-first-motion context. Usage: start1s.py BAG..."""
from __future__ import print_function
import sys, rosbag
for bag in sys.argv[1:]:
    b = rosbag.Bag(bag); t0 = b.get_start_time()
    e = []; c = []; o = []; d = []
    for tp, m, t in b.read_messages(topics=['/sensors/core','/ackermann_cmd','/odom','/trial/distance'], end_time=None):
        tt = t.to_sec()-t0
        if tt > 1.0: break
        if tp == '/sensors/core': e.append(m.state.speed)
        elif tp == '/ackermann_cmd': c.append(m.drive.speed)
        elif tp == '/odom': o.append(m.twist.twist.linear.x)
        else: d.append(m.data)
    b.close()
    f = lambda v: 'mean %8.1f min %8.1f max %8.1f n %d' % (sum(v)/len(v), min(v), max(v), len(v))
    g = lambda v: 'mean %6.3f min %6.3f max %6.3f n %d' % (sum(v)/len(v), min(v), max(v), len(v))
    print(bag.split('/')[-1])
    print('  ERPM     ' + f(e)); print('  cmd v    ' + g(c)); print('  odom vx  ' + g(o))
    print('  /trial/distance at bag start %.2f m (odom units), after 1 s %.2f' % (d[0], d[-1]))
