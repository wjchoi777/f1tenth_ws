# -*- coding: utf-8 -*-
"""/scan_raw 좌·우 벽 직선 맞춤으로 차의 복도 측면 오프셋을 구한다(분석 전용, rospy 미사용).

GT가 없어서 AMCL 좌우 추정을 비교할 대용 기준으로 쓴다(docs/experiment_design.md 6.4절).
masking은 /scan_loc에만 들어가므로 /scan_raw는 열화 레벨과 무관하다. 다만 같은 라이다라서
잡음과 반사는 AMCL과 공유한다. 완전히 독립적인 참값이 아니라는 한계를 결과에 같이 적는다.
이 값은 제어 로직에 넣지 않는다.
"""
from __future__ import division

import math


def window_points(ranges, angle_min, angle_increment, range_min, range_max, lo, hi):
    """laser frame 각도 [lo, hi] 안의 유효 빔을 (x, y) 점으로. inf/nan/범위 밖 값은 버린다."""
    pts = []
    for i, r in enumerate(ranges):
        a = angle_min + i * angle_increment
        if not lo <= a <= hi:
            continue
        if math.isnan(r) or math.isinf(r) or r < range_min or r > range_max:
            continue
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def to_base(points, laser_pose):
    """laser frame 점을 base_link(뒷바퀴 축 중심)로 옮긴다. 오프셋을 빼먹으면 측면 오프셋에 yaw × 0.24m가 섞인다."""
    lx, ly, lyaw = laser_pose
    c, s = math.cos(lyaw), math.sin(lyaw)
    return [(lx + c * x - s * y, ly + s * x + c * y) for x, y in points]


def fit_line(points):
    """전체 최소제곱(주성분) 직선: (중심점, 단위 방향). 방향은 +x 쪽으로 맞춘다."""
    n = len(points)
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    sxx = sum((p[0] - mx) ** 2 for p in points)
    syy = sum((p[1] - my) ** 2 for p in points)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in points)
    theta = 0.5 * math.atan2(2.0 * sxy, sxx - syy)
    d = (math.cos(theta), math.sin(theta))
    if d[0] < 0:
        d = (-d[0], -d[1])
    return (mx, my), d


def residual(point, center, direction):
    return (point[0] - center[0]) * direction[1] - (point[1] - center[1]) * direction[0]


def fit_wall(points, inlier_tol, iterations, min_points):
    """벽 직선을 강건하게 맞춘다. 개구부(벽 뒤 점)와 돌출물(벽 앞 점)은 잔차가 커서 빠진다.

    초기값은 '차와 거의 평행한 벽'(y = 중앙값)이다. 차가 복도와 거의 나란히 달리는 trial에서만 쓰기 때문이며,
    처음부터 전체 점으로 맞추면 큰 개구부가 초기 직선을 끌어당긴다.
    """
    if len(points) < min_points:
        return None
    ys = sorted(p[1] for p in points)
    center, direction = (0.0, ys[len(ys) // 2]), (1.0, 0.0)
    inliers = points
    for _ in range(iterations):
        inliers = [p for p in points if abs(residual(p, center, direction)) <= inlier_tol]
        if len(inliers) < min_points:
            return None
        center, direction = fit_line(inliers)
    rms = math.sqrt(sum(residual(p, center, direction) ** 2 for p in inliers) / len(inliers))
    # 원점(base_link)에서 직선까지 수직 거리
    dist = abs(center[0] * direction[1] - center[1] * direction[0])
    return dict(distance=dist, angle=math.atan2(direction[1], direction[0]), inliers=len(inliers),
                points=len(points), rms=rms)


def excluded(point_station, wall, features):
    """문·개구부·돌출물 위치(station 구간, 벽 쪽)에 걸린 점인지. features는 [{'side', 'station': [a, b]}]."""
    for f in features:
        if f['side'] == wall and f['station'][0] <= point_station <= f['station'][1]:
            return True
    return False


def wall_offset(scan, laser_pose, cfg, station=None, features=()):
    """scan 하나에서 측면 오프셋. 왼쪽 +(진행 방향 왼쪽으로 치우침). 실패하면 None과 이유.

    scan: dict(ranges, angle_min, angle_increment, range_min, range_max)
    station: 이 scan 시각의 주행 거리 s. 있으면 features 구간의 점을 맞춤에서 뺀다.
    """
    lo, hi = cfg['window']
    out = {}
    for side, (a, b) in (('left', (lo, hi)), ('right', (-hi, -lo))):
        pts = window_points(scan['ranges'], scan['angle_min'], scan['angle_increment'],
                            scan['range_min'], min(scan['range_max'], cfg['max_range']), a, b)
        pts = to_base(pts, laser_pose)
        if station is not None and features:
            # 점의 station ≈ 차의 s + 차 기준 앞쪽 거리. 차가 복도와 나란하다는 가정의 근사다.
            pts = [p for p in pts if not excluded(station + p[0], side, features)]
        fit = fit_wall(pts, cfg['inlier_tol'], cfg['iterations'], cfg['min_points'])
        if fit is None:
            return None, 'fit_failed_' + side
        out[side] = fit
    width = out['left']['distance'] + out['right']['distance']
    if abs(width - cfg['expected_width']) > cfg['width_tol']:
        return None, 'width_mismatch'
    # 두 벽이 평행하지 않으면 한쪽이 다른 물체에 맞춰진 것이다.
    if abs(out['left']['angle'] - out['right']['angle']) > cfg['max_parallel_error']:
        return None, 'not_parallel'
    return dict(offset=(out['right']['distance'] - out['left']['distance']) / 2.0,
                # 벽 방향이 base_link에서 +각이면 차가 복도 축보다 오른쪽(-)으로 돌아 있다.
                yaw=-(out['left']['angle'] + out['right']['angle']) / 2.0,
                width=width, left=out['left'], right=out['right']), None


def feature_stations(features_map, start_pose, heading):
    """config의 맵 x 구간(맵 y가 큰 벽/작은 벽)을 trial station 구간(진행 방향 왼쪽/오른쪽)으로 바꾼다.

    맵 x는 매핑 결과로 고정이지만 출발점은 실측 후 바뀔 수 있어서, 특징 위치는 맵 좌표로 적고 여기서 변환한다.
    복도가 맵 x축과 거의 나란하다고 본다(course.yaml corridor.heading이 0 또는 pi 근처).
    """
    c = math.cos(heading)
    if abs(c) < 0.9:
        raise ValueError('corridor must be roughly aligned with the map x axis')
    # 진행 방향 왼쪽 법선 (-sin h, cos h)의 y 부호가 +면 맵 y가 큰 벽이 왼쪽이다.
    y_plus_is_left = c > 0
    out = []
    for f in features_map:
        s = sorted(((x - start_pose[0]) / c) for x in f['x'])
        if f['wall'] == 'y_plus':
            side = 'left' if y_plus_is_left else 'right'
        elif f['wall'] == 'y_minus':
            side = 'right' if y_plus_is_left else 'left'
        else:
            raise ValueError('feature wall must be y_plus or y_minus')
        out.append(dict(side=side, station=[s[0], s[1]], name=f.get('name', '')))
    return out
