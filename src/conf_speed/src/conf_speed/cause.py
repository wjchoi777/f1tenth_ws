# -*- coding: utf-8 -*-
"""Phase 5 NO-GO 원인 분석의 순수 계산(rospy 미사용). 판정 기준은 config/cause_analysis.yaml에 둔다.

AMCL 공분산이 열화 구간에서 작아진 것이 과신인지 보려면 "실제 오차"가 필요하다. GT가 없으므로
masking과 무관한 /scan_raw로 기준을 만든다. 좌우·방향은 양쪽 벽 직선 맞춤(lateral.py), 앞뒤는
열화 구간 양쪽 기둥을 닻으로 삼은 주행 거리다. 둘 다 AMCL과 같은 센서·같은 맵을 쓰므로 GT가 아니다.
"""
from __future__ import division

import math


def wall_distance(ranges, angle_min, angle_increment, half_window, range_min, range_max, min_beams):
    """오른쪽(북쪽) 벽까지 수직 거리 중앙값. 기둥을 지나면 돌출 깊이만큼 줄어든다.

    tools/pillar_gain.py의 wall_profile과 같은 계산이다. numpy 없이 다시 쓴 것은 단위 테스트가
    순수 파이썬으로 돌게 하려는 것이다.
    """
    vals = []
    lo = -math.pi / 2.0 - half_window
    hi = -math.pi / 2.0 + half_window
    for i, r in enumerate(ranges):
        a = angle_min + i * angle_increment
        if not lo < a < hi:
            continue
        if r is None or math.isnan(r) or math.isinf(r) or r <= range_min or r >= range_max:
            continue
        vals.append(-r * math.sin(a))
    if len(vals) < min_beams:
        return None
    vals.sort()
    n = len(vals)
    return vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2.0


def pillar_dips(stations, distances, drop, min_width):
    """벽 거리가 기준선보다 drop 이상 줄어든 구간들. 각 구간의 중앙 station이 기둥 통과 시점이다.

    기준선은 유효한 벽 거리의 중앙값(= 평평한 벽)이다. 창이 좌우 대칭이고 기둥 길이가 창보다 길면
    dip 중앙은 "라이다가 기둥 중심과 나란한 순간"이 된다.
    """
    pairs = [(s, d) for s, d in zip(stations, distances) if d is not None]
    if len(pairs) < 20:
        return [], None
    vals = sorted(p[1] for p in pairs)
    base = vals[len(vals) // 2]
    out = []
    i = 0
    while i < len(pairs):
        if pairs[i][1] >= base - drop:
            i += 1
            continue
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][1] < base - drop:
            j += 1
        width = pairs[j][0] - pairs[i][0]
        if width >= min_width:
            depth = base - min(p[1] for p in pairs[i:j + 1])
            out.append(dict(s_mid=0.5 * (pairs[i][0] + pairs[j][0]), s_in=pairs[i][0], s_out=pairs[j][0],
                            width=width, depth=depth))
        i = j + 1
    return out, base


def pillar_center(pillar):
    return 0.5 * (pillar['x'][0] + pillar['x'][1])


def match_dips(dips, pillars, start_x, laser_x, tol):
    """검출된 dip을 기둥에 짝짓는다. 기하 모델이 예상한 station과의 차가 tol 안이어야 한다.

    예상 station = (기둥 중심 x - laser_x) - start_x. bag의 /trial/distance가 쓰는 station 기준
    (course.yaml start_pose x = start_x)과 같다. 짝이 여러 개면 가장 가까운 dip 하나만 쓴다.
    """
    out = {}
    for p in pillars:
        expect = (pillar_center(p) - laser_x) - start_x
        best = None
        for d in dips:
            err = d['s_mid'] - expect
            if abs(err) <= tol and (best is None or abs(err) < abs(best['station_error'])):
                best = dict(d, name=p['name'], expected_station=expect, station_error=err,
                            center_x=pillar_center(p))
        if best is not None:
            out[p['name']] = best
    return out


class AlongReference(object):
    """기둥 닻 + 주행 거리로 만든 앞뒤 기준. x_ref(s) = mean_k[(center_k - laser_x) + (s - s_k)].

    닻이 2개면 두 track의 평균을 쓰고, 둘의 차(anchor_disagreement)를 기준 정확도로 본다.
    경험적 편향 보정은 하지 않는다(docs/phase5_cause_analysis.md 0.3절).
    """

    def __init__(self, anchors, laser_x):
        if not anchors:
            raise ValueError('need at least one pillar anchor')
        self.anchors = anchors
        self.laser_x = laser_x
        self.offsets = [(a['center_x'] - laser_x) - a['s_mid'] for a in anchors]

    def at(self, s):
        return sum(o + s for o in self.offsets) / len(self.offsets)

    def anchor_disagreement(self):
        """같은 s에서 닻별 기준값의 최대 차(m). s에 무관한 상수다."""
        return max(self.offsets) - min(self.offsets)

    def common_bias(self):
        """닻별 (검출 station - 기하 모델 예상 station)의 평균(m). 공통 편향 크기를 보여 준다."""
        errs = [a['station_error'] for a in self.anchors]
        return sum(errs) / len(errs)


def wrap_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


def mean(values):
    return sum(values) / len(values) if values else None


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def block_mean(run_values):
    """{block: {level: [재생값]}} → {block: {level: 평균}}. 결측 레벨은 빼고 둔다."""
    out = {}
    for block, by_level in run_values.items():
        out[block] = dict((lv, mean([v for v in vals if v is not None]))
                          for lv, vals in by_level.items()
                          if [v for v in vals if v is not None])
    return out


