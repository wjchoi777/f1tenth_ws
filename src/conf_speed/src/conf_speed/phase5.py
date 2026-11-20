# -*- coding: utf-8 -*-
"""Phase 5 GO/NO-GO 계산(docs/experiment_design.md 7절, 팀 공지 2026-11-19). rospy를 쓰지 않는다.

판정 규칙과 숫자는 config/phase5_criteria.yaml에 두고, 분석 전에 Git 태그로 동결한다. 이 모듈은 계산만 한다.
블록 = 기본 bag 하나. 같은 bag을 L0와 L2로 여러 번 재생하고, 재생마다 열화 구간 Quality 평균을 하나 얻는다.
블록 값 = 같은 블록·같은 레벨 재생 값들의 평균(재생 반복은 AMCL 난수 변동을 줄이려는 것이지 표본이 아니다).
"""
from __future__ import division

import math


def mean(values):
    return sum(values) / len(values) if values else None


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def walsh_averages(diffs):
    """모든 i <= j 쌍의 (d_i + d_j) / 2. Hodges-Lehmann 추정과 CI의 재료다."""
    n = len(diffs)
    return sorted((diffs[i] + diffs[j]) / 2.0 for i in range(n) for j in range(i, n))


def hodges_lehmann(diffs):
    """한 표본 Hodges-Lehmann 위치 추정 = Walsh 평균의 중앙값. 블록 수가 적어도 이상치에 덜 흔들린다."""
    return median(walsh_averages(diffs)) if diffs else None


def signed_rank_cdf(n):
    """Wilcoxon 부호 순위 통계량 T+의 정확 분포 누적확률 [P(T+ <= t)], t = 0..n(n+1)/2. 동순위 없음 가정."""
    m = n * (n + 1) // 2
    counts = [1] + [0] * m
    for k in range(1, n + 1):
        for t in range(m, k - 1, -1):
            counts[t] += counts[t - k]
    total = 2.0 ** n
    cdf, acc = [], 0
    for c in counts:
        acc += c
        cdf.append(acc / total)
    return cdf


def hl_confidence_interval(diffs, level):
    """Wilcoxon 부호 순위 검정을 뒤집은 정확 CI(Walsh 평균의 순서 통계량).

    표본이 작으면 정확히 level을 맞출 수 없어서, level 이상을 보장하는 가장 좁은 구간과 실제 신뢰수준을 같이 낸다.
    n=6이면 가능한 최소 양측 유의수준이 2/64라 95%를 요구하면 [최소, 최대] Walsh 평균, 실제 96.9%가 된다.
    level을 만족하는 구간이 없으면(n <= 5에서 95%) (None, None, None).
    """
    n = len(diffs)
    if n == 0:
        return None, None, None
    w = walsh_averages(diffs)
    m = len(w)
    cdf = signed_rank_cdf(n)
    alpha = 1.0 - level
    # P(T+ <= c) <= alpha/2인 가장 큰 c. 그러면 [W_(c+1), W_(m-c)]가 신뢰수준 1 - 2 P(T+ <= c)의 구간이다.
    c = None
    for t, p in enumerate(cdf):
        if p <= alpha / 2.0 + 1e-12:
            c = t
        else:
            break
    if c is None:
        return None, None, None
    return w[c], w[m - 1 - c], 1.0 - 2.0 * cdf[c]


def block_values(rows, level):
    """rows: [{'block', 'level', 'repeat', 'value'}] → {block: (평균, [반복값])}. 결측(None)은 빼고 센다."""
    out = {}
    for r in rows:
        if r['level'] != level or r['value'] is None:
            continue
        out.setdefault(r['block'], []).append(r['value'])
    return dict((b, (mean(v), v)) for b, v in out.items())


