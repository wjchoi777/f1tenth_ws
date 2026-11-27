#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Gain per bag from map tracker (reliable window) and /sensors/core. Usage: aggregate.py N [N...]"""
from __future__ import print_function
import os, sys, glob, math, json
HERE = os.path.dirname(os.path.abspath(__file__))  # t00N_track.*이 스크립트와 같은 폴더에 있다
import rosbag
MAP_SCALE = 1.065   # course.yaml: map ~6.5% longer than tape (unconfirmed)
TEND = 85.0  # fixed reliable-window end for all bags (tracking degrades near map end after ~85 s)
res = []
for n in sys.argv[1:]:
    rows = [list(map(float, l.split(','))) for l in open(os.path.join(HERE, 't00%s_track.csv' % n)).read().split('\n')[1:] if l]
    # reliable window end: before first run of >=3 consecutive rows with score < 0.85
    end = max(i for i, r in enumerate(rows) if r[0] <= TEND)
    for i in []:
        if all(rows[j][4] < 0.85 for j in (i, i+1, i+2)): end = i-1; break
    win = rows[:end+1]
    bag = glob.glob('/home/inharobo/conf_speed_trials/20261120/trial_00%s_*/*.bag' % n)[0]
    b = rosbag.Bag(bag); t0 = b.get_start_time(); dur = b.get_end_time()-t0
    core = [(t.to_sec()-t0, m.state.speed) for _, m, t in b.read_messages(topics=['/sensors/core'])]; b.close()
    still = [e for tt, e in core if tt > dur-3]; off = sum(still)/len(still)
    def I(lo, hi, o=0.0):
        return sum(0.5*((core[i][1]-o)+(core[i-1][1]-o))*(core[i][0]-core[i-1][0]) for i in range(1, len(core)) if core[i-1][0] >= lo and core[i][0] <= hi)
    ta, tb = win[0][0], win[-1][0]; dx = win[-1][1]-win[0][1]
    g = abs(I(ta, tb))/dx; go = abs(I(ta, tb, off))/dx
    # 10 s segment gains
    seg = []
    t = ta
    while t + 10 <= tb:
        r0 = min(win, key=lambda r: abs(r[0]-t)); r1 = min(win, key=lambda r: abs(r[0]-t-10))
        if r1[1]-r0[1] > 0.5: seg.append(abs(I(r0[0], r1[0]))/(r1[1]-r0[1]))
        t += 10
    nflat = sum(1 for r in win if r[5] < 0.03); minsc = min(r[4] for r in win)
    first1 = [(round(r[0],2), round(r[1],2)) for r in rows if r[0] <= 1.05]
    js = json.load(open(os.path.join(HERE, 't00%s_track.json' % n)))
    print('trial_00%s window %.1f-%.1f s (bag %.1f s) | map dx %.2f m | ERPM int %.0f | gain %.0f (offset %.1f removed: %.0f) | tape-scaled gain %.0f | 10s-seg gains min %.0f max %.0f | FLAT in win %d/%d, min score %.3f | start score %.3f 2nd %.3f@x=%.1f | full-track end x %.2f (score %.3f)'
          % (n, ta, tb, dur, dx, abs(I(ta, tb)), g, off, go, g*MAP_SCALE, min(seg), max(seg), nflat, len(win), minsc,
             js['start_score'], js['start_2nd'][1], js['start_2nd'][0], js['end_pose'][0], js['end_score']))
    print('   map x first 1 s:', first1)
    res.append((g, go, g*MAP_SCALE, dx, js['end_pose'][0]-js['start_pose'][0]))
if len(res) > 1:
    for k, lab in [(0, 'gain(map)'), (1, 'gain(map, offset removed)'), (2, 'gain(tape-scaled x1.065)')]:
        v = [r[k] for r in res]; m = sum(v)/len(v); sd = math.sqrt(sum((x-m)**2 for x in v)/(len(v)-1))
        print('%-28s mean %.0f sd %.0f (CV %.1f%%) min %.0f max %.0f n %d' % (lab, m, sd, 100*sd/m, min(v), max(v), len(v)))
