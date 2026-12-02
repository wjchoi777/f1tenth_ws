#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Plain-English, large-type versions of the final figures.

    python3 docs/final/figures_en/make_figures_en.py

The Korean originals in docs/final/figures/ are left untouched. Each figure here
carries one message, English axis/legend/annotation text, and type large enough
to read from the back of a room. Numbers come only from the result folders
(bags/corrected_replay/, bags/20261123/) and the result tables in docs/final/tables/.
"""
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
BAGS = os.path.join(REPO, 'bags')

INK = '#15202b'
MUTED = '#5b6b7a'
BLUE = '#1f6feb'
RED = '#c0392b'
GREEN = '#1e7a46'
ORANGE = '#c05621'
WALL = '#b7c2cc'
FILL = '#eef4fb'

plt.rcParams.update({
    'font.family': 'DejaVu Sans',
    'font.size': 17,
    'axes.titlesize': 21,
    'axes.titleweight': 'bold',
    'axes.labelsize': 18,
    'axes.labelcolor': INK,
    'axes.edgecolor': MUTED,
    'xtick.labelsize': 16,
    'ytick.labelsize': 16,
    'xtick.color': INK,
    'ytick.color': INK,
    'legend.fontsize': 16,
    'legend.frameon': False,
    'figure.facecolor': 'white',
    'axes.facecolor': 'white',
    'savefig.facecolor': 'white',
})


def save(fig, name):
    path = os.path.join(HERE, name + '.png')
    fig.savefig(path, dpi=200, bbox_inches='tight', pad_inches=0.12)
    plt.close(fig)
    print('wrote %s' % os.path.relpath(path, REPO))


def load(rel):
    with open(os.path.join(BAGS, rel)) as fh:
        return json.load(fh)


def clean(ax):
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)


def card(ax, x, y, w, h, text, color=BLUE, face=FILL, size=17, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.06',
                                linewidth=2.2, edgecolor=color, facecolor=face, zorder=2))
    ax.text(x + w / 2.0, y + h / 2.0, text, ha='center', va='center', zorder=3,
            fontsize=size, fontweight='bold' if bold else 'normal', color=INK)


def arrow(ax, p, q, color=MUTED, lw=2.4):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle='-|>', mutation_scale=22,
                                 linewidth=lw, color=color, zorder=1))


def blank(w, h):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_axis_off()
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    return fig, ax


# ------------------------------------------------------------------ 1. problem
def fig_problem():
    fig, ax = plt.subplots(figsize=(9.6, 4.0))
    ax.set_xlim(0, 20)
    ax.set_ylim(-1.9, 2.3)
    ax.set_axis_off()
    ax.add_patch(Rectangle((5.5, -1.44), 11.0, 2.88, color='#fff4e5', zorder=0))
    for y in (-1.44, 1.44):
        ax.plot([0, 20], [y, y], color=WALL, linewidth=9, solid_capstyle='butt')
    ax.text(11.0, 1.70, 'Featureless stretch: both walls are flat',
            ha='center', fontsize=18, color=ORANGE, fontweight='bold')

    for i, x in enumerate((7.0, 12.0)):
        alpha = 1.0 if i == 0 else 0.5
        for ang in np.linspace(-2.1, 2.1, 41):
            dx, dy = np.cos(ang), np.sin(ang)
            r = 9.0 if abs(dy) < 1e-6 else min(9.0, 1.44 / abs(dy))
            ax.plot([x, x + r * dx], [0, r * dy], color=BLUE, linewidth=1.0,
                    alpha=0.26 * alpha, zorder=1)
        ax.add_patch(Rectangle((x - 0.55, -0.22), 1.1, 0.44, color=INK, alpha=alpha,
                               zorder=3))
        ax.text(x, -0.62, 'position %d' % (i + 1), ha='center', fontsize=16,
                color=INK, alpha=alpha, zorder=4,
                bbox=dict(boxstyle='round,pad=0.15', facecolor='white', edgecolor='none'))

    ax.annotate('', xy=(12.0, 0.95), xytext=(7.0, 0.95),
                arrowprops=dict(arrowstyle='<->', color=RED, linewidth=2.6))
    ax.text(9.5, 1.10, '5 m apart', ha='center', fontsize=17, color=RED, fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.18', facecolor='white', edgecolor='none'))
    ax.text(10.0, -1.80,
            'The laser scanner sees almost the same picture at both spots,\n'
            'so the car cannot tell how far down the corridor it is.',
            ha='center', va='top', fontsize=18, color=INK)
    save(fig, 'en01_problem')


# --------------------------------------------------------------------- 2. idea
def fig_idea():
    """Confidence -> speed multiplier, from src/conf_speed/config/v_ref.yaml f_of_c."""
    pts = [(0.0, 0.5), (0.3, 0.5), (0.7, 1.0), (1.0, 1.0)]
    v_base, v_min, v_max = 0.45, 0.30, 0.60
    c = np.linspace(0, 1, 400)
    f = np.interp(c, [p[0] for p in pts], [p[1] for p in pts])
    v = np.clip(f * v_base, v_min, v_max)
    fig, ax = plt.subplots(figsize=(8.8, 4.6))
    ax.fill_between([0, 0.3], 0, 0.55, color='#fdecea', zorder=0)
    ax.fill_between([0.7, 1.0], 0, 0.55, color='#e9f6ee', zorder=0)
    ax.plot(c, v, color=BLUE, linewidth=5, solid_capstyle='round', zorder=3)
    ax.text(0.15, 0.51, 'not sure\nwhere I am', ha='center', va='top', fontsize=17,
            color=RED, fontweight='bold')
    ax.text(0.85, 0.20, 'confident', ha='center', fontsize=17, color=GREEN,
            fontweight='bold')
    ax.scatter([0.15, 0.85], [v_min, v_base], s=170, color=BLUE, zorder=4)
    ax.annotate('0.30 m/s', xy=(0.15, v_min), xytext=(0.30, 0.26), fontsize=17,
                color=INK, fontweight='bold',
                arrowprops=dict(arrowstyle='-|>', color=INK, linewidth=2))
    ax.annotate('0.45 m/s', xy=(0.85, v_base), xytext=(0.52, 0.49), fontsize=17,
                color=INK, fontweight='bold',
                arrowprops=dict(arrowstyle='-|>', color=INK, linewidth=2))
    ax.set_xlabel('Confidence in its own position  (0 = lost, 1 = sure)')
    ax.set_ylabel('Target speed (m/s)')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 0.55)
    clean(ax)
    save(fig, 'en02_idea')


# ------------------------------------------------------------------- 3. system
def fig_system():
    fig, ax = blank(10.4, 4.4)
    boxes = [
        ('Laser\nscanner', BLUE),
        ('Position\nestimator', BLUE),
        ('Confidence\n0 - 1', ORANGE),
        ('Target\nspeed', ORANGE),
        ('Controller\nplans 1 s ahead', GREEN),
        ('Motor and\nsteering', GREEN),
    ]
    w, h, gap = 0.150, 0.30, 0.018
    y = 0.46
    for i, (text, color) in enumerate(boxes):
        x = 0.008 + i * (w + gap)
        card(ax, x, y, w, h, text, color=color, size=13)
        if i:
            arrow(ax, (x - gap + 0.004, y + h / 2.0), (x - 0.004, y + h / 2.0))
    card(ax, 0.30, 0.06, 0.40, 0.19,
         'Safety stop watches the raw, un-blinded scan', color=RED, face='#fdecea', size=16)
    arrow(ax, (0.50, 0.25), (0.50, 0.44), color=RED)
    ax.text(0.5, 0.90, 'One number - the target speed - is the only thing we change',
            ha='center', fontsize=18, color=INK, fontweight='bold')
    save(fig, 'en03_system')


# -------------------------------------------------------------------- 4. track
def fig_track():
    """Zones from src/conf_speed/config/course.yaml zone_presets.straight_remapped."""
    zones = [('Speed up', 0.0, 6.87, '#e8eef5'),
             ('Blinded', 7.87, 14.07, '#ffe9d6'),
             ('Recover', 14.07, 17.57, '#e8eef5'),
             ('Stop', 17.57, 22.05, '#e9f6ee')]
    fig, ax = plt.subplots(figsize=(10.4, 3.8))
    ax.set_xlim(-1.6, 22.6)
    ax.set_ylim(-3.3, 3.3)
    ax.set_axis_off()
    for y in (-1.4375, 1.4375):
        ax.plot([-1.6, 22.6], [y, y], color=WALL, linewidth=9, solid_capstyle='butt')
    for name, a, b, color in zones:
        ax.add_patch(Rectangle((a, -1.4375), b - a, 2.875, color=color, zorder=0))
        ax.plot([a, a], [-1.4375, 1.4375], color='white', linewidth=2, zorder=1)
        ax.text((a + b) / 2.0, 0.0, name, ha='center', va='center', fontsize=17,
                fontweight='bold', color=INK, zorder=3)
        dy = -1.95 if zones.index((name, a, b, color)) % 2 == 0 else -2.45
        ax.text((a + b) / 2.0, dy, '%.1f - %.1f m' % (a, b), ha='center', fontsize=14,
                color=MUTED)
    ax.add_patch(Rectangle((-1.77, -0.27), 0.9, 0.54, color=INK, zorder=4))
    ax.text(-1.3, -0.75, 'start', ha='center', fontsize=15, color=INK)
    arrow(ax, (0.6, 1.95), (6.0, 1.95), color=BLUE, lw=3)
    ax.text(3.3, 2.15, 'one-way run', ha='center', fontsize=16, color=BLUE)
    ax.annotate('', xy=(22.6, -3.05), xytext=(-1.6, -3.05),
                arrowprops=dict(arrowstyle='<->', color=MUTED, linewidth=1.6))
    ax.text(10.5, 2.90, 'Straight corridor, 2.875 m wide', ha='center', fontsize=18,
            color=INK, fontweight='bold')
    save(fig, 'en04_track')


# --------------------------------------------------------------------- 5. mask
def fig_mask():
    """L0 / L2 beam pattern from src/conf_speed/config/scan_mask.yaml (+-0.8 rad, 30 % drop)."""
    rng = np.random.RandomState(42)
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.6))
    angles = np.linspace(-2.356, 2.356, 121)
    for ax, (title, level) in zip(axes, [('L0  normal', 'L0'), ('L2  blinded', 'L2')]):
        ax.set_aspect('equal')
        ax.set_xlim(-3.2, 3.2)
        ax.set_ylim(-2.60, 3.75)
        ax.set_axis_off()
        keep = np.ones(angles.size, dtype=bool)
        if level == 'L2':
            cone = np.abs(angles) <= 0.8
            keep[cone] = False
            outside = np.where(~cone)[0]
            keep[outside[rng.rand(outside.size) < 0.30]] = False
        for ang, ok in zip(angles, keep):
            r = 3.0
            color = BLUE if ok else '#e3e7eb'
            ax.plot([0, r * np.sin(ang)], [0, r * np.cos(ang)], color=color,
                    linewidth=1.5 if ok else 1.0, alpha=0.75 if ok else 0.9, zorder=1)
        ax.add_patch(Circle((0, 0), 0.22, color=INK, zorder=3))
        ax.set_title(title, color=INK if level == 'L0' else ORANGE)
        ax.text(0, -2.45, '%d %% of the beams usable' % round(100.0 * keep.sum() / angles.size),
                ha='center', fontsize=16, color=MUTED)
    axes[1].add_patch(FancyBboxPatch((-0.95, 3.00), 1.9, 0.5,
                                     boxstyle='round,pad=0.06,rounding_size=0.1',
                                     linewidth=2, edgecolor=RED, facecolor='white', zorder=4))
    axes[1].text(0, 3.25, 'front view taped', ha='center', va='center', fontsize=15,
                 color=RED, fontweight='bold', zorder=5)
    fig.suptitle('We blind the scanner on purpose: 581 of 1081 beams removed (53.7 %)',
                 fontsize=18, fontweight='bold', color=INK, y=1.02)
    save(fig, 'en05_mask')


# ---------------------------------------------------------------- 6. confidence
def fig_confidence():
    """Mapping bounds from src/conf_speed/config/confidence.yaml."""
    fig = plt.figure(figsize=(10.2, 4.4))
    gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.25], wspace=0.28)

    ax = fig.add_subplot(gs[0])
    ax.set_aspect('equal')
    ax.set_xlim(-0.42, 0.42)
    ax.set_ylim(-0.42, 0.42)
    ax.set_axis_off()
    ax.add_patch(Ellipse((0, 0), 0.16, 0.07, color=GREEN, alpha=0.30, zorder=1))
    ax.add_patch(Ellipse((0, 0), 0.62, 0.22, facecolor='none', edgecolor=RED,
                         linewidth=3, linestyle='--', zorder=2))
    ax.scatter([0], [0], s=140, color=INK, zorder=3)
    ax.text(0, 0.30, 'small = sure', ha='center', fontsize=16, color=GREEN, fontweight='bold')
    ax.text(0, -0.36, 'big = unsure', ha='center', fontsize=16, color=RED, fontweight='bold')
    ax.set_title('How unsure the estimator is')

    ax2 = fig.add_subplot(gs[1])
    s = np.linspace(0.0, 0.40, 300)
    score = np.clip((0.30 - s) / (0.30 - 0.05), 0.0, 1.0)
    ax2.plot(s, score, color=BLUE, linewidth=5, solid_capstyle='round')
    ax2.axvline(0.05, color=GREEN, linewidth=2, linestyle=':')
    ax2.axvline(0.30, color=RED, linewidth=2, linestyle=':')
    ax2.text(0.05, 1.06, '5 cm', ha='center', fontsize=15, color=GREEN)
    ax2.text(0.30, 1.06, '30 cm', ha='center', fontsize=15, color=RED)
    ax2.set_xlabel('Size of the uncertainty ellipse (m)')
    ax2.set_ylabel('Confidence')
    ax2.set_ylim(-0.04, 1.12)
    ax2.set_xlim(0, 0.40)
    clean(ax2)
    ax2.set_title('turned into one number')
    save(fig, 'en06_confidence')


# --------------------------------------------------------------------- 7. rules
def fig_rules():
    """The three frozen pass conditions, config/phase5_criteria.yaml (tag phase5-criteria-v1)."""
    fig, ax = blank(9.8, 4.4)
    ax.text(0.5, 0.93, 'Pass marks were written down and frozen BEFORE we looked at any data',
            ha='center', fontsize=18, color=INK, fontweight='bold')
    rows = [
        ('1', 'All 6 runs must get worse when blinded'),
        ('2', 'The main number must move more than chance'),
        ('3', 'Confidence must drop by at least 0.1'),
    ]
    for i, (num, text) in enumerate(rows):
        y = 0.60 - i * 0.21
        card(ax, 0.06, y, 0.085, 0.155, num, color=BLUE, size=20)
        card(ax, 0.17, y, 0.77, 0.155, text, color=BLUE, face='white', size=17, bold=False)
    card(ax, 0.20, 0.03, 0.60, 0.10,
         'Frozen tag: phase5-criteria-v1   -   never edited afterwards',
         color=GREEN, face='#e9f6ee', size=15, bold=False)
    save(fig, 'en07_rules')


# ---------------------------------------------------------------------- 8. gain
def fig_gain():
    """Gain estimates from docs/final/tables/table01_measurements.md and table08_b0."""
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.4),
                             gridspec_kw={'width_ratios': [1.15, 1.0], 'wspace': 0.48})
    ax = axes[0]
    names = ['map\nmatch', 'tape\nmeasure', 'calibration\nrun']
    vals = [7629, 7627, 7629]
    ax.bar(names, vals, color=BLUE, width=0.56)
    ax.errorbar([1], [7627], yerr=[16], color=INK, capsize=8, linewidth=2, fmt='none')
    ax.axhline(7630, color=GREEN, linewidth=3, linestyle='--')
    ax.text(-0.45, 8050, 'we use 7630', color=GREEN, fontsize=16, fontweight='bold')
    ax.axhline(2000, color=RED, linewidth=3)
    ax.text(-0.45, 2250, 'set in the car while recording: 2000', color=RED, fontsize=15,
            fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.2', facecolor='white', edgecolor='none'))
    ax.set_ylim(0, 9600)
    ax.set_ylabel('Speed-to-motor number')
    ax.set_title('Three checks agree', fontsize=19)
    clean(ax)

    ax2 = axes[1]
    ax2.bar(['what the car\nthought', 'what it\nreally drove'], [192, 49],
            color=[RED, GREEN], width=0.5)
    ax2.text(0.0, 248, '3.8x too long', fontsize=19, color=RED,
             fontweight='bold', ha='center', va='top')
    ax2.set_ylim(0, 255)
    ax2.set_ylabel('Distance logged (m)')
    ax2.set_title('The logged distance was wrong', fontsize=19)
    clean(ax2)
    save(fig, 'en08_gain')


# -------------------------------------------------------------------- 9. result
def fig_phase5():
    d = load('corrected_replay/results/phase5.json')
    blocks = d['result']['primary']['blocks']
    hl = d['result']['primary']['hl']
    lo = d['result']['primary']['ci_low']
    hi = d['result']['primary']['ci_high']
    dr = d['result']['dynamic_range']

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.6),
                             gridspec_kw={'width_ratios': [1.25, 1.0], 'wspace': 0.42})
    ax = axes[0]
    diffs = [b['diff'] for b in blocks]
    xs = np.arange(1, len(diffs) + 1)
    colors = [RED if v > 0 else MUTED for v in diffs]
    ax.bar(xs, diffs, color=colors, width=0.6)
    ax.axhline(0, color=INK, linewidth=1.6)
    ax.set_xticks(xs)
    ax.set_xticklabels(['run %d' % i for i in xs], rotation=30, ha='right')
    ax.set_ylabel('Change (m)')
    ax.set_title('Only %d of 6 runs got worse' % sum(1 for v in diffs if v > 0),
                 color=RED, fontsize=19)
    clean(ax)

    ax2 = axes[1]
    ax2.errorbar([0], [hl], yerr=[[hl - lo], [hi - hl]], fmt='o', markersize=14,
                 color=BLUE, capsize=10, linewidth=3)
    ax2.axhline(0, color=INK, linewidth=1.6)
    ax2.set_xlim(-0.6, 0.6)
    ax2.set_xticks([])
    ax2.set_ylabel('')
    ax2.set_title('The range crosses zero', fontsize=19)
    clean(ax2)

    fig.text(0.5, -0.07,
             'Confidence change %+.3f (needed -0.100)   ->   verdict: %s, all 3 conditions failed'
             % (dr['hl'], d['result']['verdict']),
             ha='center', fontsize=19, color=RED, fontweight='bold')
    save(fig, 'en09_phase5')


# -------------------------------------------------------------------- 10. checks
def fig_checks():
    """Six verification items, docs/final/tables/table05_verification.md."""
    fig, ax = blank(9.8, 4.6)
    ax.text(0.5, 0.94, 'Six checks: is the surprising result just a bug?',
            ha='center', fontsize=19, color=INK, fontweight='bold')
    items = ['Axis directions', 'Formula for the spread', 'Beams really removed',
             'Blinding strong enough', 'Number of particles', 'Replay inputs']
    for i, text in enumerate(items):
        col, row = i % 2, i // 2
        x = 0.05 + col * 0.48
        y = 0.60 - row * 0.21
        card(ax, x, y, 0.33, 0.16, text, color=GREEN, face='white', size=15, bold=False)
        ax.text(x + 0.385, y + 0.08, 'OK', ha='center', va='center', fontsize=18,
                color=GREEN, fontweight='bold', zorder=4)
    card(ax, 0.06, 0.02, 0.88, 0.12,
         'No bug. The blinding worked - the number simply did not react.',
         color=ORANGE, face='#ffe9d6', size=16)
    save(fig, 'en10_checks')


# --------------------------------------------------------------------- 11. cause
def fig_cause():
    c = load('corrected_replay/cause_analysis/cause_analysis.json')
    med = c['level_medians']
    levels = ['L0', 'L2', 'L2F', 'L2R']
    labels = ['normal', 'front +\nrandom', 'front\nonly', 'random\nonly']
    fig, axes = plt.subplots(1, 3, figsize=(11.0, 4.4), sharex=True,
                             gridspec_kw={'wspace': 0.32})
    series = [('sigma_along', 'Forward', RED), ('sigma_cross', 'Sideways', BLUE),
              ('sigma_yaw', 'Heading', BLUE)]
    for ax, (key, title, color) in zip(axes, series):
        vals = [med[key][lv] for lv in levels]
        ax.bar(labels, vals, color=[MUTED] + [color] * 3, width=0.62)
        ax.axhline(vals[0], color=MUTED, linestyle='--', linewidth=2)
        ax.set_title(title, color=color)
        ax.tick_params(axis='x', labelsize=13)
        clean(ax)
    axes[0].set_ylabel('Reported uncertainty')
    axes[0].text(0.5, 0.92, 'flat - no reaction', transform=axes[0].transAxes,
                 ha='center', fontsize=16, color=RED, fontweight='bold')
    fig.suptitle('A straight corridor carries almost no forward information to begin with',
                 fontsize=18, fontweight='bold', color=INK, y=1.03)
    save(fig, 'en11_cause')


# --------------------------------------------------------------- 12. feasibility
def fig_feasibility():
    c = load('corrected_replay/cause_analysis/cause_analysis.json')
    reach = {r['channel']: r for r in c['confidence_reach']}
    rows = c['feasibility']['rows']
    l2 = [r for r in rows if r['level'] == 'L2'][0]
    margin = c['feasibility']['lateral_margin']
    lat = l2['lat_from_d_sigma_yaw']

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.4),
                             gridspec_kw={'width_ratios': [1.0, 1.05], 'wspace': 0.42})
    ax = axes[0]
    names = ['sideways\nsignal', 'heading\nsignal']
    vals = [reach['sigma_cross -> score_xy']['d_score'],
            reach['sigma_yaw -> score_yaw']['d_score']]
    ax.bar(names, vals, color=BLUE, width=0.5)
    ax.axhline(0.1, color=RED, linewidth=3, linestyle='--')
    ax.text(-0.45, 0.112, 'needed 0.10', color=RED, fontsize=16, fontweight='bold')
    for i, v in enumerate(vals):
        ax.text(i, v + 0.004, '%.3f' % v, ha='center', fontsize=17, fontweight='bold',
                color=INK)
    ax.set_ylim(0, 0.135)
    ax.set_ylabel('Confidence it would move')
    ax.set_title('Best case is still too small', fontsize=19)
    clean(ax)

    ax2 = axes[1]
    ax2.barh(['room to\nspare', 'what the\nsignal buys'], [margin, lat],
             color=[GREEN, RED], height=0.45)
    ax2.set_xlim(0, 1.45)
    ax2.text(lat + 0.10, 1, '%.1f cm  (a hair of steering)' % (lat * 100),
             fontsize=18, color=RED, fontweight='bold', va='center')
    ax2.text(margin - 0.04, 0, '%.2f m' % margin, fontsize=19, color='white',
             fontweight='bold', va='center', ha='right')
    ax2.set_xlabel('Sideways distance (m)')
    ax2.set_title('0.5 cm of steering, 1 m of room', fontsize=19)
    clean(ax2)
    save(fig, 'en12_feasibility')


# ------------------------------------------------------------------ 13. decision
def fig_decision():
    fig, ax = blank(9.8, 4.2)
    card(ax, 0.03, 0.52, 0.27, 0.30, 'The signal\nis too weak', color=ORANGE,
         face='#ffe9d6', size=18)
    card(ax, 0.365, 0.52, 0.27, 0.30, 'Our frozen rule\nsays stop', color=BLUE, size=18)
    card(ax, 0.70, 0.52, 0.27, 0.30, 'So we stopped\nand said why', color=GREEN,
         face='#e9f6ee', size=18)
    arrow(ax, (0.305, 0.67), (0.360, 0.67))
    arrow(ax, (0.640, 0.67), (0.695, 0.67))
    ax.text(0.5, 0.33, 'We did not run the speed comparison.',
            ha='center', fontsize=20, color=INK, fontweight='bold')
    ax.text(0.5, 0.15, 'Changing the pass marks after seeing the data would have\n'
                       'produced a nicer-looking but meaningless result.',
            ha='center', fontsize=17, color=MUTED)
    save(fig, 'en13_decision')


# ----------------------------------------------------------------------- 14. mpc
def fig_mpc():
    fig, ax = plt.subplots(figsize=(10.2, 4.2))
    ax.set_xlim(-0.5, 2.6)
    ax.set_ylim(-1.75, 2.35)
    ax.set_axis_off()
    for y in (-1.4375, 1.4375):
        ax.plot([-0.5, 2.6], [y, y], color=WALL, linewidth=9, solid_capstyle='butt')
    ax.plot([-0.5, 2.6], [0, 0], color=MUTED, linewidth=2, linestyle='--')
    ax.text(2.55, 0.10, 'centre line', fontsize=15, color=MUTED, ha='right')

    s = np.linspace(0, 0.66, 21)
    plan = -0.33 * np.exp(-s / 0.22) + 0.33 * np.exp(-0.66 / 0.22)
    ax.plot(0.6 + s, plan, color=BLUE, linewidth=4, zorder=3)
    ax.scatter(0.6 + s, plan, s=42, color=BLUE, zorder=4)
    ax.add_patch(Rectangle((0.6 - 0.33, plan[0] - 0.135), 0.33, 0.27, color=INK, zorder=5))
    ax.annotate('', xy=(1.26, -0.95), xytext=(0.6, -0.95),
                arrowprops=dict(arrowstyle='<->', color=GREEN, linewidth=2.6))
    ax.text(0.93, -1.25, '0.66 m = 1 second ahead', ha='center', fontsize=17,
            color=GREEN, fontweight='bold')
    ax.text(1.05, 2.15, '20 steps, 50 ms apart, recomputed 20 times a second',
            ha='center', fontsize=18, color=INK, fontweight='bold')
    ax.text(1.05, 1.75, 'it picks the steering that brings it back to the centre line',
            ha='center', fontsize=16, color=MUTED)
    save(fig, 'en14_mpc')


# ------------------------------------------------------------------------ 15. b0
def fig_b0():
    """Three B0 runs, bags/20261123/b0_check_201_203.json + table08_b0.md."""
    runs = ['run 1', 'run 2', 'run 3']
    speed = [0.411, 0.421, 0.442]
    dist = [18.015, 17.858, 17.918]
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4), gridspec_kw={'wspace': 0.3})
    ax = axes[0]
    ax.bar(runs, speed, color=GREEN, width=0.5)
    ax.axhline(0.45, color=BLUE, linewidth=3, linestyle='--')
    ax.text(-0.42, 0.475, 'asked for 0.45 m/s', color=BLUE, fontsize=16,
            fontweight='bold')
    ax.set_ylim(0, 0.56)
    ax.set_ylabel('Average speed (m/s)')
    ax.set_title('It held the speed')
    clean(ax)

    ax2 = axes[1]
    ax2.axhspan(17.57, 22.05, color='#e9f6ee', zorder=0)
    ax2.text(1.0, 20.0, 'allowed stopping zone', ha='center', fontsize=16, color=GREEN,
             fontweight='bold')
    ax2.bar(runs, dist, color=GREEN, width=0.5, zorder=2)
    ax2.set_ylim(0, 23.5)
    ax2.set_ylabel('Distance driven (m)')
    ax2.set_title('and stopped where it should')
    clean(ax2)
    fig.suptitle('The controller passed its own real-car check, 3 runs out of 3',
                 fontsize=18, fontweight='bold', color=INK, y=1.10)
    save(fig, 'en15_b0')


# ---------------------------------------------------------------------- 16. estop
def fig_estop():
    """Run 204, bags/20261123/b0_check_204.json + table08_b0.md 8-3."""
    fig, ax = plt.subplots(figsize=(10.2, 4.2))
    t = np.linspace(0, 20, 400)
    v = np.where(t < 8.2, 0.45, 0.0)
    ax.plot(t, v, color=GREEN, linewidth=4)
    ax.axvline(8.2, color=RED, linewidth=3)
    ax.axvspan(8.2, 20, color='#fdecea', zorder=0)
    ax.annotate('a person puts a box\nin front of the car', xy=(8.2, 0.30),
                xytext=(9.2, 0.43), fontsize=17, color=RED, fontweight='bold',
                va='top', arrowprops=dict(arrowstyle='-|>', color=RED, linewidth=2))
    ax.text(14.1, 0.07, 'stays stopped - only a\nhuman can release it',
            fontsize=16, color=RED, ha='center')
    ax.set_xlabel('Time (s)')
    ax.set_ylabel('Commanded speed (m/s)')
    ax.set_ylim(-0.03, 0.52)
    ax.set_xlim(0, 20)
    clean(ax)
    ax.set_title('Emergency stop latches and does not let go')
    save(fig, 'en16_estop')


# --------------------------------------------------------------------- 17. impact
def fig_impact():
    fig, ax = blank(9.8, 4.2)
    ax.text(0.5, 0.90, 'Knowing WHEN to trust your own position is a safety feature',
            ha='center', fontsize=19, color=INK, fontweight='bold')
    items = [('Tunnels and\nparking garages', BLUE),
             ('Long blank\nwarehouse aisles', BLUE),
             ('Any robot that loses\nsight of landmarks', BLUE)]
    for i, (text, color) in enumerate(items):
        card(ax, 0.025 + i * 0.325, 0.45, 0.30, 0.30, text, color=color, size=15)
    ax.text(0.5, 0.26, 'And: a negative result, reported honestly, is still a result.',
            ha='center', fontsize=18, color=GREEN, fontweight='bold')
    ax.text(0.5, 0.10, 'We learned more from the cause analysis than a passing number\n'
                       'would have told us.', ha='center', fontsize=16, color=MUTED)
    save(fig, 'en17_impact')


# ----------------------------------------------------------------------- 18. next
def fig_next():
    fig, ax = blank(9.8, 4.0)
    ax.text(0.5, 0.90, 'Give the test a fair chance to succeed', ha='center',
            fontsize=19, color=INK, fontweight='bold')
    items = ['A narrower,\ncurvier course', 'Stronger\nblinding',
             'A true position\nto compare against']
    for i, text in enumerate(items):
        card(ax, 0.025 + i * 0.325, 0.44, 0.30, 0.32, text, color=BLUE, size=15)
    ax.text(0.5, 0.22, 'Thank you.', ha='center', fontsize=24, color=INK,
            fontweight='bold')
    save(fig, 'en18_next')


# ------------------------------------------------------------------- 19. QR
def fig_qr():
    """GitHub 저장소 QR. 영상 URL은 아직 없어서(TODO) 자리 표시만 둔다."""
    url = 'https://github.com/wjchoi777/f1tenth_ws'
    try:
        import qrcode
    except ImportError:
        print('qrcode 모듈 없음 -> QR 건너뜀 (pip install qrcode)')
        return
    img = qrcode.QRCode(box_size=10, border=2)
    img.add_data(url)
    img.make(fit=True)
    fig, ax = plt.subplots(figsize=(3.2, 3.6))
    ax.set_axis_off()
    ax.imshow(np.array(img.make_image(fill_color='black', back_color='white')),
              cmap='gray', interpolation='nearest')
    ax.set_title('Code and data', fontsize=16, color=INK, pad=10)
    fig.text(0.5, 0.025, 'github.com/wjchoi777/f1tenth_ws', ha='center', fontsize=11,
             color=MUTED)
    save(fig, 'en19_qr_github')


def main():
    fig_problem()
    fig_idea()
    fig_system()
    fig_track()
    fig_mask()
    fig_confidence()
    fig_rules()
    fig_gain()
    fig_phase5()
    fig_checks()
    fig_cause()
    fig_feasibility()
    fig_decision()
    fig_mpc()
    fig_b0()
    fig_estop()
    fig_impact()
    fig_next()
    fig_qr()


if __name__ == '__main__':
    main()
