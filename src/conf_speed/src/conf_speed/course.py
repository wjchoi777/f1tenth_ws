# -*- coding: utf-8 -*-
"""복도 S자 코스(config/course.yaml)의 기준 경로, 박스 위치, 맵 처리. rospy를 쓰지 않는다.

좌표계: 출발점에서 진행 방향 축을 따라 잰 거리를 station, 진행 방향 왼쪽(+) 가로 거리를 lateral이라 한다.
config의 구간 경계와 박스 위치는 station이다. CSV의 s는 실제 경로 길이라서 S자 안에서는 station보다 조금 길다.
주행 거리(오도메트리)는 경로 길이를 재므로, 두 값의 차이를 출력해 경계 해석에 쓰게 한다.
"""
from __future__ import division

import math
import os

import numpy as np
import yaml


def load_yaml(path):
    with open(os.path.expanduser(path)) as f:
        return yaml.safe_load(f)


def resolve_zones(course):
    """zones_preset으로 고른 구간 배치. 박스를 쓰면(S자) chicane 구간이 있는 배치여야 한다."""
    name = course['zones_preset']
    presets = course['zone_presets']
    if name not in presets:
        raise ValueError('unknown zones_preset %s (choose from %s)' % (name, ', '.join(sorted(presets))))
    zones = presets[name]
    if active_boxes(course) and 'chicane' not in zones:
        raise ValueError('boxes.count > 0 needs a zone preset with a chicane zone (e.g. chicane_remapped)')
    return zones


def load_course(path, preset=None, box_count=None):
    """course.yaml을 읽고 고른 구간 배치를 course['zones']에 넣는다. 인자로 배치와 박스 수를 바꿔 볼 수 있다."""
    course = load_yaml(path)
    if preset is not None:
        course['zones_preset'] = preset
    if box_count is not None:
        course['boxes']['count'] = box_count
    course['zones'] = resolve_zones(course)
    return course


def curvature_limit(vehicle):
    # 자전거 모델: 조향 δ에서 곡률 = tan(δ) / wheelbase
    return math.tan(vehicle['max_steering']) / vehicle['wheelbase']


def active_boxes(course):
    """boxes.count개만 쓴다. 0이면 직선 코스, 2면 S자 코스다. 위치 초안은 items에 남겨 둔다."""
    count = int(course['boxes']['count'])
    items = course['boxes']['items']
    if not 0 <= count <= len(items):
        raise ValueError('boxes.count %d must be between 0 and len(items) %d' % (count, len(items)))
    return sorted(items[:count], key=lambda b: b['s'])


def layout_name(course):
    return 'chicane' if active_boxes(course) else 'straight'


def lateral_keypoints(course):
    """박스 반대쪽으로 비켜 가는 lateral 목표점 (station, lateral) 목록. 박스가 없으면 중심선 직선이다."""
    boxes = active_boxes(course)
    if not boxes:
        return [(0.0, 0.0), (float(course['zones']['stop'][1]), 0.0)]
    z = course['zones']['chicane']
    deg = course['zones']['degradation']
    if not deg[0] <= z[0] < z[1] <= deg[1]:
        raise ValueError('zones.chicane must lie inside zones.degradation')
    size = course['boxes']['size']
    cp = course['chicane_path']
    half = size['length'] / 2.0 + cp['hold_margin']
    keys = [(float(z[0]), 0.0)]
    for box in boxes:
        if box['lateral'] == 0:
            raise ValueError('box %s lateral must not be 0 (side is undefined)' % box['name'])
        target = -math.copysign(cp['path_offset'], box['lateral'])
        keys.append((box['s'] - half, target))
        keys.append((box['s'] + half, target))
    keys.append((float(z[1]), 0.0))
    for (s0, _), (s1, _) in zip(keys, keys[1:]):
        if not s1 > s0:
            raise ValueError('chicane keypoints overlap near station %.2f: widen box spacing or chicane zone' % s0)
    return keys


def lateral_at(keys, s):
    """코사인 보간: 양 끝에서 기울기 0이라 직선과 매끄럽게 이어진다. (lat, d lat/ds, d2 lat/ds2)"""
    if s <= keys[0][0] or s >= keys[-1][0]:
        return 0.0, 0.0, 0.0
    for (s0, a), (s1, b) in zip(keys, keys[1:]):
        if s0 <= s <= s1:
            L = s1 - s0
            t = (s - s0) / L
            d = b - a
            return (a + d * (1 - math.cos(math.pi * t)) / 2.0,
                    d * math.pi / (2.0 * L) * math.sin(math.pi * t),
                    d * math.pi ** 2 / (2.0 * L ** 2) * math.cos(math.pi * t))
    return 0.0, 0.0, 0.0


def transitions(keys):
    """lateral이 바뀌는 구간 (s0, s1, 변화량). 곡률 한계 위반 시 고칠 곳을 알려 주는 데 쓴다."""
    return [(s0, s1, b - a) for (s0, a), (s1, b) in zip(keys, keys[1:]) if abs(b - a) > 1e-9]


def peak_curvature(delta, length):
    # 코사인 전이의 최대 곡률(작은 기울기 근사): |Δ| π² / (2 L²)
    return abs(delta) * math.pi ** 2 / (2.0 * length ** 2)


def min_transition_length(delta, kmax):
    return math.sqrt(abs(delta) * math.pi ** 2 / (2.0 * kmax))


def to_world(start_pose, station, lateral):
    x0, y0, h = start_pose
    return (x0 + station * math.cos(h) - lateral * math.sin(h),
            y0 + station * math.sin(h) + lateral * math.cos(h))


