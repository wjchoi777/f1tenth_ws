#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Phase 5 NO-GO 원인 분석. 판정 기준은 docs/phase5_cause_analysis.md 0절(결과를 보기 전에 고정)이다.

예) python analysis/phase5_cause.py ~/f1tenth_ws/bags/corrected_replay \
        --out ~/f1tenth_ws/bags/corrected_replay/cause_analysis

하는 일:
  1) 입력 bag의 /scan_raw로 masking과 무관한 기준을 만든다(기둥 닻 앞뒤, 양쪽 벽 맞춤 좌우·방향)
  2) 재생마다 AMCL 오차(e_along, e_cross, e_yaw)와 같은 시점 공분산을 비교한다
  3) L0, L2, L2F, L2R 네 조건을 같은 표로 비교한다
  4) 예측 거리에서의 횡방향 환산으로 실현 가능성을 적는다

Phase 5 판정은 바꾸지 않는다. 동결 파일도 수정하지 않는다.
"""
from __future__ import division, print_function, unicode_literals

import argparse
import bisect
import csv
import io
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'tools'))
sys.path.insert(0, os.path.join(PKG, 'src'))
import wall_offset  # noqa: E402
from conf_speed import cause, phase5  # noqa: E402
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import load_yaml, zone_of  # noqa: E402

WALL_FIELDS = ('t', 's', 'ok', 'offset', 'yaw', 'width', 'left_rms', 'right_rms')
SIGMAS = (('along', 'sigma_along'), ('cross', 'sigma_cross'), ('yaw', 'sigma_yaw'))


def find_runs(root, skip):
    out = []
    skip = os.path.realpath(skip)
    for base, dirs, files in os.walk(root):
        if os.path.realpath(base).startswith(skip):
            continue
        if 'manifest.json' in files:
            out.append(base)
    return sorted(out)


class Series(object):
    """시각 → 값 선형 보간. 주행 거리처럼 연속적인 값에 쓴다."""

    def __init__(self, ts, vs):
        self.t, self.v = ts, vs

    def at(self, t):
        if not self.t or t < self.t[0] or t > self.t[-1]:
            return None
        i = bisect.bisect_left(self.t, t)
        if i == 0:
            return self.v[0]
        t0, t1 = self.t[i - 1], self.t[i]
        if t1 == t0:
            return self.v[i]
        w = (t - t0) / (t1 - t0)
        return self.v[i - 1] + w * (self.v[i] - self.v[i - 1])


class Step(object):
    def __init__(self):
        self.t, self.v = [], []

    def add(self, t, v):
        self.t.append(t)
        self.v.append(v)

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 else None


def read_wall_rows(path):
    rows = []
    with open(path) as stream:
        for r in csv.DictReader(stream):
            if not int(r['ok']):
                continue
            rows.append(dict(t=float(r['t']), s=float(r['s']), offset=float(r['offset']),
                             yaw=float(r['yaw']), width=float(r['width']),
                             left_rms=float(r['left_rms']), right_rms=float(r['right_rms'])))
    return rows


def wall_reference(block, input_bag, config_dir, cache_dir, shared_cache):
    """양쪽 벽 맞춤 결과. 기존 Phase 5 wall_cache가 있으면 그대로 쓴다(같은 설정, 결정적 계산)."""
    local = os.path.join(cache_dir, block + '_wall.csv')
    shared = os.path.join(shared_cache, block + '_wall.csv')
    source = local
    if not os.path.exists(local):
        if os.path.exists(shared):
            source = shared
        else:
            rows = wall_offset.compute(input_bag, wall_offset.load_setup(config_dir))
            wall_offset.write_csv(rows, local)
    with open(source) as stream:
        total = sum(1 for unused in csv.DictReader(stream))
    fitted = read_wall_rows(source)
    rms = [r['left_rms'] for r in fitted] + [r['right_rms'] for r in fitted]
    widths = [r['width'] for r in fitted]
    return fitted, dict(source=source, scans=total, fitted=len(fitted),
                        fit_rate=len(fitted) / total if total else None,
                        rms_median=cause.median(rms), width_median=cause.median(widths))


def along_reference(block, input_bag, cfg, start_x, laser_x, cache_dir):
    """기둥 닻 앞뒤 기준. 입력 bag마다 한 번 계산해 캐시한다(레벨과 무관하다)."""
    cache = os.path.join(cache_dir, block + '_along.json')
    if os.path.exists(cache):
        with open(cache) as stream:
            data = json.load(stream)
    else:
        import rosbag
        det = cfg['pillar_detect']
        stations, dists, dist_t, dist_v = [], [], [], []
        with rosbag.Bag(input_bag) as bag:
            for topic, msg, t in bag.read_messages(topics=['/trial/distance']):
                dist_t.append(t.to_sec())
                dist_v.append(msg.data)
            s_of = Series(dist_t, dist_v)
            for topic, msg, t in bag.read_messages(topics=['/scan_raw']):
                s = s_of.at(t.to_sec())
                if s is None:
                    continue
                stations.append(s)
                dists.append(cause.wall_distance(msg.ranges, msg.angle_min, msg.angle_increment,
                                                 det['half_window'], det['range_min'], det['range_max'],
                                                 det['min_beams']))
        dips, base = cause.pillar_dips(stations, dists, det['drop'], det['min_width'])
        matched = cause.match_dips(dips, cfg['pillars'], start_x, laser_x, cfg['pillar_match_tol'])
        data = dict(wall_base=base, dips=dips, matched=matched,
                    distance=dict(t=dist_t, v=dist_v))
        with open(cache, 'w') as stream:
            json.dump(data, stream)
    anchors = [data['matched'][name] for name in cfg['anchor_pillars'] if name in data['matched']]
    if len(anchors) != len(cfg['anchor_pillars']):
        return None, dict(block=block, anchors=len(anchors), matched=sorted(data['matched']))
    ref = cause.AlongReference(anchors, laser_x)
    s_of = Series(data['distance']['t'], data['distance']['v'])
    info = dict(block=block, wall_base=data['wall_base'], dips=len(data['dips']),
                anchors=[dict((k, a[k]) for k in ('name', 's_mid', 'expected_station', 'station_error',
                                                  'width', 'depth', 'center_x')) for a in anchors],
                anchor_disagreement=ref.anchor_disagreement(), common_bias=ref.common_bias())
    return (ref, s_of), info


def read_replay(run_dir):
    import rosbag
    import tf.transformations as tft
    dist = Step()
    poses, quality = [], []
    with rosbag.Bag(os.path.join(run_dir, 'replay.bag')) as bag:
        for topic, msg, t in bag.read_messages(topics=['/trial/distance', '/amcl_pose', '/quality']):
            if topic == '/trial/distance':
                dist.add(t.to_sec(), msg.data)
            elif topic == '/amcl_pose':
                p, o = msg.pose.pose.position, msg.pose.pose.orientation
                yaw = tft.euler_from_quaternion([o.x, o.y, o.z, o.w])[2]
                poses.append(dict(stamp=msg.header.stamp.to_sec(), t=t.to_sec(), x=p.x, y=p.y, yaw=yaw))
            else:
                quality.append(dict(stamp=msg.header.stamp.to_sec(), t=t.to_sec(),
                                    sigma_along=msg.sigma_along, sigma_cross=msg.sigma_cross,
                                    sigma_yaw=msg.sigma_yaw, sigma_xy=msg.sigma_xy,
                                    lateral=msg.lateral))
    return dist, poses, quality


def nearest(ts, rows, t, gap):
    i = bisect.bisect_left(ts, t)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(ts) and abs(ts[j] - t) <= gap and (best is None or abs(ts[j] - t) < abs(ts[best] - t)):
            best = j
    return rows[best] if best is not None else None


def analyze_run(run_dir, refs, lat_cfg, cause_cfg):
    with open(os.path.join(run_dir, 'manifest.json')) as stream:
        m = json.load(stream)
    base = dict(run_id=m['run_id'], block=m['block'], level=m['level'], repeat=m['repeat'],
                outcome=m.get('outcome'))
    if m.get('outcome') != 'completed' or not os.path.exists(os.path.join(run_dir, 'replay.bag')):
        return base, [], None
    ref = refs.get(m['block'])
    if ref is None:
        return base, [], None
    (along_ref, s_of), walls = ref
    wall_t = [w['t'] for w in walls]
    heading = m['corridor']['heading']
    gap = lat_cfg['max_time_gap']
    dist, poses, quality = read_replay(run_dir)
    pose_t = [p['stamp'] for p in poses]
    rows = []
    for q in quality:
        s_replay = dist.at(q['t'])
        if s_replay is None:
            continue
        zone = zone_of(s_replay, m['zones'])
        p = nearest(pose_t, poses, q['stamp'], gap)
        w = nearest(wall_t, walls, q['stamp'], gap)
        s_bag = s_of.at(q['stamp'])
        e_along = None
        if p is not None and s_bag is not None:
            e_along = (p['x'] - along_ref.at(s_bag)) * math.cos(heading)
        e_cross = q['lateral'] - w['offset'] if w is not None else None
        e_yaw = None
        if p is not None and w is not None:
            e_yaw = cause.wrap_angle(cause.wrap_angle(p['yaw'] - heading) - w['yaw'])
        rows.append(dict(s=s_replay, zone=zone, stamp=q['stamp'], e_along=e_along, e_cross=e_cross,
                         e_yaw=e_yaw, sigma_along=q['sigma_along'], sigma_cross=q['sigma_cross'],
                         sigma_yaw=q['sigma_yaw'], sigma_xy=q['sigma_xy']))
    zone = cause_cfg['zone']
    sel = [r for r in rows if r['zone'] == zone]
    stats = dict(base)
    stats['n'] = len(sel)
    for axis, sigma_key in SIGMAS:
        err_key = 'e_' + axis
        errs = [r[err_key] for r in sel if r[err_key] is not None]
        sigmas = [r[sigma_key] for r in sel if r[sigma_key] is not None]
        norms = [abs(r[err_key]) / r[sigma_key] for r in sel
                 if r[err_key] is not None and r[sigma_key]]
        stats['n_' + axis] = len(errs)
        stats['e_' + axis + '_mean'] = cause.mean(errs)
        stats['abs_e_' + axis] = cause.mean([abs(e) for e in errs])
        stats['max_abs_e_' + axis] = max([abs(e) for e in errs]) if errs else None
        stats[sigma_key] = cause.mean(sigmas)
        stats['norm_' + axis] = cause.mean(norms)
    stats['sigma_xy'] = cause.mean([r['sigma_xy'] for r in sel if r['sigma_xy'] is not None])
    return base, [stats], dict(rows=rows, manifest=m)


def nest(stats, key):
    """[run stats] → {block: {level: [값]}}"""
    out = {}
    for s in stats:
        out.setdefault(s['block'], {}).setdefault(s['level'], []).append(s.get(key))
    return out


def fmt(v, digits=4):
    if v is None:
        return '-'
    if isinstance(v, float):
        return ('%.' + str(digits) + 'g') % v
    return '%s' % (v,)


def level_table(blocks, levels, title, unit=''):
    lines = ['| 블록 | ' + ' | '.join(levels) + ' |', '|' + '---|' * (len(levels) + 1)]
    for b in sorted(blocks):
        cells = [fmt(blocks[b].get(lv)) for lv in levels]
        lines.append('| %s | %s |' % (b, ' | '.join(cells)))
    med = ['| **중앙값** |']
    for lv in levels:
        vals = [blocks[b][lv] for b in blocks if blocks[b].get(lv) is not None]
        med.append(' %s |' % fmt(cause.median(vals)))
    lines.append(''.join(med))
    return ['**%s**%s' % (title, unit), ''] + lines + ['']


def compare_table(stats, levels, baseline, metrics, ci_level):
    """조건마다 L0 대비 블록별 차이, 방향 일치 수, HL 추정과 정확 CI, 반복 변동을 낸다.

    Phase 5와 같은 계산(analysis/phase5.py)을 조건만 바꿔 돌린 것이다. 판정이 아니라 비교용이다.
    """
    out = {}
    for metric, worse_when in metrics:
        rows = [dict(block=s['block'], level=s['level'], repeat=s['repeat'], value=s.get(metric))
                for s in stats]
        for level in levels:
            if level == baseline:
                continue
            res = phase5.compare_levels(rows, baseline, level, worse_when, ci_level)
            out.setdefault(metric, {})[level] = res
    return out


def plots(series, out_dir, cfg):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not available: skip plots')
        return []
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    colors = {'L0': '#1f77b4', 'L2': '#d62728', 'L2F': '#ff7f0e', 'L2R': '#2ca02c'}
    panels = (('e_along', 'sigma_along', 'e_along (m)'), ('e_cross', 'sigma_cross', 'e_cross (m)'),
              ('e_yaw', 'sigma_yaw', 'e_yaw (rad)'))
    made = []
    for block in sorted(set(v['manifest']['block'] for v in series.values())):
        runs = [v for v in series.values() if v['manifest']['block'] == block]
        zones = runs[0]['manifest']['zones']
        fig, axes = plt.subplots(len(panels), 1, figsize=(9, 2.4 * len(panels)), sharex=True)
        for ax, (err_key, sigma_key, label) in zip(axes, panels):
            ax.axvspan(zones[cfg['zone']][0], zones[cfg['zone']][1], color='0.92')
            ax.axhline(0.0, color='0.5', lw=0.6)
            for v in sorted(runs, key=lambda v: (v['manifest']['level'], v['manifest']['repeat'])):
                lv = v['manifest']['level']
                pts = [(r['s'], r[err_key], r[sigma_key]) for r in v['rows'] if r[err_key] is not None]
                if not pts:
                    continue
                first = v['manifest']['repeat'] == 0
                ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=0.8, alpha=0.75,
                        color=colors.get(lv, 'k'), label=lv if first else None)
                ax.plot([p[0] for p in pts], [p[2] for p in pts], lw=0.6, alpha=0.5, ls='--',
                        color=colors.get(lv, 'k'))
            ax.set_ylabel(label)
        axes[0].legend(fontsize=7, ncol=4)
        axes[-1].set_xlabel('trial distance s (m); solid = error vs /scan_raw reference, '
                            'dashed = AMCL sigma, gray = degradation zone')
        fig.suptitle('%s  (reference is not ground truth: same lidar, same map)' % block)
        fig.tight_layout()
        path = os.path.join(out_dir, block + '_error_vs_sigma.png')
        fig.savefig(path, dpi=120)
        plt.close(fig)
        made.append(path)
    return made


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', help='replay_bags.py 출력 폴더')
    parser.add_argument('--out', required=True)
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'cause_analysis.yaml'))
    parser.add_argument('--wall-cache', dest='wall_cache',
                        help='기존 Phase 5 wall_cache 폴더(있으면 재사용)')
    parser.add_argument('--no-plots', action='store_true')
    args = parser.parse_args()
    root = os.path.abspath(os.path.expanduser(args.root))
    out = os.path.abspath(os.path.expanduser(args.out))
    cache = os.path.join(out, 'ref_cache')
    for d in (out, cache):
        if not os.path.isdir(d):
            os.makedirs(d)
    cfg = load_yaml(args.config)
    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    laser_x = float(load_yaml(os.path.join(PKG, 'config', 'car_bringup.yaml'))['laser_static_tf']['x'])
    shared_cache = args.wall_cache or os.path.join(root, 'results', 'wall_cache')

    run_dirs = find_runs(root, out)
    manifests = {}
    for run_dir in run_dirs:
        with open(os.path.join(run_dir, 'manifest.json')) as stream:
            m = json.load(stream)
        manifests.setdefault(m['block'], m)
    refs, ref_info = {}, []
    for block, m in sorted(manifests.items()):
        print('reference:', block)
        along, info = along_reference(block, m['input']['path'], cfg, course['start_pose'][0], laser_x,
                                      cache)
        walls, winfo = wall_reference(block, m['input']['path'], os.path.join(PKG, 'config'),
                                      cache, shared_cache)
        info.update(wall=winfo)
        ref_info.append(info)
        if along is not None:
            refs[block] = (along, walls)
    lat_cfg = load_yaml(os.path.join(PKG, 'config', 'lateral.yaml'))
    stats, series = [], {}
    for run_dir in run_dirs:
        print('analyzing', os.path.relpath(run_dir, root))
        base, rows, s = analyze_run(run_dir, refs, lat_cfg, cfg)
        stats += rows
        if s is not None:
            series[base['run_id']] = s
    levels = [lv for lv in cfg['levels'] if any(s['level'] == lv for s in stats)]

    nested = {}
    for key in ('abs_e_along', 'abs_e_cross', 'abs_e_yaw', 'sigma_along', 'sigma_cross', 'sigma_yaw',
                'sigma_xy', 'norm_along', 'norm_cross', 'norm_yaw', 'e_along_mean', 'e_cross_mean',
                'e_yaw_mean', 'max_abs_e_along', 'max_abs_e_cross'):
        nested[key] = cause.block_mean(nest(stats, key))
    verdict = cause.overconfidence_verdict(nested['abs_e_along'], nested['sigma_along'],
                                           nested['norm_along'], cfg['baseline_level'],
                                           cfg['primary_degraded_level'], cfg['overconfidence'])
    record = {}
    for axis in ('cross', 'yaw'):
        record[axis] = cause.overconfidence_verdict(
            nested['abs_e_' + axis], nested['sigma_' + axis], nested['norm_' + axis],
            cfg['baseline_level'], cfg['primary_degraded_level'], cfg['overconfidence'])

    def level_median(key):
        out = {}
        for lv in levels:
            vals = [nested[key][b][lv] for b in nested[key] if nested[key][b].get(lv) is not None]
            out[lv] = cause.median(vals)
        return out

    feas = cause.feasibility_rows(level_median('sigma_yaw'), level_median('sigma_cross'),
                                  cfg['baseline_level'], cfg['feasibility'])
    metrics = (('sigma_along', 'higher'), ('sigma_cross', 'higher'), ('sigma_yaw', 'higher'),
               ('abs_e_along', 'higher'), ('abs_e_cross', 'higher'), ('abs_e_yaw', 'higher'))
    compare = compare_table(stats, levels, cfg['baseline_level'], metrics, cfg['compare_ci_level'])
    # Confidence 환산은 "가장 크게 반응한 성분"으로 본다. 그래야 v2가 가장 유리한 경우를 보게 된다.
    conf_cfg = load_yaml(os.path.join(PKG, 'config', 'confidence.yaml'))
    deg = cfg['primary_degraded_level']
    reach = cause.confidence_reach(compare['sigma_cross'][deg]['hl'], compare['sigma_yaw'][deg]['hl'],
                                   conf_cfg, cfg['feasibility'])
    summary = dict(levels=levels, verdict=verdict, recorded=record, reference=ref_info,
                   confidence_reach=reach,
                   compare=dict((m, dict((lv, dict((k, r[k]) for k in
                                                   ('n', 'worse', 'hl', 'ci_low', 'ci_high', 'ci_level',
                                                    'replay_spread')))
                                          for lv, r in by_level.items()))
                                for m, by_level in compare.items()),
                   feasibility=feas, block_values=nested,
                   level_medians=dict((k, level_median(k)) for k in nested),
                   config=cfg, runs=[dict((k, s.get(k)) for k in
                                          ('run_id', 'block', 'level', 'repeat', 'outcome', 'n',
                                           'n_along', 'n_cross', 'n_yaw'))
                                     for s in stats])
    with io.open(os.path.join(out, 'cause_analysis.json'), 'w', encoding='utf-8') as stream:
        stream.write(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False,
                                default=lambda o: None))
    keys = ['run_id', 'block', 'level', 'repeat', 'outcome', 'n', 'n_along', 'n_cross', 'n_yaw']
    keys += ['e_along_mean', 'abs_e_along', 'max_abs_e_along', 'sigma_along', 'norm_along']
    keys += ['e_cross_mean', 'abs_e_cross', 'max_abs_e_cross', 'sigma_cross', 'norm_cross']
    keys += ['e_yaw_mean', 'abs_e_yaw', 'sigma_yaw', 'norm_yaw', 'sigma_xy']
    with open(os.path.join(out, 'cause_metrics.csv'), 'w') as stream:
        w = csv.DictWriter(stream, [str(k) for k in keys])
        w.writeheader()
        for s in sorted(stats, key=lambda s: s['run_id']):
            w.writerow(dict((str(k), fmt(s.get(k), 6)) for k in keys))
    made = [] if args.no_plots else plots(series, os.path.join(out, 'plots'), cfg)

    lines = ['# 원인 분석 결과표 (기계 생성, analysis/phase5_cause.py)', '',
             '> 기준은 GT가 아니다(같은 라이다, 같은 맵). 사후 보정 bag의 한계 3종이 그대로 적용된다.',
             '', '## 0번 기준 판정', '',
             '- 결론: **%s**' % verdict['verdict'],
             '- 조건 1(|e_along| 증가 + sigma_along 감소 동시): %d / %d 블록 (필요 %d) → %s'
             % (verdict['both_count'], verdict['usable_blocks'], cfg['overconfidence']['min_blocks_both'],
                'OK' if verdict['condition_1'] else 'NO'),
             '- 조건 2(norm_along 블록 중앙값 비): L0 %s, L2 %s, 비 %s (필요 >= %s) → %s'
             % (fmt(verdict['norm_median_baseline']), fmt(verdict['norm_median_degraded']),
                fmt(verdict['norm_ratio']), cfg['overconfidence']['norm_ratio'],
                'OK' if verdict['condition_2'] else 'NO'), '']
    lines += ['## 기준 자체 정확도', '',
              '| 블록 | 닻 불일치(m) | 공통 편향(m) | dip 수 | 벽 맞춤 성공률 |', '|---|---|---|---|---|']
    for info in ref_info:
        lines.append('| %s | %s | %s | %s | %s |'
                     % (info['block'], fmt(info.get('anchor_disagreement')), fmt(info.get('common_bias')),
                        info.get('dips'), fmt(info['wall']['fit_rate'])))
    lines += ['']
    for key, title in (('sigma_along', 'sigma_along (m)'), ('sigma_cross', 'sigma_cross (m)'),
                       ('sigma_yaw', 'sigma_yaw (rad)'), ('abs_e_along', 'mean |e_along| (m)'),
                       ('abs_e_cross', 'mean |e_cross| (m)'), ('abs_e_yaw', 'mean |e_yaw| (rad)'),
                       ('norm_along', '|e_along| / sigma_along'),
                       ('norm_cross', '|e_cross| / sigma_cross'),
                       ('norm_yaw', '|e_yaw| / sigma_yaw')):
        lines += level_table(nested[key], levels, title)
    lines += ['## 조건별 비교 (L0 대비, Phase 5와 같은 계산)', '',
              '방향 일치 = L0보다 나빠진(값이 커진) 블록 수. HL과 CI는 블록별 차이의 Hodges-Lehmann '
              '추정과 정확 CI다. 반복 변동 = 같은 블록·같은 조건 재생 3회 값의 (최대-최소) 중앙값.', '',
              '| 지표 | 조건 | 방향 일치 | HL | CI | 반복 변동 |', '|---|---|---|---|---|---|']
    for metric, unused in metrics:
        for level in levels:
            if level == cfg['baseline_level']:
                continue
            r = compare[metric][level]
            ci = '-' if r['ci_low'] is None else '[%s, %s]' % (fmt(r['ci_low']), fmt(r['ci_high']))
            lines.append('| %s | %s | %d / %d | %s | %s | %s |'
                         % (metric, level, r['worse'], r['n'], fmt(r['hl']), ci,
                            fmt(r['replay_spread'])))
    lines += ['', '## 실현 가능성', '',
              '예측 거리 L = v_max %s x N %d x dt %s = **%.3f m**, 좌우 여유 %s m (기하 재계산 %s m)'
              % (cfg['feasibility']['v_max'], cfg['feasibility']['mpc_horizon_n'],
                 cfg['feasibility']['mpc_dt'], feas['horizon_m'], feas['lateral_margin'],
                 feas['lateral_margin_geom']), '',
              '| 조건 | sigma_yaw | L*tan(sigma_yaw) | 여유 대비 | d_sigma_yaw | L*tan(d_sigma_yaw) | 여유 대비 '
              '| sigma_cross | d_sigma_cross | 여유 대비 |',
              '|' + '---|' * 10]
    for r in feas['rows']:
        lines.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |'
                     % (r['level'], fmt(r['sigma_yaw']), fmt(r['lat_from_sigma_yaw']),
                        fmt(r['lat_from_sigma_yaw_frac_margin']), fmt(r['d_sigma_yaw']),
                        fmt(r['lat_from_d_sigma_yaw']), fmt(r['lat_from_d_sigma_yaw_frac_margin']),
                        fmt(r['sigma_cross']), fmt(r['d_sigma_cross']),
                        fmt(r['d_sigma_cross_frac_margin'])))
    lines += ['', '### Confidence와 목표 속도로의 환산 (%s 기준, L0 대비 HL)' % deg, '',
              '속도 폭 = v_max %s - 모터 하한 %s = %.3f m/s. P-B1 속도 일치 허용 오차 = %s x v_max = %.3f m/s.'
              % (cfg['feasibility']['v_max'], cfg['feasibility']['v_min_motor'],
                 reach[0]['speed_span'], cfg['feasibility']['speed_match_tolerance'],
                 reach[0]['speed_tolerance']), '',
              '| 성분 | d_sigma | 매핑 폭 | d_score | d_speed(m/s) | 허용 오차 넘김 |',
              '|---|---|---|---|---|---|']
    for r in reach:
        lines.append('| %s | %s | %s | %s | %s | %s |'
                     % (r['channel'], fmt(r['d_sigma']), fmt(r['mapping_width']), fmt(r['d_score']),
                        fmt(r['d_speed']), 'yes' if r['speed_above_tolerance'] else '**no**'))
    lines += ['', '## 기록만 (판정 조건 아님)', '',
              '| 축 | 조건1 블록 수 | norm 중앙값 L0 | norm 중앙값 L2 | 비 |', '|---|---|---|---|---|']
    for axis in ('cross', 'yaw'):
        r = record[axis]
        lines.append('| %s | %d / %d | %s | %s | %s |'
                     % (axis, r['both_count'], r['usable_blocks'], fmt(r['norm_median_baseline']),
                        fmt(r['norm_median_degraded']), fmt(r['norm_ratio'])))
    lines += ['', '## 그래프', ''] + ['- `%s`' % os.path.relpath(p, out) for p in made] + ['']
    text = '\n'.join(lines)
    with io.open(os.path.join(out, 'cause_analysis.md'), 'w', encoding='utf-8') as stream:
        stream.write(text)
    print(text.encode('utf-8') if sys.version_info[0] == 2 else text)


if __name__ == '__main__':
    main()
