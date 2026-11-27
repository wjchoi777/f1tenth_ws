#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only odometry diagnosis for trial bags. Usage: diag.py BAG [BAG ...]"""
from __future__ import print_function
import sys, math, collections
import rosbag

GAIN = 2000.0
MIN_SPEED = 0.02
MAX_STEP = 0.5

def yaw_of(q):
    return math.atan2(2*(q.w*q.z + q.x*q.y), 1 - 2*(q.y*q.y + q.z*q.z))

def stats(v):
    if not v: return (float('nan'),)*4
    m = sum(v)/len(v)
    sd = math.sqrt(sum((x-m)**2 for x in v)/len(v))
    return m, max(v, key=abs), sd, len(v)

def nearest(series, t):
    # series sorted list of (t, val); return last val at or before t
    lo, hi = 0, len(series)-1
    if not series or series[0][0] > t: return None
    while lo < hi:
        mid = (lo+hi+1)//2
        if series[mid][0] <= t: lo = mid
        else: hi = mid-1
    return series[lo][1]

def analyze(path):
    b = rosbag.Bag(path)
    t0 = b.get_start_time(); t1 = b.get_end_time()
    odom, core, amcl, cmd, dist, mspd = [], [], [], [], [], []
    for topic, m, t in b.read_messages(topics=['/odom','/sensors/core','/amcl_pose','/ackermann_cmd','/trial/distance','/commands/motor/speed']):
        tt = t.to_sec() - t0
        if topic == '/odom':
            odom.append((tt, m.pose.pose.position.x, m.pose.pose.position.y, m.twist.twist.linear.x, m.header.stamp.to_sec()))
        elif topic == '/sensors/core':
            core.append((tt, m.state.speed))
        elif topic == '/amcl_pose':
            p = m.pose.pose
            amcl.append((tt, (p.position.x, p.position.y, yaw_of(p.orientation),
                              math.sqrt(max(m.pose.covariance[0],0)+max(m.pose.covariance[7],0)))))
        elif topic == '/ackermann_cmd':
            cmd.append((tt, (m.drive.speed, m.drive.steering_angle)))
        elif topic == '/trial/distance':
            dist.append((tt, m.data))
        elif topic == '/commands/motor/speed':
            mspd.append((tt, m.data))
    # connections / publishers
    conns = collections.defaultdict(set)
    for c in b._get_connections():
        cid = c.header.get('callerid', '?')
        conns[c.topic].add(cid)
    b.close()

    # accumulated s by rule
    s = 0.0; travel = 0.0; prev = None; skipped = 0; s_series = []; steps = []
    for (tt, x, y, vx, _) in odom:
        if prev is not None:
            st = math.hypot(x-prev[0], y-prev[1]); steps.append(st)
            if st > MAX_STEP: skipped += 1
            elif abs(vx) >= MIN_SPEED:
                s += st if vx > 0 else -st; travel += st
        prev = (x, y); s_series.append((tt, s))
    path_len = sum(steps)

    # ERPM integral
    erpm_int = 0.0
    for i in range(1, len(core)):
        dt = core[i][0]-core[i-1][0]
        erpm_int += 0.5*(core[i][1]+core[i-1][1])*dt
    erpm_abs_int = sum(0.5*(abs(core[i][1])+abs(core[i-1][1]))*(core[i][0]-core[i-1][0]) for i in range(1,len(core)))

    name = path.split('/')[-1]
    print('='*100); print(name, 'duration %.1fs' % (t1-t0))
    print('publishers:')
    for tp in ['/odom','/sensors/core','/ackermann_cmd','/commands/motor/speed','/amcl_pose','/tf','/trial/distance']:
        print('  %-24s %s' % (tp, sorted(conns.get(tp, []))))

    # 1. time profile
    print('\n[1] time profile (2 s)')
    print('%6s %8s %9s %9s %8s %8s %7s %6s %8s %8s' % ('t','odom_vx','s_rule','trial_d','amcl_x','amcl_y','yaw','sd','ERPM','cmd_v'))
    t = 0.0
    while t <= t1-t0 + 1e-6:
        o = nearest([(a[0], a[3]) for a in odom], t) if odom else None
        ss = nearest(s_series, t); td = nearest(dist, t); a = nearest(amcl, t)
        e = nearest(core, t); c = nearest(cmd, t)
        f = lambda v, fmt: (fmt % v) if v is not None else '-'
        print('%6.1f %8s %9s %9s %8s %8s %7s %6s %8s %8s' % (t, f(o,'%.3f'), f(ss,'%.2f'), f(td,'%.2f'),
              f(a[0] if a else None,'%.2f'), f(a[1] if a else None,'%.2f'), f(a[2] if a else None,'%.3f'),
              f(a[3] if a else None,'%.2f'), f(e,'%.0f'), f(c[0] if c else None,'%.2f')))
        t += 2.0

    # 2. still windows
    def win(series, lo, hi, idx=None):
        return [ (v if idx is None else v[idx]) for (tt, v) in series if lo <= tt < hi ]
    od_vx = [(a[0], a[3]) for a in odom]
    dur = t1-t0
    print('\n[2] still windows')
    for label, lo, hi in [('start 0-1s',0,1),('start 0-3s',0,3),('end last 3s',dur-3,dur+1)]:
        for nm, ser, idx in [('odom vx',od_vx,None),('ERPM',core,None),('cmd v',cmd,0),('motor/speed',mspd,None)]:
            m, mx, sd, n = stats(win(ser, lo, hi, idx))
            print('  %-12s %-12s mean %9.3f  max|.| %9.3f  sd %8.3f  n %d' % (label, nm, m, mx, sd, n))
    # first/last time cmd is zero / ERPM small
    first_cmd_zero = next((tt for tt,(v,_) in cmd if abs(v) < 1e-3), None)
    first_cmd_nonzero = next((tt for tt,(v,_) in cmd if abs(v) > 1e-3), None)
    last_cmd_nonzero = max([tt for tt,(v,_) in cmd if abs(v) > 1e-3] or [None])
    print('  cmd first nonzero %s, first zero %s, last nonzero %s' % (first_cmd_nonzero, first_cmd_zero, last_cmd_nonzero))
    big = [tt for tt,e in core if abs(e) > 500]
    print('  |ERPM|>500 from %s to %s (%.1f s total samples-time approx)' % (big[0] if big else None, big[-1] if big else None, len(big)/50.0))
    # cmd speed histogram
    h = collections.Counter(round(v,2) for tt,(v,_) in cmd)
    print('  cmd speed values (top):', h.most_common(6))
    he = collections.Counter(int(round(e/100.0))*100 for tt,e in core)
    print('  ERPM hist (100 bins, top):', he.most_common(8))

    # 3. scale
    ax = [a[0] for tt,a in amcl]
    a0 = amcl[0][1] if amcl else None
    print('\n[3] scale')
    print('  (a) odom path len (all steps)     %.2f m ; rule s_end %.2f ; travel %.2f ; skipped %d' % (path_len, s, travel, skipped))
    print('  (b) ERPM integral / %.0f            signed %.2f m ; |ERPM| %.2f m' % (GAIN, erpm_int/GAIN, erpm_abs_int/GAIN))
    if amcl:
        mx = max(ax); amin = min(ax)
        disp = mx - a0[0]
        # path length along amcl
        al = sum(math.hypot(amcl[i][1][0]-amcl[i-1][1][0], amcl[i][1][1]-amcl[i-1][1][1]) for i in range(1,len(amcl)))
        print('  (c) amcl x start %.2f max %.2f (at t=%.1f) min %.2f end %.2f -> disp %.2f m ; amcl path %.2f m ; y range %.2f..%.2f'
              % (a0[0], mx, amcl[ax.index(mx)][0], amin, amcl[-1][1][0], disp, al, min(a[1] for tt,a in amcl), max(a[1] for tt,a in amcl)))
        # jumps in amcl
        jumps = [(amcl[i][0], math.hypot(amcl[i][1][0]-amcl[i-1][1][0], amcl[i][1][1]-amcl[i-1][1][1])) for i in range(1,len(amcl))]
        jj = sorted(jumps, key=lambda x:-x[1])[:5]
        print('      amcl largest step jumps:', ['t=%.1f %.2fm' % j for j in jj])
        print('      amcl sd(xy) start %.3f max %.3f end %.3f' % (amcl[0][1][3], max(a[3] for tt,a in amcl), amcl[-1][1][3]))
        # moving window
        e_start = stats([e for tt,e in core if tt < 1.0])[0]
        e_end = stats([e for tt,e in core if tt > dur-3])[0]
        if disp > 0.05:
            print('  gain_implied (no offset)   = |ERPM int| / disp = %.1f' % (abs(erpm_int)/disp))
            for lab, off in [('start',e_start),('end',e_end)]:
                corr = sum(0.5*((core[i][1]-off)+(core[i-1][1]-off))*(core[i][0]-core[i-1][0]) for i in range(1,len(core)))
                print('  gain_implied (offset %s %.1f) = %.1f' % (lab, off, abs(corr)/disp))
            print('  ratio odom_path/disp = %.2f' % (path_len/disp))
    # 4. odom jumps
    print('\n[4] odom self-check')
    ss = sorted(steps)
    pct = lambda p: ss[min(len(ss)-1, int(p*len(ss)))]
    print('  n=%d steps; p50 %.4f p90 %.4f p99 %.4f max %.4f m; >0.1m %d; >0.5m %d' % (len(ss), pct(.5), pct(.9), pct(.99), ss[-1],
          sum(1 for x in ss if x>0.1), sum(1 for x in ss if x>0.5)))
    dts = [odom[i][0]-odom[i-1][0] for i in range(1,len(odom))]
    sdt = [odom[i][4]-odom[i-1][4] for i in range(1,len(odom))]
    print('  recv dt mean %.4f (%.1f Hz) min %.4f max %.4f ; header dt min %.4f, nonpositive %d' % (sum(dts)/len(dts), 1/(sum(dts)/len(dts)), min(dts), max(dts), min(sdt), sum(1 for d in sdt if d <= 0)))
    # odom vx vs erpm/2000 consistency
    diffs = []
    for (tt,x,y,vx,_) in odom[::10]:
        e = nearest(core, tt)
        if e is not None: diffs.append(vx - (-e/GAIN))
    print('  odom vx - (-ERPM/2000): mean %.4f max|.| %.4f' % (sum(diffs)/len(diffs), max(abs(d) for d in diffs)))
    # odom xy extent
    xs=[a[1] for a in odom]; ys=[a[2] for a in odom]
    print('  odom x range %.1f..%.1f  y range %.1f..%.1f' % (min(xs),max(xs),min(ys),max(ys)))
    return dict(name=name, a=path_len, b=erpm_int/GAIN)

if __name__ == '__main__':
    for p in sys.argv[1:]:
        analyze(p)