def overconfidence_verdict(abs_err, sigma, norm, baseline, degraded, cfg):
    """0.2절 조건 2개를 그대로 계산한다. abs_err/sigma/norm은 {block: {level: 블록값}}.

    조건 1) |e|가 커지고 동시에 sigma가 작아진 블록 수 >= min_blocks_both
    조건 2) norm의 블록 중앙값이 L2에서 L0의 norm_ratio배 이상
    """
    blocks = sorted(set(abs_err) & set(sigma) & set(norm))
    rows = []
    for b in blocks:
        if baseline not in abs_err[b] or degraded not in abs_err[b]:
            continue
        if baseline not in sigma[b] or degraded not in sigma[b]:
            continue
        err_up = abs_err[b][degraded] > abs_err[b][baseline]
        sigma_down = sigma[b][degraded] < sigma[b][baseline]
        rows.append(dict(block=b, abs_err_base=abs_err[b][baseline], abs_err_deg=abs_err[b][degraded],
                         sigma_base=sigma[b][baseline], sigma_deg=sigma[b][degraded],
                         err_up=err_up, sigma_down=sigma_down, both=err_up and sigma_down))
    both = sum(1 for r in rows if r['both'])
    base_norm = [norm[b][baseline] for b in blocks if baseline in norm[b]]
    deg_norm = [norm[b][degraded] for b in blocks if degraded in norm[b]]
    med_base, med_deg = median(base_norm), median(deg_norm)
    ratio = med_deg / med_base if med_base else None
    cond1 = both >= cfg['min_blocks_both']
    cond2 = ratio is not None and ratio >= cfg['norm_ratio']
    usable = len(rows)
    if usable < cfg['required_blocks']:
        verdict = 'UNDETERMINED'
    else:
        verdict = 'STRONG' if (cond1 and cond2) else 'WEAK_OR_NONE'
    return dict(verdict=verdict, blocks=rows, usable_blocks=usable, both_count=both,
                norm_median_baseline=med_base, norm_median_degraded=med_deg, norm_ratio=ratio,
                condition_1=cond1, condition_2=cond2)


def confidence_reach(d_sigma_cross, d_sigma_yaw, conf_cfg, cfg):
    """공분산 변화량이 Confidence와 목표 속도를 얼마나 움직이는지. v2를 하지 않은 근거의 숫자다.

    confidence.yaml의 매핑은 선형이라 점수 변화 = 공분산 변화 / (bad - good)이다. 동결 파일은 읽기만 한다.
    sigma_cross를 primary로 바꾼 v2를 가정하면 sigma_xy 자리에 sigma_cross가 들어가므로
    sigma_xy의 매핑 폭을 쓴다.
    """
    width_xy = conf_cfg['sigma_xy_bad'] - conf_cfg['sigma_xy_good']
    width_yaw = conf_cfg['sigma_yaw_bad'] - conf_cfg['sigma_yaw_good']
    span = cfg['v_max'] - cfg['v_min_motor']
    tol = cfg['speed_match_tolerance'] * cfg['v_max']
    out = []
    for name, value, width in (('sigma_cross -> score_xy', d_sigma_cross, width_xy),
                               ('sigma_yaw -> score_yaw', d_sigma_yaw, width_yaw)):
        if value is None:
            continue
        d_score = abs(value) / width
        out.append(dict(channel=name, d_sigma=value, mapping_width=width, d_score=d_score,
                        d_speed=d_score * span, speed_span=span, speed_tolerance=tol,
                        speed_above_tolerance=d_score * span >= tol))
    return out


def feasibility_rows(sigma_yaw_by_level, sigma_cross_by_level, baseline, cfg):
    """예측 거리 L에서 sigma_yaw(와 그 변화량)가 만드는 횡방향 양을 좌우 여유와 비교한다.

    L = v_max * N * dt. 저속·짧은 예측이라 각도 불확실성이 횡방향으로 바뀌는 양이 작다는 것을 숫자로 본다.
    """
    length = cfg['v_max'] * cfg['mpc_horizon_n'] * cfg['mpc_dt']
    margin = cfg['lateral_margin']
    margin_geom = cfg['lateral_margin_geom']
    rows = []
    base_yaw = sigma_yaw_by_level.get(baseline)
    base_cross = sigma_cross_by_level.get(baseline)
    for level in sorted(sigma_yaw_by_level):
        sy = sigma_yaw_by_level[level]
        sc = sigma_cross_by_level.get(level)
        d_yaw = None if base_yaw is None else sy - base_yaw
        d_cross = None if (base_cross is None or sc is None) else sc - base_cross
        row = dict(level=level, horizon_m=length, sigma_yaw=sy, sigma_cross=sc,
                   d_sigma_yaw=d_yaw, d_sigma_cross=d_cross,
                   lat_from_sigma_yaw=length * math.tan(sy),
                   lat_from_d_sigma_yaw=None if d_yaw is None else length * math.tan(d_yaw))
        for key, value in (('lat_from_sigma_yaw', row['lat_from_sigma_yaw']),
                           ('lat_from_d_sigma_yaw', row['lat_from_d_sigma_yaw']),
                           ('sigma_cross', sc), ('d_sigma_cross', d_cross)):
            row[key + '_frac_margin'] = None if value is None else abs(value) / margin
            row[key + '_frac_margin_geom'] = None if value is None else abs(value) / margin_geom
        rows.append(row)
    return dict(horizon_m=length, lateral_margin=margin, lateral_margin_geom=margin_geom, rows=rows)
