#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""보고서·발표용 그림을 만든다. PNG(300dpi)와 SVG를 같이 낸다.

숫자는 결과 문서와 결과 폴더에서만 가져온다(AGENTS.md). 가능한 것은 JSON·CSV에서 직접 읽고,
문서에만 있는 숫자는 SOURCE 주석으로 어느 문서 몇 절인지 적는다. 지어낸 값은 넣지 않는다.

이 스크립트는 Python 3 + matplotlib로 노트북(호스트)에서 돌린다. ROS가 필요 없다.
rosbag에서 뽑은 시계열은 bags/20261123/mpc_debug_*.csv를 쓴다(bags/20261123/extract.py가 만든다).

    python3 docs/final/figures/make_figures.py
"""
import csv
import json
import math
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
BAGS = os.path.join(REPO, 'bags')
OUT = HERE

# ---------------------------------------------------------------- 공통 스타일
# 한글 폰트는 NanumGothic이 깔려 있는 것을 확인하고 쓴다. 없으면 네모가 찍혀서 못 쓴다.
plt.rcParams.update({
    'font.family': 'NanumGothic',
    'font.size': 9,
    'axes.titlesize': 10,
    'axes.titleweight': 'bold',
    'axes.labelsize': 9,
    'axes.edgecolor': '#4a5568',
    'axes.linewidth': 0.8,
    'axes.grid': True,
    'grid.color': '#e2e8f0',
    'grid.linewidth': 0.6,
    'legend.fontsize': 8,
    'legend.frameon': False,
    'xtick.labelsize': 8,
    'ytick.labelsize': 8,
    'xtick.color': '#2d3748',
    'ytick.color': '#2d3748',
    'figure.facecolor': 'white',
    'savefig.facecolor': 'white',
    'axes.unicode_minus': False,
})

INK = '#1a202c'
MUTED = '#718096'
C_L0 = '#2b6cb0'      # 정상(L0)
C_L2 = '#c53030'      # 강한 열화(L2)
C_L2F = '#dd6b20'     # 정면 cone만
C_L2R = '#2f855a'     # 무작위만
C_OK = '#2f855a'
C_WARN = '#c05621'
C_BOX = '#ebf4ff'
C_BOX2 = '#f0fff4'
C_BOX3 = '#fffaf0'
LEVEL_COLOR = {'L0': C_L0, 'L2': C_L2, 'L2F': C_L2F, 'L2R': C_L2R}


def save(fig, name):
    png = os.path.join(OUT, name + '.png')
    svg = os.path.join(OUT, name + '.svg')
    fig.savefig(png, dpi=300, bbox_inches='tight', pad_inches=0.12)
    fig.savefig(svg, bbox_inches='tight', pad_inches=0.12)
    plt.close(fig)
    print('wrote %s(.png/.svg)' % name)


def note(ax, text):
    """그림 안에 출처·한계를 작게 적는다. 캡션이 떨어져도 그림만으로 조건이 남는다."""
    ax.text(0.0, -0.22, text, transform=ax.transAxes, fontsize=6.5, color=MUTED,
            ha='left', va='top', wrap=True)


def load_json(rel):
    with open(os.path.join(REPO, rel)) as stream:
        return json.load(stream)


def load_csv(path):
    with open(path) as stream:
        return list(csv.DictReader(stream))


def have(rel):
    return os.path.exists(os.path.join(REPO, rel))


# ---------------------------------------------------------------- 1. 시스템 구성도
def fig_system():
    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    ax.set_axis_off()
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    ax.grid(False)

    def box(x, y, w, h, label, color=C_BOX, edge='#4a5568', fs=8, bold=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.6,rounding_size=1.2',
                                    linewidth=0.9, facecolor=color, edgecolor=edge))
        ax.text(x + w / 2.0, y + h / 2.0, label, ha='center', va='center', fontsize=fs,
                color=INK, weight='bold' if bold else 'normal', linespacing=1.35)

    def arrow(p, q, label=None, color='#4a5568', style='-|>', dx=0.0, dy=1.4, ls='-'):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=9,
                                     linewidth=0.9, color=color, linestyle=ls,
                                     shrinkA=1, shrinkB=1))
        if label:
            ax.text((p[0] + q[0]) / 2.0 + dx, (p[1] + q[1]) / 2.0 + dy, label, ha='center',
                    va='bottom', fontsize=6.8, color='#2d3748')

    # 센서 -> masking (왼쪽 열)
    box(1, 44, 15, 9, '라이다\nHokuyo UST-10LX\n1081빔 · 40 Hz', C_BOX3)
    box(21, 44, 17, 9, 'scan_mask_node\n(M2 열화)', C_BOX)
    arrow((16.6, 48.5), (20.4, 48.5), '/scan', dy=0.7)

    # 두 갈래 (가운데 열)
    box(43, 50, 17, 7, '/scan_raw\n열화 없음', '#ffffff')
    box(43, 38, 17, 7, '/scan_loc\n열화 적용', '#fff5f5')
    arrow((38.6, 50.5), (42.4, 53.5))
    arrow((38.6, 47.5), (42.4, 41.5))

    # /scan_raw를 쓰는 안전망은 왼쪽으로 돌아 내려간다(선이 상자를 지나지 않게)
    box(43, 25, 17, 7, 'd_min_node\n→ /safety/d_min', C_BOX2)
    box(43, 13, 17, 7, 'estop_node\n→ /safety/estop', C_BOX2)
    ax.plot([41.3, 41.3], [53.5, 16.5], color='#4a5568', linewidth=0.9, zorder=1)
    ax.plot([41.3, 43.0], [53.5, 53.5], color='#4a5568', linewidth=0.9, zorder=1)
    arrow((41.3, 28.5), (42.4, 28.5))
    arrow((41.3, 16.5), (42.4, 16.5))
    ax.text(40.6, 34, '/scan_raw', fontsize=6.8, color='#2d3748', rotation=90,
            ha='right', va='center')

    # localization 경로 (오른쪽 열)
    box(65, 38, 14, 7, 'amcl', C_BOX)
    arrow((60.6, 41.5), (64.4, 41.5))
    box(65, 27, 14, 7, 'quality_node', C_BOX)
    arrow((72, 37.4), (72, 34.6))
    ax.text(73, 36, '/amcl_pose, /particlecloud', fontsize=6.8, color='#2d3748', va='center')
    box(65, 16, 14, 7, 'confidence_node', C_BOX)
    arrow((72, 26.4), (72, 23.6))
    ax.text(73, 25, '/quality', fontsize=6.8, color='#2d3748', va='center')

    # 주행 거리와 거리 트리거
    box(1, 27, 15, 9, 'VESC\nvesc_to_odom', C_BOX3)
    box(21, 27, 17, 9, 'trial_distance_node\n→ /trial/distance', C_BOX, fs=7.5)
    arrow((16.6, 31.5), (20.4, 31.5), '/odom')
    box(21, 13, 17, 9, 'distance_trigger_node\n거리로 레벨 전환', C_BOX, fs=7.5)
    arrow((29.5, 26.6), (29.5, 22.4))
    ax.plot([19.0, 19.0], [17.5, 47.0], color='#a0aec0', linewidth=0.9,
            linestyle='--', zorder=1)
    ax.plot([19.0, 21.0], [17.5, 17.5], color='#a0aec0', linewidth=0.9,
            linestyle='--', zorder=1)
    arrow((19.0, 47.0), (20.4, 47.0), color='#a0aec0', ls='--')
    ax.text(1, 41.5, '점선: distance_trigger_node → scan_mask_node\n열화 구간(주행 거리 7.87 ~ 14.07 m)에서만 레벨 적용',
            fontsize=6.5, color=MUTED, ha='left', va='center')

    # 제어
    box(43, 1, 17, 7, 'v_ref_node\n→ /mpc/v_ref', C_BOX)
    arrow((66.5, 15.6), (58.5, 8.4))
    ax.text(64.0, 11.6, '/confidence', fontsize=6.8, color='#2d3748', ha='right')
    box(65, 1, 14, 7, 'mpc_node\n(C++, 20 Hz)', C_BOX)
    arrow((60.6, 4.5), (64.4, 4.5))
    arrow((58.0, 12.6), (66.5, 8.4), color='#c53030')
    ax.text(59.0, 13.4, '/safety/estop', fontsize=6.8, color='#c53030', ha='right')
    box(85, 1, 14, 7, '/ackermann_cmd\n→ VESC', C_BOX3, fs=7.5)
    arrow((79.4, 4.5), (84.4, 4.5))

    ax.text(0, 59, '열화는 /scan_loc에만 들어간다. 안전망(d_min, estop)과 분석 기준은 /scan_raw를 쓴다',
            fontsize=7.5, color=C_L2, weight='bold')
    note(ax, '출처: docs/report/03_system.md 3.3절, src/conf_speed/launch/*.launch. '
             '조건(B0/B1/P) 사이 차이는 v_ref_node의 목표 속도 함수 하나뿐이다.')
    save(fig, 'fig01_system')


# ---------------------------------------------------------------- 2. 코스
def fig_course():
    # SOURCE: config/course.yaml (zone_presets.straight_remapped, corridor, start_pose),
    #         maps/corridor_20261119_204017.yaml, course.yaml 주석의 기둥·문 맵 x
    zones = [('가속', 0.0, 6.87, '#edf2f7'), ('진입', 6.87, 7.87, '#e6fffa'),
             ('열화', 7.87, 14.07, '#fed7d7'), ('회복', 14.07, 17.57, '#e6fffa'),
             ('정지', 17.57, 22.05, '#c6f6d5')]
    start_x = -1.77           # 출발 마커 맵 x
    pillars = [(3.73, 4.63), (12.78, 13.68), (21.9, 22.8)]
    doors = [(4.68, 4.78), (5.33, 5.58), (13.68, 14.33), (15.03, 15.33)]
    width = 2.875
    featureless = (5.6, 12.8)

    fig, ax = plt.subplots(figsize=(7.4, 2.9))
    ax.grid(False)
    y_n, y_s = -width / 2.0, width / 2.0   # 그림에서는 중심선을 0으로 둔다

    ax.add_patch(Rectangle((start_x - 0.6, y_n), 24.6, width, facecolor='#f7fafc',
                           edgecolor='none', zorder=0))
    for label, a, b, color in zones:
        ax.add_patch(Rectangle((a + start_x, y_n), b - a, width, facecolor=color,
                               edgecolor='none', zorder=1))
        ax.text(a + start_x + (b - a) / 2.0, y_s - 0.33, label, ha='center', va='center',
                fontsize=8, color=INK, weight='bold', zorder=5)
    ax.plot([start_x - 0.6, 22.9], [y_n, y_n], color='#2d3748', linewidth=2.0, zorder=4)
    ax.plot([start_x - 0.6, 22.9], [y_s, y_s], color='#2d3748', linewidth=2.0, zorder=4)
    ax.axhline(0, color=MUTED, linewidth=0.8, linestyle=(0, (5, 4)), zorder=3)

    ax.annotate('', xy=(featureless[1], y_n + 0.33), xytext=(featureless[0], y_n + 0.33),
                arrowprops=dict(arrowstyle='<|-|>', color=C_L2, linewidth=1.0), zorder=6)
    ax.text((featureless[0] + featureless[1]) / 2.0, y_n + 0.47,
            '특징 없는 구간 (맵 x 5.6 ~ 12.8)', ha='center', fontsize=7, color=C_L2, zorder=6)

    for a, b in pillars:
        ax.add_patch(Rectangle((a, y_n), b - a, 0.40, facecolor='#4a5568',
                               edgecolor='none', zorder=5))
    for a, b in doors:
        ax.plot([a, b], [y_s, y_s], color='#b7791f', linewidth=3.2, zorder=6)

    ax.plot([start_x], [0], marker='>', markersize=11, color=C_L0, zorder=7)
    ax.text(start_x, -1.78, '출발 마커\n맵 x -1.77', ha='center', va='top', fontsize=7,
            color=C_L0, zorder=7)
    ax.annotate('', xy=(21.2, 1.75), xytext=(start_x, 1.75),
                arrowprops=dict(arrowstyle='-|>', color=C_L0, linewidth=1.1))
    ax.text(9.5, 1.95, '편도 주행 방향 (맵 +x = 서쪽)', ha='center', fontsize=7.5, color=C_L0)

    ax.text(4.18, y_n - 0.18, '기둥', ha='center', va='top', fontsize=6.5, color='#4a5568')
    ax.text(13.23, y_n - 0.18, '기둥', ha='center', va='top', fontsize=6.5, color='#4a5568')
    ax.text(22.35, y_n - 0.18, '기둥', ha='center', va='top', fontsize=6.5, color='#4a5568')
    ax.text(14.0, y_s + 0.16, '남쪽 문', ha='center', fontsize=6.5, color='#b7791f')
    ax.text(23.3, y_s - 0.1, '위: 남쪽 벽\n아래: 북쪽 벽(기둥)', fontsize=6.5, color=MUTED,
            ha='right', va='top')

    ax.set_xlim(start_x - 1.2, 23.4)
    ax.set_ylim(-2.6, 2.4)
    ax.set_yticks([])
    ax.set_xlabel('맵 x [m]   (station s ≈ 맵 x + 1.77)')
    ax.set_title('직선 복도 코스와 구간 배치 (복도 폭 2.875 m)')
    secax = ax.secondary_xaxis('top', functions=(lambda x: x + 1.77, lambda s: s - 1.77))
    secax.set_xlabel('station s [m] (출발점 기준 주행 거리)', fontsize=8)
    note(ax, '출처: config/course.yaml(zone_presets.straight_remapped, corridor.width 2.875, start_pose), '
             '기둥·문 맵 x는 같은 파일 주석. 열화 구간은 특징 없는 구간 안에 양쪽 0.5 m 여유를 두고 잡았다. '
             '구간 판정과 정지는 AMCL이 아니라 VESC 주행 거리(/trial/distance)로 한다.')
    save(fig, 'fig02_course')


# ---------------------------------------------------------------- 3. Phase 5 결과
def fig_phase5():
    data = load_json('bags/corrected_replay/results/phase5.json')['result']
    primary = data['primary']
    dyn = data['dynamic_range']
    blocks = [b['block'].replace('_B0_L0_corrected', '').replace('trial_', '') for b in primary['blocks']]
    l0 = [b['baseline'] for b in primary['blocks']]
    l2 = [b['degraded'] for b in primary['blocks']]

    fig, axes = plt.subplots(1, 3, figsize=(8.4, 3.0),
                            gridspec_kw={'width_ratios': [1.2, 1.0, 1.1]})

    ax = axes[0]
    x = np.arange(len(blocks))
    ax.bar(x - 0.19, l0, 0.36, label='L0 (정상)', color=C_L0)
    ax.bar(x + 0.19, l2, 0.36, label='L2 (강한 열화)', color=C_L2)
    for i, (a, b) in enumerate(zip(l0, l2)):
        ax.text(i, max(a, b) + 0.004, '↓' if b < a else '↑', ha='center', fontsize=9,
                color=C_L2 if b < a else C_OK, weight='bold')
    ax.set_xticks(x)
    ax.set_xticklabels(blocks, rotation=30, ha='right')
    ax.set_ylabel('sigma_along [m]  (클수록 나쁨)')
    ax.set_title('(a) 주 지표: 블록별 sigma_along')
    ax.legend(loc='upper left')
    ax.set_ylim(0, max(l0 + l2) * 1.28)

    ax = axes[1]
    diffs = [b['diff'] for b in primary['blocks']]
    ax.axvline(0, color=INK, linewidth=0.9)
    ax.errorbar([primary['hl']], [1.0], xerr=[[primary['hl'] - primary['ci_low']],
                                              [primary['ci_high'] - primary['hl']]],
                fmt='o', color=C_L2, capsize=4, markersize=6, linewidth=1.4)
    ax.errorbar([dyn['hl']], [0.0], xerr=[[dyn['hl'] - dyn['ci_low']],
                                          [dyn['ci_high'] - dyn['hl']]],
                fmt='o', color='#6b46c1', capsize=4, markersize=6, linewidth=1.4)
    ax.axvline(0.1, color=C_OK, linewidth=1.0, linestyle='--')
    ax.text(0.1, 1.42, 'dynamic range\n기준 0.1', fontsize=6.8, color=C_OK, ha='center', va='top')
    ax.set_yticks([1.0, 0.0])
    ax.set_yticklabels(['Δsigma_along', 'ΔConfidence'])
    ax.set_ylim(-0.55, 1.5)
    ax.set_xlabel('L2 - L0 차이의 HL 추정과 정확 CI (96.9%)')
    ax.set_title('(b) 조건 2·3')
    ax.text(primary['hl'], 1.22, 'HL %+.4f' % primary['hl'], fontsize=7, color=C_L2, ha='center')
    ax.text(dyn['hl'], 0.22, 'HL %+.3f' % dyn['hl'], fontsize=7, color='#6b46c1', ha='center')

    ax = axes[2]
    ax.set_axis_off()
    ax.grid(False)
    rows = [('조건 1  방향 일치', '6 / 6 블록', '%d / 6' % primary['worse']),
            ('조건 2  primary CI', 'CI가 0 제외', 'CI [%+.4f, %+.4f]\n0을 포함' % (primary['ci_low'], primary['ci_high'])),
            ('조건 3  dynamic range', 'ΔC >= 0.1', 'HL %+.3f' % dyn['hl'])]
    ax.text(0.0, 1.06, '(c) 판정: NO-GO', fontsize=10.5, color=C_L2, weight='bold', va='bottom')
    y = 0.84
    for name, need, got in rows:
        ax.add_patch(Rectangle((0.0, y - 0.22), 1.0, 0.24, transform=ax.transAxes,
                               facecolor='#fff5f5', edgecolor='#feb2b2', linewidth=0.8))
        ax.text(0.03, y - 0.015, name, fontsize=8, weight='bold', color=INK, va='top',
                transform=ax.transAxes)
        ax.text(0.03, y - 0.105, '기준 %s   →   결과 %s' % (need, got), fontsize=7.2,
                color=C_L2, va='top', transform=ax.transAxes)
        y -= 0.30
    ax.text(0.0, y + 0.02, '세 조건 모두 불통과.\n주 지표는 방향이 오히려 반대였다.',
            fontsize=7.5, color=INK, va='top', transform=ax.transAxes)


    note(axes[0], '출처: bags/corrected_replay/results/phase5.json. 기준은 config/phase5_criteria.yaml(FROZEN, 태그 phase5-criteria-v1), '
                  '결과를 보기 전에 동결했다. 사후 보정 데이터: gain 추정, 출발 전 정지 규칙 위반, 녹화 시작 위치 추정.')
    fig.tight_layout()
    save(fig, 'fig03_phase5')


# ---------------------------------------------------------------- 4. 원인 분석
def fig_cause():
    data = load_json('bags/corrected_replay/cause_analysis/cause_analysis.json')
    med = data['level_medians']
    cmp_ = data['compare']
    levels = ['L0', 'L2', 'L2F', 'L2R']
    names = {'L0': 'L0\n열화 없음', 'L2': 'L2\n정면+무작위', 'L2F': 'L2F\n정면만',
             'L2R': 'L2R\n무작위만'}

    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.2))

    for ax, key, title, unit in [
            (axes[0], 'sigma_along', '(a) 앞뒤 sigma_along', '[m]'),
            (axes[1], 'sigma_cross', '(b) 좌우 sigma_cross', '[m]'),
            (axes[2], 'sigma_yaw', '(c) 방향 sigma_yaw', '[rad]')]:
        vals = [med[key][lv] for lv in levels]
        ax.bar(range(4), vals, 0.6, color=[LEVEL_COLOR[lv] for lv in levels])
        ax.axhline(vals[0], color=MUTED, linewidth=0.9, linestyle='--')
        for i, lv in enumerate(levels):
            ax.text(i, vals[i] + max(vals) * 0.02, '%.4f' % vals[i], ha='center', fontsize=7)
            if lv != 'L0':
                info = cmp_[key][lv]
                mark = 'CI 0 제외' if info['ci_low'] > 0 or info['ci_high'] < 0 else 'CI 0 포함'
                color = C_OK if (info['ci_low'] > 0 or info['ci_high'] < 0) else MUTED
                ax.text(i, max(vals) * 1.12, '%s\n%d/6 블록' % (mark, info['worse']),
                        ha='center', va='bottom', fontsize=6.2, color=color, weight='bold')
        ax.set_xticks(range(4))
        ax.set_xticklabels([names[lv] for lv in levels], fontsize=6.8)
        if ax is axes[0]:
            ax.set_ylabel('열화 구간 중앙값')
        ax.set_title(title + '  ' + unit, pad=22)
        ax.set_ylim(0, max(vals) * 1.42)

    axes[0].text(0.5, 0.84, '어느 조건에도 반응 없음', transform=axes[0].transAxes, fontsize=7.5,
                 color=C_L2, ha='center', weight='bold')
    axes[1].text(0.5, 0.84, '정면 cone 제거에서만 커진다', transform=axes[1].transAxes,
                 fontsize=7.5, color=C_OK, ha='center', weight='bold')
    axes[2].text(0.5, 0.84, '방향 오차도 같이 커진다 (정직)', transform=axes[2].transAxes,
                 fontsize=7.5, color=C_OK, ha='center', weight='bold')
    note(axes[0], '출처: bags/corrected_replay/cause_analysis/cause_analysis.json(level_medians, compare). '
                  'CI는 HL 정확 CI(96.9%)를 말한다. n/6은 L0보다 나빠진 블록 수. '
                  '탐색적 분석이고 Phase 5 판정을 바꾸지 않는다. L2R의 무작위 성분(324빔)은 L2의 것(214빔)보다 강하다.')
    fig.tight_layout(w_pad=2.6)
    save(fig, 'fig04_cause')


# ---------------------------------------------------------------- 5. 실현 가능성
def fig_feasibility():
    # SOURCE: docs/phase5_cause_analysis.md 4절, 4.1절 / docs/report/08_feasibility.md
    #         (cause_analysis.json feasibility에 같은 값이 들어 있으면 그것을 쓴다)
    comps = [('sigma_cross\n→ score_xy (폭 0.25)', 0.0097, 0.25, 0.039, 0.015, 0.0100, C_L2),
             ('sigma_yaw\n→ score_yaw (폭 0.12)', 0.0072, 0.12, 0.060, 0.024, 0.0048, C_L2F)]
    dc_thresh = 0.1        # 동결 dynamic range 기준
    dv_thresh = 0.033      # P-B1 평균 속도 일치 허용 오차 (experiment.yaml speed_match_tolerance)
    clearance = 1.03       # 좌우 여유 (더 작은 재계산값 1.0025도 결론 같음)

    fig, axes = plt.subplots(1, 3, figsize=(9.0, 3.1))
    x = np.arange(2)
    labels = [c[0] for c in comps]
    colors = [c[6] for c in comps]

    ax = axes[0]
    ax.bar(x, [c[3] for c in comps], 0.5, color=colors)
    ax.axhline(dc_thresh, color=C_OK, linewidth=1.2, linestyle='--')
    ax.text(-0.45, dc_thresh * 1.02, '동결 dynamic range 기준 0.1', fontsize=7, color=C_OK,
            va='bottom', ha='left')
    for i, c in enumerate(comps):
        ax.text(i, c[3] + 0.004, '%.3f' % c[3], ha='center', fontsize=7.5, weight='bold')
    ax.set_ylim(0, 0.13)
    ax.set_ylabel('ΔConfidence')
    ax.set_title('(a) 지표 변화 → Confidence')

    ax = axes[1]
    ax.bar(x, [c[4] for c in comps], 0.5, color=colors)
    ax.axhline(dv_thresh, color=C_OK, linewidth=1.2, linestyle='--')
    ax.text(-0.45, dv_thresh * 1.02, 'P-B1 평균 속도 허용 오차 0.033', fontsize=7, color=C_OK,
            va='bottom', ha='left')
    for i, c in enumerate(comps):
        ax.text(i, c[4] + 0.0012, '%.3f' % c[4], ha='center', fontsize=7.5, weight='bold')
    ax.set_ylim(0, 0.042)
    ax.set_ylabel('Δ목표 속도 [m/s]')
    ax.set_title('(b) Confidence → 목표 속도')

    ax = axes[2]
    lat = [0.0048, 0.0100]   # L·tan(Δsigma_yaw), Δsigma_cross (예측 거리 0.66 m)
    ax.bar(x, [v / clearance * 100 for v in lat], 0.5,
           color=[C_L2F, C_L2])
    ax.axhline(100, color=C_OK, linewidth=1.2, linestyle='--')
    ax.text(-0.45, 115, '좌우 여유 1.03 m = 100%', fontsize=7, color=C_OK, va='bottom', ha='left')
    for i, v in enumerate(lat):
        ax.text(i, v / clearance * 100 + 1.5, '%.2f%%\n(%.1f mm)' % (v / clearance * 100, v * 1000),
                ha='center', fontsize=7.5, weight='bold')
    ax.set_yscale('log')
    ax.set_ylim(0.2, 300)
    ax.set_ylabel('좌우 여유 대비 [%] (로그)')
    ax.set_xticklabels(['L·tan(Δsigma_yaw)\n(방향 성분)', 'Δsigma_cross\n(좌우 성분)'], fontsize=6.8)
    ax.set_title('(c) 예측 거리 0.66 m에서 횡방향')

    for ax in axes[:2]:
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=6.8)
    axes[2].set_xticks(x)

    note(axes[0], '출처: docs/phase5_cause_analysis.md 4절·4.1절, docs/report/08_feasibility.md. '
                  '예측 거리 L = v_max 0.66 × N 20 × dt 0.05 = 0.66 m. 가장 크게 반응한 성분으로 환산한 값이고, '
                  '세 단계 모두 기준에 못 미친다 → Quality-v2를 진행하지 않은 근거.')
    fig.tight_layout(w_pad=2.6)
    save(fig, 'fig05_feasibility')


# ---------------------------------------------------------------- 6. B0 주행
def _b0_rows(tag):
    path = os.path.join(BAGS, '20261123', 'mpc_debug_%s.csv' % tag)
    if not os.path.exists(path):
        return None
    return load_csv(path)


def fig_b0_drive():
    tags = ['201', '202', '203']
    colors = ['#2b6cb0', '#6b46c1', '#2f855a']
    data = {t: _b0_rows(t) for t in tags}
    if any(v is None for v in data.values()):
        print('skip fig06: bags/20261123/mpc_debug_*.csv 가 없다')
        return
    zone = (7.87, 14.07)
    stop_zone = (17.57, 22.05)

    fig, axes = plt.subplots(1, 3, figsize=(8.8, 3.0))

    ax = axes[0]
    for t, color in zip(tags, colors):
        rows = [r for r in data[t] if r['mode'] == 'drive' and r['has_distance'] == '1']
        ax.plot([float(r['distance']) for r in rows], [float(r['v']) for r in rows],
                color=color, linewidth=1.0, label='%s회차' % {'201': '1', '202': '2', '203': '3'}[t])
    ax.axhline(0.45, color=C_L2, linewidth=1.0, linestyle='--')
    ax.text(0.3, 0.462, '목표 0.45 m/s', fontsize=7, color=C_L2)
    ax.axvspan(zone[0], zone[1], color='#fed7d7', zorder=0)
    ax.text(sum(zone) / 2.0, 0.52, '열화 구간', ha='center', fontsize=7, color=C_L2)
    ax.set_xlabel('주행 거리 s [m]')
    ax.set_ylabel('속도 v [m/s]')
    ax.set_title('(a) 속도')
    ax.set_ylim(0, 0.56)
    ax.legend(loc='lower right')

    ax = axes[1]
    for t, color in zip(tags, colors):
        rows = [r for r in data[t] if r['mode'] == 'drive' and r['has_distance'] == '1']
        ax.plot([float(r['distance']) for r in rows], [float(r['e_y']) for r in rows],
                color=color, linewidth=1.0)
    ax.axhline(0, color=INK, linewidth=0.9)
    ax.axvspan(zone[0], zone[1], color='#fed7d7', zorder=0)
    ax.set_xlabel('주행 거리 s [m]')
    ax.set_ylabel('횡오차 e_y [m]')
    ax.set_title('(b) 횡오차 (기준 아님, 기록만)')
    ax.text(0.5, 1.09, '세 번 모두 같은 쪽으로만 치우친다', transform=ax.transAxes,
            fontsize=7.5, color=C_L2, ha='center', weight='bold')

    ax = axes[2]
    allv = []
    for t, color in zip(tags, colors):
        v = sorted(float(r['solve_time_ms']) for r in data[t] if r['solved'] == '1')
        allv += v
        ax.plot(v, np.linspace(0, 100, len(v)), color=color, linewidth=1.1)
    ax.axvline(15, color=C_OK, linewidth=1.2, linestyle='--')
    ax.text(15, 50, ' 기준 p99 < 15 ms', fontsize=7, color=C_OK, rotation=90, va='center')
    ax.set_xscale('log')
    ax.set_xlim(0.8, 40)
    ax.set_xlabel('QP 풀이 시간 [ms] (로그)')
    ax.set_ylabel('누적 비율 [%]')
    ax.set_title('(c) Jetson 풀이 시간')
    ax.text(0.03, 0.80, 'p99 3.2 ~ 3.4 ms\n최대 12.5 ms\n(정지 구간)', transform=ax.transAxes,
            fontsize=7, color=INK)

    note(axes[0], '출처: bags/20261123/mpc_debug_{201,202,203}.csv (b0_check.py와 같은 bag), '
                  'docs/mpc_b0_result_20261123.md. B0 3회 모두 비상 정지 없이 정지 구간(17.57 ~ 22.05 m)에서 섰다. '
                  'e_y는 AMCL pose로 계산한 제어 수렴 지표이고 위치 참값이 아니다. 2·3회차는 녹화가 s ≈ 1.5 m부터 시작됐다.')
    fig.tight_layout(w_pad=2.4)
    save(fig, 'fig06_b0_drive')


# ---------------------------------------------------------------- 7. 비상 정지
def fig_estop():
    rows = _b0_rows('204')
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw={'width_ratios': [1.35, 1.0]})

    ax = axes[0]
    if rows is None:
        ax.text(0.5, 0.5, 'bags/20261123/mpc_debug_204.csv 없음', ha='center')
    else:
        t = [float(r['t']) for r in rows]
        ax.plot(t, [float(r['v']) for r in rows], color=C_L0, linewidth=1.1, label='실측 속도 v')
        ax.plot(t, [float(r['speed_cmd']) for r in rows], color=C_L2, linewidth=1.1,
                linestyle='--', label='명령 속도 speed_cmd')
        est = [i for i, r in enumerate(rows) if r['mode'] == 'estop']
        if est:
            ax.axvspan(t[est[0]], t[est[-1]], color='#fed7d7', zorder=0)
            ax.text((t[est[0]] + t[est[-1]]) / 2.0, 0.22,
                    'estop 래치 유지\n(장애물이 사라져도 안 풀린다)', ha='center', fontsize=7,
                    color=C_L2, weight='bold')
            ax.annotate('사람이 전방에 들어옴', xy=(t[est[0]], 0.0), xytext=(t[est[0]] - 9, 0.20),
                        fontsize=7, color=C_L2,
                        arrowprops=dict(arrowstyle='-|>', color=C_L2, linewidth=0.9))
        ax.set_xlabel('bag 시작 기준 시간 [s]')
        ax.set_ylabel('속도 [m/s]')
        ax.set_ylim(-0.03, 0.52)
        ax.legend(loc='lower left')
    ax.set_title('(a) 204 회차: 비상 정지 시연 (판정 제외)')

    ax = axes[1]
    ax.grid(False)
    # SOURCE: docs/report/A2_estop.md A2.2 (front_offset 0.16, 반폭 0.235, 속도별 구역 끝)
    car_len, car_w = 0.34, 0.27
    ax.add_patch(Rectangle((-car_len, -car_w / 2.0), car_len, car_w, facecolor='#cbd5e0',
                           edgecolor='#4a5568', linewidth=0.9))
    ax.text(-car_len / 2.0, 0, '차량', ha='center', va='center', fontsize=7)
    ax.add_patch(Rectangle((0.16, -0.235), 0.46 - 0.16, 0.47, facecolor='#fed7d7',
                           edgecolor=C_L2, linewidth=1.1))
    ax.text(0.31, 0.30, '0.45 m/s 구역\nx 0.16 ~ 0.46 m', ha='center', fontsize=7, color=C_L2)
    ax.add_patch(Rectangle((0.16, -0.235), 0.41 - 0.16, 0.47, facecolor='none',
                           edgecolor=MUTED, linewidth=0.8, linestyle='--'))
    ax.text(0.9, -0.42, '정지 상태 구역 x 0.16 ~ 0.41 m (점선)', fontsize=6.8, color=MUTED, ha='center')
    ax.plot([0.16, 0.16], [-0.235, 0.235], color=C_L2, linewidth=1.6)
    ax.annotate('', xy=(1.44, 0.0), xytext=(0.46, 0.0),
                arrowprops=dict(arrowstyle='<|-|>', color=MUTED, linewidth=0.8))
    ax.text(0.95, 0.42, '측면 벽 1.44 m\n(구역 반폭 0.235 m 밖)', ha='center', fontsize=6.8, color=MUTED)
    ax.axhline(1.4375, color='#2d3748', linewidth=1.8)
    ax.axhline(-1.4375, color='#2d3748', linewidth=1.8)
    ax.set_xlim(-0.6, 1.7)
    ax.set_ylim(-1.6, 1.6)
    ax.set_xlabel('laser frame x [m] (전방)')
    ax.set_ylabel('y [m]')
    ax.set_title('(b) 전방 비상 정지 구역')

    note(axes[0], '출처: bags/20261123/mpc_debug_204.csv, docs/report/A2_estop.md A2.2, docs/estop.md. '
                  '204는 사람이 손을 댄 회차라 통과 기준 판정에서 뺐다(docs/mpc_b0_result_20261123.md 3절). '
                  '입력은 열화 없는 /scan_raw이고, 구역 길이는 속도에 비례하며, 해제는 사람만 한다.')
    fig.tight_layout()
    save(fig, 'fig07_estop')


# ---------------------------------------------------------------- 8. gain 진단
def fig_gain():
    # SOURCE: docs/report/03_system.md 3.1절(gain 7630, 맵 정합 7629, 기둥 7627 ± 16),
    #         docs/bag_correction_20261120.md(보정), bags/20261123/calib/calib_01_note.txt(줄자 1025 cm, 비율 1.006),
    #         bags/trials_20261123.csv(11/20 distance_at_end 192.0 ~ 192.5 m), docs/report/05_method.md 5.3(보정 후 48.1 ~ 49.6 m)
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw={'width_ratios': [1.1, 1.0]})

    ax = axes[0]
    est = [('기록 당시 설정값\n(틀린 값)', 2000, 0, '#a0aec0'),
           ('맵 정합 추정\n(11/20 보정)', 7629, 0, C_L0),
           ('기둥 간격 교차 확인\n(줄자 900 cm)', 7627, 16, '#6b46c1'),
           ('줄자 보정 주행\n(11/23, 1025 cm)', 7629, 0, C_OK)]
    y = np.arange(len(est))[::-1]
    for yy, (label, val, err, color) in zip(y, est):
        ax.errorbar([val], [yy], xerr=[err] if err else None, fmt='o', color=color,
                    markersize=7, capsize=4, linewidth=1.4)
        ax.text(val + 260, yy, '%d%s' % (val, ' ± %d' % err if err else ''), va='center',
                fontsize=7.5, color=color, weight='bold')
    ax.axvline(7630, color=C_L2, linewidth=1.0, linestyle='--')
    ax.set_ylim(-0.7, 3.6)
    ax.text(7630, 3.3, '채택값 7630', fontsize=7, color=C_L2, ha='center')
    ax.set_yticks(y)
    ax.set_yticklabels([e[0] for e in est], fontsize=7)
    ax.set_xlim(1200, 9200)
    ax.set_xlabel('speed_to_erpm_gain [ERPM / (m/s)]')
    ax.set_title('(a) 독립 추정 세 가지가 0.04% 안에서 일치')

    ax = axes[1]
    ax.bar([0], [192.2], 0.5, color='#a0aec0', label='기록된 /trial/distance')
    ax.bar([1], [48.9], 0.5, color=C_L0, label='보정 후 실제 주행 거리')
    ax.text(0, 196, '192.0 ~ 192.5 m\n(설정 gain 2000)', ha='center', fontsize=7.5)
    ax.text(1, 53, '48.1 ~ 49.6 m\n(gain 7630)', ha='center', fontsize=7.5)
    ax.text(0.52, 140, '약 3.81배 부풀었다', fontsize=8, color=C_L2, ha='center',
            weight='bold')
    ax.annotate('', xy=(1, 60), xytext=(0, 185),
                arrowprops=dict(arrowstyle='-|>', color=C_L2, linewidth=1.1,
                                connectionstyle='arc3,rad=0.25'))
    ax.set_xticks([0, 1])
    ax.set_xticklabels(['11/20 원본 bag', '보정 bag'], fontsize=8)
    ax.set_ylabel('bag 1개의 최종 주행 거리 [m]')
    ax.set_ylim(0, 235)
    ax.set_title('(b) 오도메트리 부풀림과 사후 보정')

    note(axes[0], '출처: docs/report/03_system.md 3.1절, docs/bag_correction_20261120.md, '
                  'bags/20261123/calib/calib_01_note.txt, bags/trials_20261123.csv. '
                  '11/23 줄자 보정은 calib.py가 "출발 전 정지" 계산 버그로 INVALID를 냈고(사유 확인 후 사람 판단으로 채택), '
                  '비율 1.006과 gain 7629는 사전 기준(0.97 ~ 1.03, 7400 ~ 7860) 안이었다.')
    fig.tight_layout()
    save(fig, 'fig08_gain')


def main():
    fig_system()
    fig_course()
    if have('bags/corrected_replay/results/phase5.json'):
        fig_phase5()
    else:
        print('skip fig03: phase5.json 없음')
    if have('bags/corrected_replay/cause_analysis/cause_analysis.json'):
        fig_cause()
    else:
        print('skip fig04: cause_analysis.json 없음')
    fig_feasibility()
    fig_b0_drive()
    fig_estop()
    fig_gain()


if __name__ == '__main__':
    main()
