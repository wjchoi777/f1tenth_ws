#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""analyze_replay.py의 metrics.csv와 config/phase5.yaml 규칙으로 Phase 5 GO/NO-GO를 계산한다.

예) python tools/phase5_gonogo.py ~/conf_speed_replay/results/metrics.csv

phase5.yaml이 FROZEN이 아니면 판정을 "임시"로 표시한다. 기준을 결과를 본 뒤 바꾸지 않기 위해서다.
보조 신호는 같은 계산을 보여 주기만 하고 판정에 쓰지 않는다.
"""
from __future__ import division, print_function, unicode_literals

import argparse
import csv
import datetime
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.phase5 import evaluate  # noqa: E402
from conf_speed.trial import load_yaml  # noqa: E402

WORSE_LOWER = ('confidence', 'raw')


def load_rows(path, metric, zone, stat):
    rows = []
    with open(path) as stream:
        for r in csv.DictReader(stream):
            if r['metric'] != metric or r['zone'] != zone:
                continue
            v = r[stat]
            rows.append(dict(block=r['block'], level=r['level'], repeat=int(r['repeat']),
                             value=None if v in ('', '-') else float(v)))
    return rows


def fmt(v):
    return '-' if v is None else '%.4g' % v


def report(result, title):
    lines = ['### ' + title, '', '판정: **%s**' % result['verdict'], '']
    lines += ['- ' + r for r in result['reasons']]
    lines += ['', '| 블록 | 기준 레벨 (반복값) | 열화 레벨 (반복값) | 차이(나쁜 쪽 +) | 나빠짐 |', '|---|---|---|---|---|']
    for b in result['blocks']:
        lines.append('| %s | %s (%s) | %s (%s) | %s | %s |' % (
            b['block'], fmt(b['baseline']), ', '.join(fmt(v) for v in b['baseline_values']),
            fmt(b['degraded']), ', '.join(fmt(v) for v in b['degraded_values']), fmt(b['diff']),
            '-' if b['worse'] is None else ('예' if b['worse'] else '아니오')))
    return lines + ['']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('metrics')
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'phase5.yaml'))
    parser.add_argument('--out')
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    frozen = cfg['status'] == 'FROZEN'
    prim = cfg['primary']
    rule = dict(baseline_level=cfg['baseline_level'], degraded_level=cfg['degraded_level'],
                worse_when=prim['worse_when'], required_blocks=cfg['required_blocks'],
                min_blocks_worse=cfg['min_blocks_worse'])
    result = evaluate(load_rows(args.metrics, prim['metric'], prim['zone'], prim['stat']), rule)
    head = '# Phase 5 GO/NO-GO' + ('' if frozen else ' (임시: phase5.yaml이 FROZEN이 아님, 결과로 쓰지 않는다)')
    lines = [head, '', '생성: %s, 규칙 파일 상태: %s' % (datetime.datetime.now().isoformat(), cfg['status']), '']
    lines += report(result, 'primary: %s (%s, %s)' % (prim['metric'], prim['zone'], prim['stat']))
    lines += ['## 보조 신호 (탐색적, 판정에 쓰지 않음)', '']
    secondary = {}
    for metric in cfg.get('secondary', []):
        r = dict(rule, worse_when='lower' if metric in WORSE_LOWER else 'higher')
        secondary[metric] = evaluate(load_rows(args.metrics, metric, prim['zone'], prim['stat']), r)
        lines += report(secondary[metric], metric)
    text = '\n'.join(lines) + '\n'
    out = args.out or os.path.dirname(os.path.abspath(args.metrics))
    with io.open(os.path.join(out, 'phase5.md'), 'w', encoding='utf-8') as stream:
        stream.write(text)
    with open(os.path.join(out, 'phase5.json'), 'w') as stream:
        json.dump(dict(status=cfg['status'], primary=prim, rule=rule, result=result, secondary=secondary),
                  stream, indent=2, sort_keys=True)
    print(text.encode('utf-8') if sys.version_info[0] == 2 else text)


if __name__ == '__main__':
    main()