def build_path(course):
    """출발점(station 0)부터 정지 구간 끝까지의 기준 경로. 각 점: x, y, yaw, s(경로 길이), curvature, station."""
    keys = lateral_keypoints(course)
    h = course['start_pose'][2]
    end = course['zones']['stop'][1]
    step = course['path']['spacing']
    n = int(round(end / step))
    pts = []
    s_len = 0.0
    prev = None
    for i in range(n + 1):
        st = min(i * step, end)
        lat, d1, d2 = lateral_at(keys, st)
        x, y = to_world(course['start_pose'], st, lat)
        if prev is not None:
            s_len += math.hypot(x - prev[0], y - prev[1])
        prev = (x, y)
        k = d2 / (1.0 + d1 * d1) ** 1.5
        pts.append(dict(x=x, y=y, yaw=math.atan2(math.sin(h + math.atan(d1)), math.cos(h + math.atan(d1))),
                        s=s_len, curvature=k, station=st, lateral=lat))
    return pts


def box_center(course, box):
    return to_world(course['start_pose'], box['s'], box['lateral'])


def box_corners(course, box):
    size = course['boxes']['size']
    hl, hw = size['length'] / 2.0, size['width'] / 2.0
    return [to_world(course['start_pose'], box['s'] + a, box['lateral'] + b)
            for a, b in ((hl, hw), (hl, -hw), (-hl, -hw), (-hl, hw))]


def distance_to_box(course, box, station, lateral):
    """경로 점과 박스(진행 방향 정렬 직사각형) 사이 거리. 박스 안이면 0."""
    size = course['boxes']['size']
    du = max(abs(station - box['s']) - size['length'] / 2.0, 0.0)
    dv = max(abs(lateral - box['lateral']) - size['width'] / 2.0, 0.0)
    return math.hypot(du, dv)


def box_clearances(course, pts):
    """박스마다 (차 폭 절반을 뺀 최소 여유, 그 지점 station). 차 길이 방향 모서리는 근사에서 뺐다."""
    half_w = course['vehicle']['width'] / 2.0
    out = {}
    for box in active_boxes(course):
        best = None
        for p in pts:
            d = distance_to_box(course, box, p['station'], p['lateral']) - half_w
            if best is None or d < best[0]:
                best = (d, p['station'])
        out[box['name']] = best
    return out


class GridMap(object):
    """map_server 형식(pgm + yaml) 맵. 회전 없는 origin만 지원한다(hector 저장 맵과 같음)."""

    def __init__(self, yaml_path):
        self.yaml_path = os.path.abspath(os.path.expanduser(yaml_path))
        self.meta = load_yaml(self.yaml_path)
        if abs(self.meta['origin'][2]) > 1e-9:
            raise ValueError('rotated map origin is not supported')
        image = os.path.join(os.path.dirname(self.yaml_path), self.meta['image'])
        with open(image, 'rb') as f:
            magic = f.readline().strip()
            if magic != b'P5':
                raise ValueError('only binary PGM (P5) is supported')
            line = f.readline()
            while line.startswith(b'#'):
                line = f.readline()
            self.width, self.height = [int(v) for v in line.split()]
            self.maxval = int(f.readline())
            self.pixels = np.frombuffer(f.read(), dtype=np.uint8).reshape(self.height, self.width).copy()
        self.res = float(self.meta['resolution'])
        self.ox, self.oy = float(self.meta['origin'][0]), float(self.meta['origin'][1])

    def occupancy(self):
        """map_server와 같은 규칙(negate 0): p = (255 - v) / 255, occupied > occ_thresh, free < free_thresh."""
        p = (255.0 - self.pixels.astype(float)) / 255.0
        occ = p > self.meta['occupied_thresh']
        free = p < self.meta['free_thresh']
        return occ, free

    def cell_centers(self, rows, cols):
        # pgm은 맨 윗줄이 y 최대다
        return (self.ox + (cols + 0.5) * self.res, self.oy + (self.height - 1 - rows + 0.5) * self.res)

    def unknown_mask(self, isolated_max_neighbors=-1):
        """미지 셀. isolated_max_neighbors >= 0이면 주변 8칸 중 미지 칸이 그 수 이하인 외딴 미지 셀은 뺀다.
        hector 맵에는 차가 지나간 선 위에 한 칸짜리 미지 점이 남는데, 실제 장애물이 아니라서 여유 검사에서 거른다.
        뭉쳐 있는 미지 영역(덜 그려진 곳)은 그대로 남긴다."""
        occ, free = self.occupancy()
        unknown = ~occ & ~free
        if isolated_max_neighbors < 0:
            return unknown
        pad = np.pad(unknown, 1, mode='constant').astype(np.int32)
        h, w = unknown.shape
        count = sum(pad[1 + dr:1 + dr + h, 1 + dc:1 + dc + w]
                    for dr in (-1, 0, 1) for dc in (-1, 0, 1) if dr or dc)
        return unknown & (count > isolated_max_neighbors)

    def obstacle_points(self, unknown_is_obstacle, isolated_max_neighbors=-1):
        occ, free = self.occupancy()
        mask = (occ | self.unknown_mask(isolated_max_neighbors)) if unknown_is_obstacle else occ
        rows, cols = np.nonzero(mask)
        x, y = self.cell_centers(rows, cols)
        return np.c_[x, y]

    def clearances(self, xy, unknown_is_obstacle, window=3.0, isolated_max_neighbors=-1):
        obs = self.obstacle_points(unknown_is_obstacle, isolated_max_neighbors)
        out = []
        for x, y in xy:
            m = (np.abs(obs[:, 0] - x) < window) & (np.abs(obs[:, 1] - y) < window)
            out.append(float(np.min(np.hypot(obs[m, 0] - x, obs[m, 1] - y))) if m.any() else window)
        return out
