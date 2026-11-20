# -*- coding: utf-8 -*-
"""AMCL에서 Quality 후보 신호를 뽑는 순수 함수. rospy를 쓰지 않아 노드, 분석 도구, 테스트가 같이 쓴다.

Quality는 Confidence로 바꾸기 전의 원래 신호다. 어떤 후보를 Phase 5 primary로 쓸지는
결과를 보기 전에 config/phase5_criteria.yaml에서 정한다. 여기서는 후보를 빠짐없이 같은 방식으로 계산만 한다.

복도 좌표계: 진행 방향(along)과 그 왼쪽(cross, +). 직선 복도에서 AMCL은 좌우는 잘 맞히고
앞뒤를 잘 틀리므로, 공분산을 x/y가 아니라 복도 축으로 나눠 봐야 열화가 어느 쪽으로 퍼지는지 보인다.
"""
from __future__ import division

import math


def axis_vectors(heading):
    """진행 방향 단위벡터와 그 왼쪽 단위벡터."""
    c, s = math.cos(heading), math.sin(heading)
    return (c, s), (-s, c)


def project_covariance(cov, heading):
    """AMCL 6x6 공분산(행 우선 36개)의 위치 2x2 블록을 복도 축으로 돌려 (along std, cross std)를 낸다."""
    a, b, c = cov[0], cov[1], cov[7]
    (ux, uy), (vx, vy) = axis_vectors(heading)
    var_along = ux * ux * a + 2.0 * ux * uy * b + uy * uy * c
    var_cross = vx * vx * a + 2.0 * vx * vy * b + vy * vy * c
    return math.sqrt(max(var_along, 0.0)), math.sqrt(max(var_cross, 0.0))


def particle_spread(xs, ys, yaws, heading):
    """파티클 분포의 복도 축 표준편차와 yaw 원형 표준편차. /particlecloud는 가중치가 없어 균등 가중으로 본다.

    리샘플 직후 분포라 공분산과 거의 같은 정보지만, AMCL이 공분산을 내는 시점(갱신 때)과
    파티클 발행 시점이 달라서 독립된 후보로 같이 기록한다.
    """
    n = len(xs)
    if n == 0:
        return dict(count=0, along=float('nan'), cross=float('nan'), yaw=float('nan'))
    (ux, uy), (vx, vy) = axis_vectors(heading)
    mx, my = sum(xs) / n, sum(ys) / n
    along = [(x - mx) * ux + (y - my) * uy for x, y in zip(xs, ys)]
    cross = [(x - mx) * vx + (y - my) * vy for x, y in zip(xs, ys)]
    sa = math.sqrt(sum(v * v for v in along) / n)
    sc = math.sqrt(sum(v * v for v in cross) / n)
    # yaw는 ±pi 경계에서 산술 평균이 틀리므로 원형 통계(평균 합성 벡터 길이 R)로 계산한다.
    cs = sum(math.cos(t) for t in yaws) / n
    sn = sum(math.sin(t) for t in yaws) / n
    r = min(math.hypot(cs, sn), 1.0)
    syaw = math.sqrt(-2.0 * math.log(r)) if r > 0 else float('inf')
    return dict(count=n, along=sa, cross=sc, yaw=syaw)


def corridor_lateral(x, y, corridor):
    """맵 좌표 (x, y)가 복도 중심선에서 진행 방향 왼쪽으로 얼마나 떨어졌는지(m, 왼쪽 +).

    중심선은 course.yaml의 y = slope * x + intercept(두 벽 직선 맞춤의 가운데)다.
    벽 맞춤 측면 오프셋과 같은 기준(두 벽의 가운데)이라 둘을 바로 뺄 수 있다.
    """
    slope, intercept = corridor['slope'], corridor['intercept']
    # 중심선 위 한 점과 중심선 방향. 방향의 부호는 진행 방향(heading)에 맞춘다.
    norm = math.hypot(1.0, slope)
    dx, dy = 1.0 / norm, slope / norm
    hx, hy = math.cos(corridor['heading']), math.sin(corridor['heading'])
    if dx * hx + dy * hy < 0:
        dx, dy = -dx, -dy
    px, py = x, y - intercept
    # 왼쪽 법선 (-dy, dx)으로의 투영
    return -dy * px + dx * py


def corridor_station(x, y, start_pose, heading):
    """출발점에서 진행 방향 축으로 잰 거리. 분석 표시용이며 구간 판정에는 쓰지 않는다(판정은 주행 거리)."""
    (ux, uy), _ = axis_vectors(heading)
    return (x - start_pose[0]) * ux + (y - start_pose[1]) * uy
