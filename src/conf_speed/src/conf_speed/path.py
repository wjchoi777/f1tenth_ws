# -*- coding: utf-8 -*-
"""닫힌 기준 경로. 제어기(AMCL pose), 구간 트리거(GT), 분석 도구가 같은 s 정의를 쓰게 한다."""
from __future__ import division

import csv
import math


def wrap_angle(a):
    return math.atan2(math.sin(a), math.cos(a))


class LoopPath(object):
    def __init__(self, xs, ys):
        if len(xs) < 3 or len(xs) != len(ys):
            raise ValueError('Path needs at least 3 points')
        self.xs = list(xs)
        self.ys = list(ys)
        self.n = len(xs)
        # 마지막 점에서 첫 점으로 닫는 구간까지 포함해 누적 거리를 만든다.
        self.s = [0.0]
        for i in range(1, self.n):
            self.s.append(self.s[-1] + math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1]))
        self.length = self.s[-1] + math.hypot(xs[0] - xs[-1], ys[0] - ys[-1])

    @classmethod
    def load_csv(cls, filename):
        xs, ys = [], []
        with open(filename) as stream:
            for row in csv.reader(stream):
                if not row or row[0].startswith('#') or row[0] == 'x':
                    continue
                xs.append(float(row[0]))
                ys.append(float(row[1]))
        return cls(xs, ys)

    def nearest(self, x, y, hint=None, window=None):
        # 1000Hz GT 입력에서도 가볍도록 hint 주변만 찾을 수 있게 한다. 처음에는 전체를 찾는다.
        if hint is None or window is None:
            candidates = range(self.n)
        else:
            candidates = [(hint + k) % self.n for k in range(-window, window + 1)]
        best, best_d = None, None
        for i in candidates:
            d = (self.xs[i] - x) ** 2 + (self.ys[i] - y) ** 2
            if best_d is None or d < best_d:
                best, best_d = i, d
        return best

    def heading(self, i):
        j = (i + 1) % self.n
        return math.atan2(self.ys[j] - self.ys[i], self.xs[j] - self.xs[i])

    def cross_track(self, x, y, i):
        # 경로 진행 방향 왼쪽이 양수다.
        h = self.heading(i)
        return -math.sin(h) * (x - self.xs[i]) + math.cos(h) * (y - self.ys[i])

    def progress(self, x, y, i):
        # 가장 가까운 점의 s에 진행 방향 성분을 더해 점 간격(약 0.1m)보다 촘촘한 s를 얻는다.
        h = self.heading(i)
        along = math.cos(h) * (x - self.xs[i]) + math.sin(h) * (y - self.ys[i])
        return (self.s[i] + along) % self.length

    def point_at(self, s):
        s = s % self.length
        # 이진 탐색으로 s를 포함하는 구간을 찾는다.
        lo, hi = 0, self.n - 1
        if s >= self.s[-1]:
            i, j, seg_start, seg_len = self.n - 1, 0, self.s[-1], self.length - self.s[-1]
        else:
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if self.s[mid] <= s:
                    lo = mid
                else:
                    hi = mid
            i, j, seg_start, seg_len = lo, hi, self.s[lo], self.s[hi] - self.s[lo]
        t = 0.0 if seg_len <= 0 else (s - seg_start) / seg_len
        return (self.xs[i] + t * (self.xs[j] - self.xs[i]),
                self.ys[i] + t * (self.ys[j] - self.ys[i]))


def in_segment(s, start, end, length):
    # end < start이면 경로 시작점(s=0)을 넘어가는 구간으로 본다.
    s = s % length
    if start <= end:
        return start <= s <= end
    return s >= start or s <= end


class LapCounter(object):
    """s가 끝에서 처음으로 넘어갈 때 lap을 센다. 역주행으로 되돌아가면 뺀다."""

    def __init__(self, length):
        self.length = length
        self.last = None
        self.laps = 0

    def update(self, s):
        if self.last is not None:
            delta = s - self.last
            if delta < -self.length / 2.0:
                self.laps += 1
            elif delta > self.length / 2.0:
                self.laps -= 1
        self.last = s
        return self.laps


def pure_pursuit(path, x, y, yaw, index, lookahead, wheelbase):
    """rear axle(base_link) 기준 pure pursuit. 반환값은 클리핑 전 조향각이다."""
    target_s = path.progress(x, y, index) + lookahead
    tx, ty = path.point_at(target_s)
    dx, dy = tx - x, ty - y
    # 목표점을 차량 좌표계로 옮겨 좌우 오프셋으로 곡률을 계산한다.
    local_y = -math.sin(yaw) * dx + math.cos(yaw) * dy
    dist2 = dx * dx + dy * dy
    if dist2 < 1e-9:
        return 0.0, (tx, ty)
    curvature = 2.0 * local_y / dist2
    return math.atan(wheelbase * curvature), (tx, ty)
