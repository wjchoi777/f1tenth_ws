#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""기본 bag이 재생 분석(replay_bags.py)에 쓸 수 있는지 기록 직후 점검한다. ROS master 불필요.

예) python tools/check_bags.py ~/conf_speed_trials          (Jetson, 기록 직후 현장에서)
    python tools/check_bags.py ~/f1tenth_ws/bags/*.bag       (노트북)

보는 것: 필수 토픽, scan·odom 주기, 출발 전 정지 시간, 주행 거리가 열화 구간 끝을 넘었는지,
주행 거리가 코스 길이에 비해 터무니없이 크지 않은지(gain 설정 오류), 오도메트리 점프.
Quality 값은 보지 않는다(결과를 보고 bag을 고르면 선택 편향이 생긴다). FAIL bag도 지우지 말고 이유를 기록한다.
"""
from __future__ import division, print_function

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import DistanceAccumulator, load_yaml  # noqa: E402


def find_bags(paths):
    out = []
    for p in paths:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                out += [os.path.join(base, f) for f in files if f.endswith('.bag')]
        elif p.endswith('.bag'):
            out.append(p)
    return sorted(set(out))


def check(path, cfg, course, dist_cfg):
    import rosbag
    c = cfg['bag_check']
    fails, warns = [], []
    with rosbag.Bag(path) as bag:
        topics = dict((k, v.message_count) for k, v in bag.get_type_and_topic_info().topics.items())
        start, end = bag.get_start_time(), bag.get_end_time()
        dur = max(end - start, 1e-9)
        scan = next((t for t in cfg['scan_candidates'] if topics.get(t)), None)
        if scan is None:
            fails.append('no scan topic (%s)' % ', '.join(cfg['scan_candidates']))
        for t in ('/odom', '/tf'):
            if not topics.get(t):
                fails.append('no %s' % t)
        if not topics.get('/tf_static'):
            warns.append('no /tf_static: replay uses car_bringup.yaml laser TF')
        acc = DistanceAccumulator(dist_cfg['max_step_m'], dist_cfg['min_speed'])
        first_move = None
        s_max = 0.0
        if topics.get('/odom'):
            for unused, msg, t in bag.read_messages(topics=['/odom']):
                p = msg.pose.pose.position
                s_max = max(s_max, acc.update(p.x, p.y, msg.twist.twist.linear.x))
                if first_move is None and abs(msg.twist.twist.linear.x) >= dist_cfg['min_speed']:
                    first_move = t.to_sec()
    scan_hz = topics.get(scan, 0) / dur if scan else 0.0
    odom_hz = topics.get('/odom', 0) / dur
    if scan and scan_hz < c['min_scan_hz']:
        fails.append('scan %.1f Hz < %.1f' % (scan_hz, c['min_scan_hz']))
    if topics.get('/odom') and odom_hz < c['min_odom_hz']:
        fails.append('odom %.1f Hz < %.1f' % (odom_hz, c['min_odom_hz']))
    still = (first_move - start) if first_move is not None else dur
    if first_move is None:
        fails.append('car never moved')
    elif still < c['min_start_still_s']:
        fails.append('moving within %.2fs of bag start (need %.1fs still)' % (still, c['min_start_still_s']))
    must = course['zones'][c['must_pass_zone']][1]
    should = course['zones'][c['should_pass_zone']][1]
    # 최대 주행 거리를 본다. 열화 구간을 한 번 다 지났으면 그 뒤 후진해도 재생 트리거는 다시 켜지지 않는다.
    if s_max < must:
        fails.append('max distance %.2f m < %s end %.2f m' % (s_max, c['must_pass_zone'], must))
    elif s_max < should:
        warns.append('max distance %.2f m < %s end %.2f m' % (s_max, c['should_pass_zone'], should))
    # 상한도 본다. 주행 거리가 코스 길이의 몇 배가 되면 gain 설정이 틀린 것이다(2026-11-20 원본 bag 192m).
    # 복도에서 실제로 더 멀리 갈 수는 있어서 느슨하게 잡는다. 근거는 replay.yaml 주석에 있다.
    limit = course['zones'][c['max_distance_zone']][1] * c['max_distance_factor']
    if s_max > limit:
        fails.append('max distance %.2f m > %.2f m (%s end x %.1f): check speed_to_erpm_gain'
                     % (s_max, limit, c['max_distance_zone'], c['max_distance_factor']))
    if acc.skipped:
        warns.append('%d odometry jumps skipped' % acc.skipped)
    return dict(path=path, ok=not fails, fails=fails, warns=warns, duration=dur, scan=scan, scan_hz=scan_hz,
                odom_hz=odom_hz, still=still, distance=s_max)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+')
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'replay.yaml'))
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    dist_cfg = load_yaml(os.path.join(PKG, 'config', 'trial.yaml'))['distance']
    bags = find_bags(args.bags)
    if not bags:
        raise SystemExit('no bag found')
    print('zones (%s): degradation %s, recovery %s' % (course['zones_preset'], course['zones']['degradation'],
                                                       course['zones']['recovery']))
    n_ok = 0
    for path in bags:
        r = check(path, cfg, course, dist_cfg)
        n_ok += r['ok']
        print('%s %s  %.1fs, %s %.1fHz, odom %.1fHz, still %.1fs, distance %.2fm' % (
            'OK  ' if r['ok'] else 'FAIL', os.path.basename(path), r['duration'], r['scan'], r['scan_hz'],
            r['odom_hz'], r['still'], r['distance']))
        for m in r['fails']:
            print('     FAIL: ' + m)
        for m in r['warns']:
            print('     warn: ' + m)
    print('%d / %d bags usable' % (n_ok, len(bags)))
    sys.exit(0 if n_ok == len(bags) else 1)


if __name__ == '__main__':
    main()
