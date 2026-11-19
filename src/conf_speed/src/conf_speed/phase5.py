# -*- coding: utf-8 -*-
"""Phase 5 GO/NO-GO 판정 계산(docs/experiment_design.md 7절). rospy를 쓰지 않는다.

판정 규칙과 숫자는 config/phase5.yaml에 두고 결과를 보기 전에 동결한다. 이 모듈은 그 규칙을 그대로 계산만 한다.
블록 = 저속 직선 주행 bag 하나. 같은 bag을 L0와 L2로 여러 번 재생해 열화 구간의 Quality 값을 얻는다.
"""
from __future__ import division


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def evaluate(rows, rule):
    """rows: [{'block', 'level', 'repeat', 'value'}], value가 None이면 그 재생은 결측.

    rule: baseline_level, degraded_level, worse_when('higher'|'lower'), required_blocks, min_blocks_worse.
    반환: 판정과 블록별 근거. 결측 블록은 지우지 않고 표시만 하며 판정 가능한 블록 수에서 빠진다.
    """
    sign = 1.0 if rule['worse_when'] == 'higher' else -1.0
    if rule['worse_when'] not in ('higher', 'lower'):
        raise ValueError('worse_when must be higher or lower')
    base, deg = rule['baseline_level'], rule['degraded_level']
    blocks = sorted(set(r['block'] for r in rows))
    detail = []
    spreads = []
    for b in blocks:
        item = dict(block=b)
        for key, level in (('baseline', base), ('degraded', deg)):
            vals = [r['value'] for r in rows if r['block'] == b and r['level'] == level
                    and r['value'] is not None]
            item[key + '_values'] = vals
            item[key] = median(vals)
            # 같은 bag·같은 레벨을 다시 재생했을 때의 흔들림. AMCL 난수와 처리 타이밍에서 온다.
            if len(vals) >= 2:
                spreads.append(max(vals) - min(vals))
        if item['baseline'] is None or item['degraded'] is None:
            item['diff'] = None
            item['worse'] = None
        else:
            item['diff'] = sign * (item['degraded'] - item['baseline'])
            item['worse'] = item['diff'] > 0
        detail.append(item)
    valid = [d for d in detail if d['diff'] is not None]
    worse = sum(1 for d in valid if d['worse'])
    diff_median = median([d['diff'] for d in valid])
    noise = median(spreads)
    reasons = []
    if len(valid) < rule['required_blocks']:
        verdict = 'UNDETERMINED'
        reasons.append('valid blocks %d < required %d' % (len(valid), rule['required_blocks']))
    elif noise is None:
        verdict = 'UNDETERMINED'
        reasons.append('no repeated replays: replay noise unknown')
    else:
        ok_count = worse >= rule['min_blocks_worse']
        ok_size = diff_median > noise
        reasons.append('blocks worse %d / %d (need %d): %s' % (worse, len(valid), rule['min_blocks_worse'],
                                                             'ok' if ok_count else 'fail'))
        reasons.append('median diff %.4g vs replay noise %.4g: %s' % (diff_median, noise,
                                                                     'ok' if ok_size else 'fail'))
        verdict = 'GO' if ok_count and ok_size else 'NO-GO'
    return dict(verdict=verdict, reasons=reasons, blocks=detail, valid_blocks=len(valid),
                blocks_worse=worse, diff_median=diff_median, replay_noise=noise)