def compare_levels(rows, baseline, degraded, worse_when, ci_level):
    """블록별 차이(나빠지는 쪽 +)와 HL 추정·CI. worse_when: 'higher'(sigma) 또는 'lower'(confidence)."""
    if worse_when not in ('higher', 'lower'):
        raise ValueError('worse_when must be higher or lower')
    sign = 1.0 if worse_when == 'higher' else -1.0
    base = block_values(rows, baseline)
    deg = block_values(rows, degraded)
    blocks = []
    for b in sorted(set(base) | set(deg)):
        item = dict(block=b, baseline=base.get(b, (None, []))[0], baseline_values=base.get(b, (None, []))[1],
                    degraded=deg.get(b, (None, []))[0], degraded_values=deg.get(b, (None, []))[1])
        if item['baseline'] is None or item['degraded'] is None:
            item['diff'] = None
        else:
            item['diff'] = sign * (item['degraded'] - item['baseline'])
        blocks.append(item)
    diffs = [b['diff'] for b in blocks if b['diff'] is not None]
    lo, hi, achieved = hl_confidence_interval(diffs, ci_level)
    # 재생 반복 변동: 같은 블록·같은 레벨 재생값의 최대-최소. 판정에는 쓰지 않고 해석용으로 보인다.
    spreads = [max(v) - min(v) for d in (base, deg) for unused, v in d.values() if len(v) >= 2]
    return dict(blocks=blocks, n=len(diffs), worse=sum(1 for d in diffs if d > 0),
                hl=hodges_lehmann(diffs), ci_low=lo, ci_high=hi, ci_level=achieved,
                replay_spread=median(spreads))


def evaluate(primary_rows, range_rows, crit):
    """crit: phase5_criteria.yaml 내용. 반환: verdict(GO/NO-GO/UNDETERMINED), 조건별 결과, 근거.

    GO = 판정 가능한 블록이 required_blocks 이상이고, 다음을 모두 만족:
      1) 방향 일치: L2가 L0보다 나빠진 블록 수 >= min_blocks_same_direction
      2) primary 블록별 차이의 HL CI 하한 > 0 (0을 제외)
      3) dynamic range: range 지표 블록별 차이의 HL 추정 >= min_value
    """
    p = crit['primary']
    res = compare_levels(primary_rows, crit['baseline_level'], crit['degraded_level'], p['worse_when'],
                         crit['ci_level'])
    dr = crit['dynamic_range']
    rng = compare_levels(range_rows, crit['baseline_level'], crit['degraded_level'], dr['worse_when'],
                         crit['ci_level'])
    checks, reasons = {}, []
    undetermined = False
    if res['n'] < crit['required_blocks']:
        undetermined = True
        reasons.append('usable blocks %d < required %d' % (res['n'], crit['required_blocks']))
    checks['direction'] = res['worse'] >= crit['min_blocks_same_direction']
    reasons.append('direction: %d / %d blocks worse (need %d)' % (res['worse'], res['n'],
                                                                  crit['min_blocks_same_direction']))
    if res['ci_low'] is None:
        checks['ci_excludes_zero'] = None
        undetermined = True
        reasons.append('HL CI: not available at level %.3f with %d blocks' % (crit['ci_level'], res['n']))
    else:
        checks['ci_excludes_zero'] = res['ci_low'] > 0
        reasons.append('HL %.4g, CI [%.4g, %.4g] (achieved %.1f%%)' % (res['hl'], res['ci_low'], res['ci_high'],
                                                                        100 * res['ci_level']))
    if dr.get('min_value') is None:
        checks['dynamic_range'] = None
        undetermined = True
        reasons.append('dynamic range: min_value not set in criteria')
    elif rng['hl'] is None:
        checks['dynamic_range'] = None
        undetermined = True
        reasons.append('dynamic range: no usable blocks')
    else:
        checks['dynamic_range'] = rng['hl'] >= dr['min_value']
        reasons.append('dynamic range (%s): HL %.4g (need >= %.4g)' % (dr['metric'], rng['hl'], dr['min_value']))
    if undetermined:
        verdict = 'UNDETERMINED'
    else:
        verdict = 'GO' if all(checks.values()) else 'NO-GO'
    return dict(verdict=verdict, checks=checks, reasons=reasons, primary=res, dynamic_range=rng)
