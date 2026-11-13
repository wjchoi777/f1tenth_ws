#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""실행 폴더(manifest.json + run.bag)에서 지표를 계산해 runs.csv와 summary.md를 만든다.

예) python tools/analyze_runs.py /tmp/conf_speed_runs --out /tmp/conf_speed_runs/results

같은 bag와 같은 experiment.yaml이면 같은 숫자가 나와야 한다(난수 없음).
GT(/gt_pose)는 여기서 평가용으로만 쓴다. 실패/충돌 실행도 표에서 빼지 않는다.
"""
from __future__ import division, print_function, unicode_literals

import argparse
import bisect
import csv
import fnmatch
import io
import json
import math
import os
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.path import LoopPath  # noqa: E402

FIELDS = ['run_id', 'phase', 'condition', 'level', 'seed', 'outcome', 'laps_completed',
          'duration_s', 'distance_gt_m', 'mean_speed_gt', 'mean_speed_cmd',
          'collision_events', 'd_min_min', 'd_min_p05', 'frac_below_d_safe',
          'd_min_min_segment', 'd_min_p05_segment', 'frac_below_d_safe_segment',
          'conf_mean_segment', 'conf_mean_outside', 'amcl_err_mean_segment',
          'amcl_err_mean_outside', 'amcl_err_max', 'gt_lateral_max', 'speed_clipped_frac',
          'steer_clipped_frac', 'b1_speed']


def percentile(values, q):
    # 보간 없는 최근접 순위 방식. 구현 차이로 숫자가 바뀌지 않게 단순하게 둔다.
    if not values:
        return None
    s = sorted(values)
    k = max(0, min(len(s) - 1, int(math.ceil(q / 100.0 * len(s))) - 1))
    return s[k]


def mean(values):
    return sum(values) / len(values) if values else None


def find_runs(root):
    out = []
    for base, dirs, files in os.walk(root):
        if 'manifest.json' in files:
            out.append(base)
    return sorted(out)


class Timeline(object):
    """bag 기록 시각 기준 계단 함수. 구간 안/밖 판정에 쓴다."""

    def __init__(self):
        self.t, self.v = [], []

    def add(self, t, v):
        self.t.append(t)
        self.v.append(v)

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 else None


def analyze_run(run_dir, cfg):
    import rosbag
    with open(os.path.join(run_dir, 'manifest.json')) as stream:
        m = json.load(stream)
    row = dict((k, m.get(k)) for k in ('run_id', 'phase', 'condition', 'level', 'seed', 'outcome',
                                        'laps_completed', 'b1_speed'))
    bag_path = os.path.join(run_dir, 'run.bag')
    if not os.path.exists(bag_path) or 'ros_start' not in m:
        return row
    t0, t1 = m['ros_start'], m['ros_end']
    d_safe = cfg['metrics']['d_safe']
    path = LoopPath.load_csv(os.path.join(run_dir, 'config', 'paths', 'levine_loop.csv'))
    seg = Timeline()
    gt_t, gt_xy = [], []
    dmin, conf, cmd, amcl, collisions = [], [], [], [], []
    with rosbag.Bag(bag_path) as bag:
        for topic, msg, t in bag.read_messages():
            ts = t.to_sec()
            if topic == '/segment_trigger/state':
                seg.add(ts, json.loads(msg.data).get('in_segment'))
            elif topic == '/gt_pose':
                gt_t.append(ts)
                gt_xy.append((msg.pose.position.x, msg.pose.position.y))
            elif not t0 <= ts <= t1:
                continue
            elif topic == '/safety/d_min':
                dmin.append((ts, msg.d_min))
            elif topic == '/confidence':
                conf.append((ts, msg.confidence))
            elif topic == '/speed_control/state':
                s = json.loads(msg.data)
                if s.get('mode') == 'drive':
                    cmd.append(s)
            elif topic == '/amcl_pose':
                amcl.append((ts, msg.pose.pose.position.x, msg.pose.pose.position.y))
            elif topic in ('/rosout', '/rosout_agg') and 'Collision detected' in msg.msg:
                collisions.append(ts)

    def inside(ts):
        return bool(seg.at(ts))

    # GT 이동거리: 순간이동(>0.5m)은 주행이 아니므로 뺀다.
    dist = 0.0
    prev = None
    lateral = []
    hint = None
    for ts, (x, y) in zip(gt_t, gt_xy):
        if not t0 <= ts <= t1:
            continue
        if prev is not None:
            step = math.hypot(x - prev[0], y - prev[1])
            if step < 0.5:
                dist += step
        prev = (x, y)
        hint = path.nearest(x, y, hint, None if hint is None else 30)
        lateral.append(abs(path.cross_track(x, y, hint)))
    duration = t1 - t0
    events = 0
    last = None
    for ts in collisions:
        # 같은 충돌에서 메시지가 연달아 나오므로 1초 이상 떨어진 것만 새 사건으로 센다.
        if last is None or ts - last > 1.0:
            events += 1
        last = ts
    all_d = [d for ts, d in dmin if not math.isnan(d)]
    seg_d = [d for ts, d in dmin if not math.isnan(d) and inside(ts)]

    def below(values):
        return sum(1 for d in values if d < d_safe) / len(values) if values else None

    errors_in, errors_out = [], []
    for ts, x, y in amcl:
        i = bisect.bisect_right(gt_t, ts) - 1
        if i < 0:
            continue
        e = math.hypot(x - gt_xy[i][0], y - gt_xy[i][1])
        (errors_in if inside(ts) else errors_out).append(e)
    row.update(
        duration_s=duration, distance_gt_m=dist,
        mean_speed_gt=dist / duration if duration > 0 else None,
        mean_speed_cmd=mean([s['speed_cmd'] for s in cmd]), collision_events=events,
        d_min_min=min(all_d) if all_d else None, d_min_p05=percentile(all_d, 5),
        frac_below_d_safe=below(all_d), d_min_min_segment=min(seg_d) if seg_d else None,
        d_min_p05_segment=percentile(seg_d, 5), frac_below_d_safe_segment=below(seg_d),
        conf_mean_segment=mean([c for ts, c in conf if inside(ts)]),
        conf_mean_outside=mean([c for ts, c in conf if not inside(ts)]),
        amcl_err_mean_segment=mean(errors_in), amcl_err_mean_outside=mean(errors_out),
        amcl_err_max=max(errors_in + errors_out) if errors_in + errors_out else None,
        gt_lateral_max=max(lateral) if lateral else None,
        speed_clipped_frac=mean([1.0 if s['speed_clipped'] else 0.0 for s in cmd]),
        steer_clipped_frac=mean([1.0 if s['steering_clipped'] else 0.0 for s in cmd]))
    return row


def fmt(value, digits=3):
    if value is None:
        return '-'
    if isinstance(value, float):
        return ('%.' + str(digits) + 'f') % value
    return str(value)


def mean_sd(values):
    values = [v for v in values if v is not None]
    if not values:
        return '-'
    mu = mean(values)
    if len(values) < 2:
        return '%.3f' % mu
    sd = math.sqrt(sum((v - mu) ** 2 for v in values) / (len(values) - 1))
    return '%.3f ± %.3f' % (mu, sd)


def summarize(rows, cfg):
    lines = ['# 실행 요약', '',
             '실험 설정 상태: **%s**. d_safe=%.2fm. 값은 실행 평균 ± 표준편차(n≥2).'
             % (cfg['status'], cfg['metrics']['d_safe']),
             '실패·충돌 실행도 포함한다. 충돌 실행의 평균 속도는 충돌 전까지의 값이다.', '']
    keys = sorted(set((r['phase'], r['condition'], r['level']) for r in rows))
    lines.append('| 단계 | 조건 | 레벨 | n | 완주 | 충돌 | 평균 속도(GT) | d_min p05 (구간) | '
                 'd_min 최소 (구간) | d<d_safe 비율 (구간) | Confidence (구간/밖) | AMCL 오차 (구간/밖) |')
    lines.append('|' + '---|' * 12)
    for phase, condition, level in keys:
        rs = [r for r in rows if (r['phase'], r['condition'], r['level']) == (phase, condition, level)]
        lines.append('| %s | %s | %s | %d | %d | %d | %s | %s | %s | %s | %s / %s | %s / %s |' % (
            phase, condition, level, len(rs), sum(1 for r in rs if r['outcome'] == 'completed'),
            sum(1 for r in rs if r['outcome'] == 'collision'),
            mean_sd([r.get('mean_speed_gt') for r in rs]),
            mean_sd([r.get('d_min_p05_segment') for r in rs]),
            mean_sd([r.get('d_min_min_segment') for r in rs]),
            mean_sd([r.get('frac_below_d_safe_segment') for r in rs]),
            mean_sd([r.get('conf_mean_segment') for r in rs]),
            mean_sd([r.get('conf_mean_outside') for r in rs]),
            mean_sd([r.get('amcl_err_mean_segment') for r in rs]),
            mean_sd([r.get('amcl_err_mean_outside') for r in rs])))
    # B1-P 평균 속도 일치 확인. 허용 오차를 넘어도 결과에서 빼지 않고 표시만 한다.
    tol = cfg['metrics']['speed_match_tolerance']
    lines += ['', '## B1-P 평균 속도 일치 (허용 %.0f%%)' % (tol * 100), '',
              '| 단계 | 레벨 | P 평균 | B1 평균 | 상대 차 | 판정 |', '|---|---|---|---|---|---|']
    for phase, level in sorted(set((r['phase'], r['level']) for r in rows)):
        p = [r['mean_speed_gt'] for r in rows if (r['phase'], r['level'], r['condition']) ==
             (phase, level, 'P') and r.get('mean_speed_gt') is not None]
        b = [r['mean_speed_gt'] for r in rows if (r['phase'], r['level'], r['condition']) ==
             (phase, level, 'B1') and r.get('mean_speed_gt') is not None]
        if p and b:
            rel = (mean(b) - mean(p)) / mean(p)
            lines.append('| %s | %s | %.3f | %.3f | %+.1f%% | %s |' % (
                phase, level, mean(p), mean(b), rel * 100, 'OK' if abs(rel) <= tol else '불일치'))
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--out')
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'experiment.yaml'))
    parser.add_argument('--phase', help='이 단계만 분석 (예: main)')
    args = parser.parse_args()
    with open(args.config) as stream:
        cfg = yaml.safe_load(stream)
    rows = []
    for run_dir in find_runs(args.root):
        if args.phase and not fnmatch.fnmatch(os.path.basename(run_dir), args.phase + '_*'):
            continue
        print('analyzing', os.path.basename(run_dir))
        rows.append(analyze_run(run_dir, cfg))
    out = args.out or os.path.join(args.root, 'results')
    if not os.path.isdir(out):
        os.makedirs(out)
    with open(os.path.join(out, 'runs.csv'), 'w') as stream:
        writer = csv.DictWriter(stream, [str(f) for f in FIELDS])
        writer.writeheader()
        for r in rows:
            writer.writerow(dict((str(k), fmt(r.get(k), 4) if isinstance(r.get(k), float)
                                  else r.get(k)) for k in FIELDS))
    summary = summarize(rows, cfg)
    # Python 2에서 한글(unicode)을 안전하게 쓰기 위해 인코딩을 명시한다.
    with io.open(os.path.join(out, 'summary.md'), 'w', encoding='utf-8') as stream:
        stream.write(summary)
    print(summary.encode('utf-8') if sys.version_info[0] == 2 else summary)


if __name__ == '__main__':
    main()
