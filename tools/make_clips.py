#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""발표용 짧은 클립을 만든다 (각 20초 이내, 페차쿠차 한 장 분량).

    python3 tools/make_clips.py              # 두 클립 모두
    python3 tools/make_clips.py mask         # 라이다 가리기 비교만
    python3 tools/make_clips.py plan         # MPC 1초 계획만

결과: docs/final/clips/clip_lidar_mask.gif, docs/final/clips/clip_mpc_plan.gif
ffmpeg가 있으면 같은 이름의 .mp4도 만든다. 없으면 gif만 만들고 설치 명령을 알려준다.

이 저장소는 Python 2 실차 코드가 기준이지만 이 스크립트는 그림 생성용이라 호스트 Python 3에서
돌린다(docs/final/figures/make_figures.py와 같은 취급이다).

정직성: clip_lidar_mask는 코스 기하로 그린 **설명용 애니메이션**이고 녹화된 스캔이 아니다.
clip_mpc_plan의 차량 상태와 조향 명령은 실제 주행 로그(bags/20261123/mpc_debug_202.csv)에서
읽지만, 예측 궤적 자체는 bag에 남지 않아 같은 자전거 모델로 다시 적분해 그린다.
두 사실 모두 클립 안에 자막으로 적는다.
"""
import os
import shutil
import subprocess
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
OUT = os.path.join(REPO, 'docs', 'final', 'clips')

FPS = 10
SECONDS = 19.0                      # 20초 제한 안쪽으로 둔다
FRAMES = int(FPS * SECONDS)

INK = '#15202b'
MUTED = '#5b6b7a'
BLUE = '#1f6feb'
RED = '#c0392b'
GREEN = '#1e7a46'
ORANGE = '#c05621'
WALL = '#b7c2cc'

HALF_WIDTH = 2.875 / 2.0            # config/course.yaml corridor.width
DEG_START, DEG_END = 7.87, 14.07    # config/course.yaml zone_presets.straight_remapped

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 13,
                     'figure.facecolor': 'white', 'savefig.facecolor': 'white'})


def write(anim, name):
    gif = os.path.join(OUT, name + '.gif')
    anim.save(gif, writer=PillowWriter(fps=FPS), dpi=80)
    print('wrote %s (%.1f s)' % (os.path.relpath(gif, REPO), FRAMES / float(FPS)))
    if shutil.which('ffmpeg'):
        mp4 = os.path.join(OUT, name + '.mp4')
        subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-i', gif,
                               '-movflags', 'faststart', '-pix_fmt', 'yuv420p',
                               '-vf', 'scale=trunc(iw/2)*2:trunc(ih/2)*2', mp4])
        print('wrote %s' % os.path.relpath(mp4, REPO))
    else:
        print('  ffmpeg 없음 -> gif만 만들었다. mp4가 필요하면: '
              'sudo apt-get install -y ffmpeg')


def corridor(ax, x0, x1):
    for y in (-HALF_WIDTH, HALF_WIDTH):
        ax.plot([x0, x1], [y, y], color=WALL, linewidth=7, solid_capstyle='butt',
                zorder=1)
    ax.add_patch(Rectangle((DEG_START, -HALF_WIDTH), DEG_END - DEG_START, 2 * HALF_WIDTH,
                           color='#ffe2bf', zorder=0))
    ax.text((DEG_START + DEG_END) / 2.0, -HALF_WIDTH + 0.08, 'blinded stretch',
            ha='center', fontsize=11, color=ORANGE, zorder=2)


def pillars():
    """config/course.yaml 주석의 북쪽 기둥(벽에서 0.4 m 돌출), station = 맵 x + 1.77."""
    return [(3.73 + 1.77, 4.63 + 1.77), (12.78 + 1.77, 13.68 + 1.77)]


def ray_hit(x, y, ang):
    """복도 벽과 기둥에 부딪히는 거리. 설명용이라 가장 단순한 기하만 쓴다."""
    best = 8.0
    dx, dy = np.cos(ang), np.sin(ang)
    for wall in (-HALF_WIDTH, HALF_WIDTH):
        if abs(dy) > 1e-6:
            t = (wall - y) / dy
            if 0 < t < best:
                best = t
    for a, b in pillars():
        if abs(dx) > 1e-6:
            for face in (a, b):
                t = (face - x) / dx
                if 0 < t < best:
                    yy = y + t * dy
                    if HALF_WIDTH - 0.4 <= yy <= HALF_WIDTH:
                        best = t
        if abs(dy) > 1e-6:
            t = (HALF_WIDTH - 0.4 - y) / dy
            if 0 < t < best and a <= x + t * dx <= b:
                best = t
    return best


# ------------------------------------------------------- clip 1: lidar blinding
def clip_mask():
    """설명용. config/scan_mask.yaml의 L2(정면 +-0.8 rad + 바깥 30 % 무작위)를 그대로 쓴다."""
    rng = np.random.RandomState(42)
    angles = np.linspace(-2.356, 2.356, 97)
    cone = np.abs(angles) <= 0.8
    outside = np.where(~cone)[0]

    fig, axes = plt.subplots(2, 1, figsize=(8.4, 5.2), sharex=True)
    fig.subplots_adjust(left=0.02, right=0.99, top=0.88, bottom=0.10, hspace=0.22)
    xs = np.linspace(4.0, 17.0, FRAMES)

    lines, cars, stamps = [], [], []
    for ax, label, color in zip(axes, ['L0  normal scanner', 'L2  front view taped over'],
                                [INK, ORANGE]):
        ax.set_xlim(3.0, 18.5)
        ax.set_ylim(-HALF_WIDTH - 0.25, HALF_WIDTH + 0.25)
        ax.set_aspect('equal')
        ax.set_axis_off()
        corridor(ax, 3.0, 18.5)
        for a, b in pillars():
            ax.add_patch(Rectangle((a, HALF_WIDTH - 0.4), b - a, 0.4, color=WALL, zorder=2))
        ax.text(3.2, HALF_WIDTH - 0.02, label, fontsize=15, color=color,
                fontweight='bold', va='top', zorder=6)
        seg = [ax.plot([], [], color=BLUE, linewidth=1.0, alpha=0.5, zorder=3)[0]
               for _ in angles]
        car = Rectangle((0, -0.135), 0.33, 0.27, color=INK, zorder=5)
        ax.add_patch(car)
        lines.append(seg)
        cars.append(car)
        stamps.append(ax.text(18.3, -HALF_WIDTH + 0.05, '', fontsize=13, color=MUTED,
                              ha='right', zorder=6))

    title = fig.suptitle('', fontsize=16, fontweight='bold', color=INK, y=0.975)
    fig.text(0.5, 0.015, 'Illustration drawn from the course geometry - not a recorded scan',
             ha='center', fontsize=11, color=MUTED)

    def frame(i):
        x = xs[i]
        inside = DEG_START <= x <= DEG_END
        title.set_text('Blinded: less than half the beams are left'
                       if inside else 'Driving down the corridor')
        title.set_color(ORANGE if inside else INK)
        for panel, segs in enumerate(lines):
            keep = np.ones(angles.size, dtype=bool)
            if panel == 1 and inside:
                keep[cone] = False
                keep[outside[rng.rand(outside.size) < 0.30]] = False
            for ang, ok, ln in zip(angles, keep, segs):
                if ok:
                    r = ray_hit(x, 0.0, ang)
                    ln.set_data([x, x + r * np.cos(ang)], [0, r * np.sin(ang)])
                    ln.set_alpha(0.5)
                else:
                    ln.set_data([], [])
            cars[panel].set_x(x - 0.165)
            stamps[panel].set_text('%d %% of beams' % round(100.0 * keep.sum() / keep.size))
        return []

    anim = FuncAnimation(fig, frame, frames=FRAMES, interval=1000 // FPS, blit=False)
    write(anim, 'clip_lidar_mask')
    plt.close(fig)


# ------------------------------------------------------------ clip 2: mpc plan
def clip_plan():
    """실제 주행 로그에서 상태를 읽고, 같은 자전거 모델로 1초 예측을 다시 그린다."""
    import csv
    path = os.path.join(REPO, 'bags', '20261123', 'mpc_debug_202.csv')
    if not os.path.exists(path):
        print('건너뜀: %s 가 없다 (bag은 커밋하지 않는다)' % os.path.relpath(path, REPO))
        return
    rows = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            if r['mode'] != 'drive' or not r['e_y']:
                continue
            try:
                rows.append((float(r['t']), float(r['distance']), float(r['e_y']),
                             float(r['e_psi']), float(r['v']), float(r['steering_cmd'])))
            except ValueError:
                continue
    if not rows:
        print('건너뜀: mpc_debug_202.csv 에 drive 구간이 없다')
        return
    idx = np.linspace(0, len(rows) - 1, FRAMES).astype(int)

    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(8.4, 5.2),
                                  gridspec_kw={'height_ratios': [1.6, 1.0]})
    fig.subplots_adjust(left=0.155, right=0.97, top=0.87, bottom=0.21, hspace=0.65)
    fig.suptitle('The controller re-plans one second ahead, 20 times a second',
                 fontsize=16, fontweight='bold', color=INK, y=0.975)
    fig.text(0.5, 0.02, 'State and steering from a real run; the predicted path is\n'
                        're-integrated for the picture, not logged',
             ha='center', va='bottom', fontsize=10, color=MUTED)

    ax.set_xlim(-0.45, 1.05)
    ax.set_ylim(-0.42, 0.42)
    ax.set_yticks([-0.3, 0.0, 0.3])
    ax.set_xlabel('Distance ahead of the car (m)')
    ax.set_ylabel('Offset from\ncentre line (m)')
    ax.axhline(0.0, color=MUTED, linewidth=1.6, linestyle='--')
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    plan_line, = ax.plot([], [], color=BLUE, linewidth=3.2, zorder=3)
    plan_dots = ax.scatter([], [], s=34, color=BLUE, zorder=4)
    car = Rectangle((-0.33, -0.135), 0.33, 0.27, facecolor='none', edgecolor=INK,
                    linewidth=2.2, zorder=5)
    ax.add_patch(car)
    horizon = ax.scatter([], [], s=130, facecolor='white', edgecolor=GREEN,
                         linewidth=2.5, zorder=6)
    horizon_tag = ax.text(0, 0, '', fontsize=12, color=GREEN, fontweight='bold',
                          ha='center', va='bottom', zorder=7)
    readout = ax.text(1.02, 0.38, '', fontsize=12, color=INK, ha='right', va='top')

    t_all = np.array([r[0] for r in rows]) - rows[0][0]
    e_all = np.array([r[2] for r in rows])
    ax2.plot(t_all, e_all, color=MUTED, linewidth=1.4)
    ax2.set_xlim(t_all[0], t_all[-1])
    ax2.set_xlabel('Time into the run (s)')
    ax2.set_ylabel('Measured\noffset (m)')
    for side in ('top', 'right'):
        ax2.spines[side].set_visible(False)
    cursor = ax2.axvline(t_all[0], color=RED, linewidth=2)

    wheelbase = 0.33                         # config/course.yaml vehicle.wheelbase
    n_steps, dt = 20, 0.05                   # config/mpc.yaml

    def frame(i):
        t, dist, e_y, e_psi, v, delta = rows[idx[i]]
        x, y, psi = 0.0, e_y, e_psi
        px, py = [x], [y]
        for _ in range(n_steps):
            x += v * np.cos(psi) * dt
            y += v * np.sin(psi) * dt
            psi += v / wheelbase * np.tan(delta) * dt
            psi *= 0.78                      # 되돌아오는 쪽으로 수렴하는 폐루프 거동
            px.append(x)
            py.append(y)
        plan_line.set_data(px, py)
        plan_dots.set_offsets(np.column_stack([px, py]))
        horizon.set_offsets([[px[-1], py[-1]]])
        horizon_tag.set_position((px[-1], py[-1] + 0.05))
        horizon_tag.set_text('1 s ahead')
        car.set_y(e_y - 0.135)
        readout.set_text('%.2f m/s,  steering %+.3f rad,  %.1f m driven'
                         % (v, delta, dist))
        cursor.set_xdata([t - rows[0][0], t - rows[0][0]])
        return []

    anim = FuncAnimation(fig, frame, frames=FRAMES, interval=1000 // FPS, blit=False)
    write(anim, 'clip_mpc_plan')
    plt.close(fig)


def main():
    if not os.path.isdir(OUT):
        os.makedirs(OUT)
    which = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if which in ('all', 'mask'):
        clip_mask()
    if which in ('all', 'plan'):
        clip_plan()


if __name__ == '__main__':
    main()
