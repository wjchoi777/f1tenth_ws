#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Phase 5 분석: analyze_replay.py의 metrics.csv와 config/phase5_criteria.yaml로 GO/NO-GO를 계산한다.

예) python analysis/phase5.py ~/conf_speed_replay/results/metrics.csv

run(재생)마다 열화 구간 Quality 평균 → 블록(bag)별 L0, L2 값 → 차이, 방향 일치 수,
Hodges-Lehmann 추정과 정확 CI, dynamic range. 실패한 재생과 결측 블록도 표에 남긴다.
기준 파일이 FROZEN이고 동결 태그 시점과 같을 때만 확정 판정으로 표시한다(결과를 본 뒤 기준을 바꾸지 않으려고).
"""
from __future__ import division, print_function, unicode_literals

import argparse
import csv
import datetime
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.phase5 import compare_levels, evaluate  # noqa: E402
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


def freeze_state(path, crit):
    """기준 파일과 frozen_files가 동결 태그 시점과 같은지. git이 없거나 태그가 없으면 확정이 아니다."""
    if crit['status'] != 'FROZEN':
        return False, 'status is %s' % crit['status']
    repo = os.path.dirname(os.path.abspath(path))

    def git(*args):
        with open(os.devnull, 'w') as devnull:
            return subprocess.check_output(('git', '-C', repo) + args, stderr=devnull)
    try:
        top = os.path.realpath(git('rev-parse', '--show-toplevel').decode('utf-8').strip())
    except (OSError, subprocess.CalledProcessError):
        return False, 'not a git checkout'
    # --criteria로 다른 파일을 줬으면 그 파일 자체도 확인한다.
    files = [os.path.realpath(path)] + [os.path.realpath(os.path.join(PKG, f))
                                        for f in crit.get('frozen_files', [])]
    for f in sorted(set(files)):
        rel = os.path.relpath(f, top)
        try:
            tagged = git('show', '%s:%s' % (crit['freeze_tag'], rel))
        except (OSError, subprocess.CalledProcessError):
            return False, 'tag %s not found or %s not in it' % (crit['freeze_tag'], rel)
        with open(f, 'rb') as stream:
            if stream.read() != tagged:
                return False, '%s differs from tag %s' % (rel, crit['freeze_tag'])
    return True, 'matches tag %s (%d files)' % (crit['freeze_tag'], len(set(files)))


def fmt(v):
    return '-' if v is None else '%.4g' % v


def table(res, title):
    lines = ['### ' + title, '',
             'HL 추정 %s, CI [%s, %s] (실제 신뢰수준 %s), 나빠진 블록 %d / %d, 재생 반복 변동(중앙값) %s' % (
                 fmt(res['hl']), fmt(res['ci_low']), fmt(res['ci_high']),
                 '-' if res['ci_level'] is None else '%.1f%%' % (100 * res['ci_level']),
                 res['worse'], res['n'], fmt(res['replay_spread'])), '',
             '| 블록 | L0 평균 (재생값) | L2 평균 (재생값) | 차이(나빠지는 쪽 +) |', '|---|---|---|---|']
    for b in res['blocks']:
        lines.append('| %s | %s (%s) | %s (%s) | %s |' % (
            b['block'], fmt(b['baseline']), ', '.join(fmt(v) for v in b['baseline_values']),
            fmt(b['degraded']), ', '.join(fmt(v) for v in b['degraded_values']), fmt(b['diff'])))
    return lines + ['']


def decode_note(note):
    """argv는 Python 2에서 바이트 문자열이고 이 파일은 unicode_literals를 쓴다.
    한국어 주석(UTF-8)을 그대로 섞으면 암묵적 ascii 디코딩에서 터지므로 먼저 유니코드로 바꾼다."""
    if note and not isinstance(note, type(u'')):
        return note.decode('utf-8')
    return note


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('metrics')
    parser.add_argument('--criteria', default=os.path.join(PKG, 'config', 'phase5_criteria.yaml'))
    parser.add_argument('--out')
    parser.add_argument('--note', help='보고서에 넣을 데이터 출처 한계 한 줄(판정 계산에는 쓰지 않는다)')
    args = parser.parse_args()
    crit = load_yaml(args.criteria)
    frozen, freeze_note = freeze_state(args.criteria, crit)
    p, d = crit['primary'], crit['dynamic_range']
    result = evaluate(load_rows(args.metrics, p['metric'], p['zone'], p['stat']),
                      load_rows(args.metrics, d['metric'], d['zone'], d['stat']), crit)
    head = '# Phase 5 GO/NO-GO' + ('' if frozen else ' (임시: 기준 미동결, 결과로 쓰지 않는다)')
    lines = [head, '', '생성 %s, 기준 파일: %s' % (datetime.datetime.now().isoformat(), freeze_note), '']
    note = decode_note(args.note)
    if note:
        # 판정 바로 위에 둔다. 판정만 인용되는 것을 막으려는 것이다. 기준과 계산에는 영향이 없다.
        lines += ['> **%s**' % note, '']
    lines += ['판정: **%s**' % result['verdict'], '']
    lines += ['- ' + r for r in result['reasons']] + ['']
    lines += table(result['primary'], 'primary: %s (%s %s)' % (p['metric'], p['zone'], p['stat']))
    lines += table(result['dynamic_range'], 'dynamic range: %s (%s %s)' % (d['metric'], d['zone'], d['stat']))
    lines += ['## 보조 신호 (탐색적, 판정에 쓰지 않음)', '']
    secondary = {}
    for metric in crit.get('secondary', []):
        secondary[metric] = compare_levels(load_rows(args.metrics, metric, p['zone'], p['stat']),
                                           crit['baseline_level'], crit['degraded_level'],
                                           'lower' if metric in WORSE_LOWER else 'higher', crit['ci_level'])
        lines += table(secondary[metric], metric)
    text = '\n'.join(lines) + '\n'
    out = args.out or os.path.dirname(os.path.abspath(args.metrics))
    with io.open(os.path.join(out, 'phase5.md'), 'w', encoding='utf-8') as stream:
        stream.write(text)
    with open(os.path.join(out, 'phase5.json'), 'w') as stream:
        json.dump(dict(frozen=frozen, freeze_note=freeze_note, criteria=crit, result=result,
                       secondary=secondary), stream, indent=2, sort_keys=True)
    print(text.encode('utf-8') if sys.version_info[0] == 2 else text)


if __name__ == '__main__':
    main()
