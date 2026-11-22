#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""replay_bags.py 출력(manifest.json + replay.bag)에서 구간별 Quality, Confidence, e_lat를 계산한다.

예) python tools/analyze_replay.py ~/conf_speed_replay
    -> ~/conf_speed_replay/results/{metrics.csv, summary.md, plots/*.png}

같은 bag과 같은 설정이면 같은 숫자가 나온다(난수 없음). 실패한 재생도 표에 남기고 지우지 않는다.
e_lat = AMCL 좌우 위치(복도 중심선 기준) - /scan_raw 벽 맞춤 측면 오프셋. 대용 기준이며 참값이 아니다.
구간은 재생에서 다시 계산한 주행 거리(/trial/distance)로 정한다. localization pose로 정하지 않는다.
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
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
import wall_offset  # noqa: E402
from conf_speed.phase5 import median  # noqa: E402
from conf_speed.trial import zone_of  # noqa: E402

QUALITY = ('sigma_xy', 'sigma_yaw', 'sigma_along', 'sigma_cross', 'spread_along', 'spread_cross', 'spread_yaw')
CONF = ('confidence', 'raw')
# 요약 표에 보일 후보. 전체는 metrics.csv에 있다.
SUMMARY = ('sigma_along', 'sigma_xy', 'sigma_cross', 'sigma_yaw', 'confidence', 'e_lat_abs')
FIELDS = ['run_id', 'block', 'level', 'repeat', 'outcome', 'zone', 'metric', 'n', 'median', 'mean',
          'p95', 'max']


def find_runs(root):
    out = []
    for base, dirs, files in os.walk(root):
        if 'manifest.json' in files:
            out.append(base)
    return sorted(out)


def percentile(values, q):
    # analyze_runs.py와 같은 최근접 순위 방식
    if not values:
        return None
    s = sorted(values)
    return s[max(0, min(len(s) - 1, int(math.ceil(q / 100.0 * len(s))) - 1))]


class Step(object):
    """시각 → 마지막 값 계단 함수(주행 거리, 트리거 상태 조회용)."""

    def __init__(self):
        self.t, self.v = [], []

    def add(self, t, v):
        self.t.append(t)
        self.v.append(v)

    def at(self, t):
        i = bisect.bisect_right(self.t, t) - 1
        return self.v[i] if i >= 0 else None


def wall_rows(run_dir, manifest, cache_root):
    """입력 bag의 벽 맞춤 결과. 레벨과 무관하므로 블록마다 한 번만 계산해 둔다."""
    cache = os.path.join(cache_root, manifest['block'] + '_wall.csv')
    if not os.path.exists(cache):
        setup = wall_offset.load_setup(os.path.join(run_dir, 'config'))
        rows = wall_offset.compute(manifest['input']['path'], setup)
        wall_offset.write_csv(rows, cache)
    return wall_offset.read_csv(cache)


def nearest(ts, rows, t, gap):
    i = bisect.bisect_left(ts, t)
    best = None
    for j in (i - 1, i):
        if 0 <= j < len(ts) and abs(ts[j] - t) <= gap and (best is None or abs(ts[j] - t) < abs(ts[best] - t)):
            best = j
    return rows[best] if best is not None else None


def read_replay(run_dir):
    import rosbag
    dist, trig = Step(), Step()
    quality, conf = [], []
    with rosbag.Bag(os.path.join(run_dir, 'replay.bag')) as bag:
        for topic, msg, t in bag.read_messages():
            ts = t.to_sec()
            if topic == '/trial/distance':
                dist.add(ts, msg.data)
            elif topic == '/replay/trigger_state':
                trig.add(ts, json.loads(msg.data).get('inside'))
            elif topic == '/quality':
                row = dict((k, getattr(msg, k)) for k in QUALITY)
                row.update(t=ts, stamp=msg.header.stamp.to_sec(), lateral=msg.lateral)
                quality.append(row)
            elif topic == '/confidence':
                conf.append(dict(t=ts, confidence=msg.confidence, raw=msg.raw, stale=msg.stale))
    return dist, trig, quality, conf


def analyze_run(run_dir, cache_root, lat_cfg):
    with open(os.path.join(run_dir, 'manifest.json')) as stream:
        m = json.load(stream)
    base = dict(run_id=m['run_id'], block=m['block'], level=m['level'], repeat=m['repeat'],
                outcome=m.get('outcome'))
    if m.get('outcome') != 'completed' or not os.path.exists(os.path.join(run_dir, 'replay.bag')):
        return base, [], None
    zones = m['zones']
    dist, trig, quality, conf = read_replay(run_dir)
    walls = [w for w in wall_rows(run_dir, m, cache_root) if w['ok']]
    wall_t = [w['t'] for w in walls]
    samples = {}
    series = dict(quality=[], conf=[])

    def add(zone, metric, value):
        if value is None or math.isnan(value) or math.isinf(value):
            return
        samples.setdefault((zone, metric), []).append(value)

    mask_check = dict(inside=0, total=0)
    for q in quality:
        s = dist.at(q['t'])
        if s is None:
            continue
        zone = zone_of(s, zones)
        w = nearest(wall_t, walls, q['stamp'], lat_cfg['max_time_gap'])
        e_lat = q['lateral'] - w['offset'] if w is not None else None
        q.update(s=s, zone=zone, e_lat=e_lat)
        series['quality'].append(q)
        if zone == 'degradation' and m['mask_mode'] == 'segment':
            mask_check['total'] += 1
            mask_check['inside'] += 1 if trig.at(q['t']) else 0
        for z in (zone, 'moving') if zone in ('accel', 'entry', 'degradation', 'recovery', 'stop') else (zone,):
            for k in QUALITY:
                add(z, k, q[k])
            if e_lat is not None:
                add(z, 'e_lat', e_lat)
                add(z, 'e_lat_abs', abs(e_lat))
    for c in conf:
        s = dist.at(c['t'])
        if s is None:
            continue
        zone = zone_of(s, zones)
        c.update(s=s, zone=zone)
        series['conf'].append(c)
        for z in (zone, 'moving') if zone in ('accel', 'entry', 'degradation', 'recovery', 'stop') else (zone,):
            for k in CONF:
                add(z, k, c[k])
    rows = []
    for (zone, metric), vals in sorted(samples.items()):
        rows.append(dict(base, zone=zone, metric=metric, n=len(vals), median=median(vals),
                         mean=sum(vals) / len(vals), p95=percentile(vals, 95), max=max(vals)))
    # segment 모드인데 열화 구간 샘플에서 masking이 켜져 있지 않았다면 재생 설정이 잘못된 것이다.
    # L0 trial은 트리거 레벨이 바뀌지 않아(L0→L0) 확인할 것이 없다. 열화 레벨이 구간 밖 레벨과 다를 때만 본다.
    trig_cfg = wall_offset.load_yaml(os.path.join(run_dir, 'config', 'distance_trigger.yaml'))
    if mask_check['total'] and m['level'] != trig_cfg['inactive_level']:
        rows.append(dict(base, zone='degradation', metric='mask_active_frac', n=mask_check['total'],
                         median=mask_check['inside'] / mask_check['total'],
                         mean=mask_check['inside'] / mask_check['total'], p95=None, max=None))
    return base, rows, dict(series, zones=zones, manifest=m)


def fmt(v, digits=4):
    if v is None:
        return '-'
    if isinstance(v, float):
        return ('%.' + str(digits) + 'g') % v
    return '%s' % (v,)


# 그림 각주의 한국어가 두부(tofu)로 나오지 않게 쓸 글꼴. 없으면 기본 글꼴로 두고 넘어간다.
KO_FONTS = ('/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
            '/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf',
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc')


def korean_font(size):
    from matplotlib import font_manager
    for path in KO_FONTS:
        if os.path.exists(path):
            return font_manager.FontProperties(fname=path, size=size)
    return font_manager.FontProperties(size=size)


def decode_note(note):
    """argv는 Python 2에서 바이트 문자열이고 이 파일은 unicode_literals를 쓴다.
    한국어 주석(UTF-8)을 그대로 섞으면 암묵적 ascii 디코딩에서 터지므로 먼저 유니코드로 바꾼다."""
    if note and not isinstance(note, type(u'')):
        return note.decode('utf-8')
    return note


def summarize(bases, rows, note=None):
    lines = ['# 재생 분석 요약', '']
    if note:
        # 데이터 출처 한계를 표 바로 위에 둔다. 요약만 보고 결과를 인용하는 일을 막으려는 것이다.
        lines += ['> **%s**' % note, '']
    lines += ['값은 열화 구간(degradation) 샘플 중앙값을 반복 재생 사이 중앙값으로 묶은 것이다. [최소~최대]는 반복 간 범위.',
             'Quality 후보는 클수록 나쁘고 Confidence는 작을수록 나쁘다. e_lat_abs는 |AMCL 좌우 - 벽 맞춤 좌우|(m).',
             '실패한 재생도 아래 실행 목록에 남긴다. 판정은 analysis/phase5.py가 config/phase5_criteria.yaml 기준(재생별 구간 평균)으로만 한다.', '']
    blocks = sorted(set(b['block'] for b in bases))
    levels = sorted(set(b['level'] for b in bases))
    lines.append('| 블록 | 레벨 | 재생 | ' + ' | '.join(SUMMARY) + ' | masking 켜짐 |')
    lines.append('|' + '---|' * (len(SUMMARY) + 4))
    for b in blocks:
        for level in levels:
            runs = [x for x in bases if x['block'] == b and x['level'] == level]
            ok = [x for x in runs if x['outcome'] == 'completed']
            cells = []
            for metric in SUMMARY + ('mask_active_frac',):
                vals = [r['median'] for r in rows if r['block'] == b and r['level'] == level
                        and r['zone'] == 'degradation' and r['metric'] == metric and r['median'] is not None]
                cells.append('-' if not vals else '%s [%s~%s]' % (fmt(median(vals)), fmt(min(vals), 3),
                                                                  fmt(max(vals), 3)))
            lines.append('| %s | %s | %d/%d | %s |' % (b, level, len(ok), len(runs), ' | '.join(cells)))
    lines += ['', '## 실행 목록', '', '| run_id | 결과 |', '|---|---|']
    for x in sorted(bases, key=lambda x: x['run_id']):
        lines.append('| %s | %s |' % (x['run_id'], x['outcome']))
    return '\n'.join(lines) + '\n'


def plot(series_by_run, out_dir, note=None):
    """블록마다 s(주행 거리)에 따른 후보 신호. matplotlib이 없으면 건너뛴다."""
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        print('matplotlib not available: skip plots')
        return
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    colors = {'L0': '#1f77b4', 'L1': '#2ca02c', 'L2': '#d62728'}
    panels = (('quality', 'sigma_along', 'sigma_along (m)'), ('quality', 'sigma_cross', 'sigma_cross (m)'),
              ('quality', 'sigma_xy', 'sigma_xy (m)'), ('conf', 'confidence', 'Confidence'),
              ('quality', 'e_lat', 'e_lat (m)'))
    for block in sorted(set(v['manifest']['block'] for v in series_by_run.values())):
        runs = [v for v in series_by_run.values() if v['manifest']['block'] == block]
        fig, axes = plt.subplots(len(panels), 1, figsize=(9, 2.2 * len(panels)), sharex=True)
        zones = runs[0]['zones']
        for ax, (kind, key, label) in zip(axes, panels):
            ax.axvspan(zones['degradation'][0], zones['degradation'][1], color='0.9')
            for v in sorted(runs, key=lambda v: (v['manifest']['level'], v['manifest']['repeat'])):
                pts = [(p['s'], p[key]) for p in v[kind] if p.get(key) is not None]
                if pts:
                    lv = v['manifest']['level']
                    ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=0.8, alpha=0.7,
                            color=colors.get(lv, 'k'), label='%s r%d' % (lv, v['manifest']['repeat']))
            ax.set_ylabel(label)
        axes[0].legend(fontsize=6, ncol=4)
        axes[-1].set_xlabel('trial distance s (m), gray = degradation zone')
        fig.suptitle(block)
        fig.tight_layout()
        if note:
            # 그림만 떼어 보더라도 사후 보정 데이터임을 알 수 있게 아래에 적는다.
            fig.subplots_adjust(bottom=0.09)
            fig.text(0.01, 0.005, note, color='#777777', fontproperties=korean_font(6))
        fig.savefig(os.path.join(out_dir, block + '.png'), dpi=120)
        plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--out')
    parser.add_argument('--no-plots', action='store_true')
    parser.add_argument('--note', help='요약과 그림에 넣을 데이터 출처 한계 한 줄')
    args = parser.parse_args()
    root = os.path.abspath(os.path.expanduser(args.root))
    out = args.out or os.path.join(root, 'results')
    cache = os.path.join(out, 'wall_cache')
    if not os.path.isdir(cache):
        os.makedirs(cache)
    bases, rows, series = [], [], {}
    for run_dir in find_runs(root):
        if os.path.realpath(run_dir).startswith(os.path.realpath(out)):
            continue
        lat_cfg = wall_offset.load_yaml(os.path.join(run_dir, 'config', 'lateral.yaml'))
        print('analyzing', os.path.relpath(run_dir, root))
        base, r, s = analyze_run(run_dir, cache, lat_cfg)
        bases.append(base)
        rows += r
        if s is not None:
            series[base['run_id']] = s
    with open(os.path.join(out, 'metrics.csv'), 'w') as stream:
        w = csv.DictWriter(stream, [str(f) for f in FIELDS])
        w.writeheader()
        for r in rows:
            w.writerow(dict((str(k), fmt(r.get(k), 6) if isinstance(r.get(k), float) else r.get(k))
                            for k in FIELDS))
    with open(os.path.join(out, 'runs.json'), 'w') as stream:
        json.dump(bases, stream, indent=2, sort_keys=True)
    note = decode_note(args.note)
    summary = summarize(bases, rows, note)
    with io.open(os.path.join(out, 'summary.md'), 'w', encoding='utf-8') as stream:
        stream.write(summary)
    if not args.no_plots and series:
        plot(series, os.path.join(out, 'plots'), note)
    print(summary.encode('utf-8') if sys.version_info[0] == 2 else summary)


if __name__ == '__main__':
    main()
