#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only gain calibration from one bag + tape distance (cm).
Usage: calib.py BAG TAPE_CM LATERAL_CM
Criteria (fixed 2026-11-20 before measuring):
  - motion  : |ERPM| > 300
  - still   : |ERPM| <= 50 and /ackermann_cmd speed == 0 for >= 1.0 s right before first motion
              and right after last motion
  - lateral : |LATERAL_CM| <= 30 (measured by hand, wall-referenced)
  - no reverse: backward ERPM integral <= 1 % of forward
Sign: on this car vesc_to_odom flips the sign, so forward = negative ERPM. Gain uses the
forward (sign-corrected) integral, not per-sample absolute values.
gain = forward integral ERPM dt / (TAPE_CM / 100)"""
from __future__ import print_function
import sys, rosbag
bag, D_cm, lat_cm = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
MOVE, STILL_ERPM, STILL_S, LAT_MAX = 300.0, 50.0, 1.0, 30.0
b = rosbag.Bag(bag); t0 = b.get_start_time()
core = []; cmd = []; dist = []
for tp, m, t in b.read_messages(topics=['/sensors/core', '/ackermann_cmd', '/trial/distance']):
    tt = t.to_sec() - t0
    if tp == '/sensors/core': core.append((tt, -m.state.speed))   # forward positive
    elif tp == '/ackermann_cmd': cmd.append((tt, m.drive.speed))
    else: dist.append((tt, m.data))
b.close()
mv = [tt for tt, e in core if abs(e) > MOVE]
if not mv: sys.exit('FAIL: no motion (|ERPM| > %.0f)' % MOVE)
ta, tb = mv[0], mv[-1]
def still_span(lo, hi):
    """longest contiguous still span touching the motion boundary inside [lo, hi]"""
    e_ok = all(abs(e) <= STILL_ERPM for tt, e in core if lo <= tt <= hi)
    c_ok = all(abs(v) < 1e-6 for tt, v in cmd if lo <= tt <= hi)
    return e_ok and c_ok
# last moment before ta where ERPM left the still band
pre = [tt for tt, e in core if tt < ta and abs(e) > STILL_ERPM]
pre_start = max(pre) if pre else 0.0
post = [tt for tt, e in core if tt > tb and abs(e) > STILL_ERPM]
post_end = min(post) if post else core[-1][0]
# still spans: from (pre_start or bag start) to the sample before motion onset
ramp_on = max([tt for tt, e in core if tt <= ta and abs(e) <= STILL_ERPM] or [0.0])
ramp_off = min([tt for tt, e in core if tt >= tb and abs(e) <= STILL_ERPM] or [core[-1][0]])
s_before = ramp_on - pre_start if still_span(pre_start, ramp_on) else 0.0
s_after = post_end - ramp_off if still_span(ramp_off, post_end) else 0.0
fwd = sum(0.5*(core[i][1]+core[i-1][1])*(core[i][0]-core[i-1][0]) for i in range(1, len(core)) if core[i][1] > 0 and core[i-1][1] > 0)
bwd = -sum(0.5*(core[i][1]+core[i-1][1])*(core[i][0]-core[i-1][0]) for i in range(1, len(core)) if core[i][1] < 0 and core[i-1][1] < 0)
run = [e for tt, e in core if ta <= tt <= tb]
D = D_cm / 100.0
checks = [('still before >= 1.0 s', s_before >= STILL_S, '%.2f s' % s_before),
          ('still after  >= 1.0 s', s_after >= STILL_S, '%.2f s' % s_after),
          ('lateral <= 30 cm', abs(lat_cm) <= LAT_MAX, '%.0f cm' % lat_cm),
          ('no reverse (<=1%)', bwd <= 0.01*fwd, 'backward %.0f / forward %.0f' % (bwd, fwd))]
for name, ok, val in checks: print('%-22s %s  (%s)' % (name, 'OK  ' if ok else 'FAIL', val))
print('motion %.2f..%.2f s, forward ERPM mean %.0f min %.0f max %.0f' % (ta, tb, sum(run)/len(run), min(run), max(run)))
if dist: print('/trial/distance end %.3f (gain-2000 units) -> 2000*dist/tape = %.0f' % (dist[-1][1], 2000*dist[-1][1]/D))
print('tape %.1f cm -> gain = %.0f ERPM/(m/s)  [%s]' % (D_cm, fwd/D, 'VALID' if all(c[1] for c in checks) else 'INVALID run'))
