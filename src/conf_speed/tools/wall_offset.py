#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""입력 bag의 /scan_raw(없으면 /scan)에서 scan마다 벽 맞춤 측면 오프셋을 구해 CSV로 낸다(분석 전용).

예) python tools/wall_offset.py ~/bags/base_20261120_101500.bag --out /tmp/wall.csv

masking 레벨과 무관한 값이라 입력 bag마다 한 번만 계산하면 된다. analyze_replay.py가 이 CSV를 캐시로 쓴다.
주행 거리는 bag의 /odom으로 trial_distance와 같은 방식(DistanceAccumulator)으로 다시 계산한다.
"""
from __future__ import division, print_function

import argparse
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.course import load_course  # noqa: E402
from conf_speed.lateral import feature_stations, wall_offset  # noqa: E402
from conf_speed.trial import DistanceAccumulator, load_yaml  # noqa: E402

FIELDS = ['t', 's', 'ok', 'reason', 'offset', 'yaw', 'width', 'left_inliers', 'right_inliers',
          'left_rms', 'right_rms']


def load_setup(config_dir):
    """분석 설정. 재생 실행의 config 사본 폴더를 주면 그때 값으로 다시 계산할 수 있다."""
    lat = load_yaml(os.path.join(config_dir, 'lateral.yaml'))
    course = load_course(os.path.join(config_dir, 'course.yaml'))
    trial = load_yaml(os.path.join(config_dir, 'trial.yaml'))
    bringup = load_yaml(os.path.join(config_dir, 'car_bringup.yaml'))['laser_static_tf']
    lat['expected_width'] = course['corridor']['width']
    heading = course['corridor']['heading']
    margin = lat['feature_margin']
    feats = feature_stations(lat['features'], course['start_pose'], heading)
    for f in feats:
        f['station'] = [f['station'][0] - margin, f['station'][1] + margin]
    return dict(lat=lat, features=feats, distance=trial['distance'],
                laser=(bringup['x'], bringup['y'], bringup['yaw']))


def compute(bag_path, setup, scan_candidates=('/scan_raw', '/scan')):
    import rosbag
    d = setup['distance']
    acc = DistanceAccumulator(d['max_step_m'], d['min_speed'])
    rows = []
    with rosbag.Bag(bag_path) as bag:
        topics = bag.get_type_and_topic_info().topics
        scan_topic = next((t for t in scan_candidates if t in topics), None)
        if scan_topic is None:
            raise RuntimeError('no scan topic in %s' % bag_path)
        for topic, msg, t in bag.read_messages(topics=[scan_topic, d['odom_topic']]):
            if topic == d['odom_topic']:
                p = msg.pose.pose.position
                acc.update(p.x, p.y, msg.twist.twist.linear.x)
                continue
            scan = dict(ranges=msg.ranges, angle_min=msg.angle_min, angle_increment=msg.angle_increment,
                        range_min=msg.range_min, range_max=msg.range_max)
            res, reason = wall_offset(scan, setup['laser'], setup['lat'], acc.s, setup['features'])
            row = dict(t=msg.header.stamp.to_sec(), s=acc.s, ok=int(res is not None), reason=reason or '')
            if res is not None:
                row.update(offset=res['offset'], yaw=res['yaw'], width=res['width'],
                           left_inliers=res['left']['inliers'], right_inliers=res['right']['inliers'],
                           left_rms=res['left']['rms'], right_rms=res['right']['rms'])
            rows.append(row)
    return rows


def write_csv(rows, path):
    with open(path, 'w') as stream:
        w = csv.DictWriter(stream, FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow(dict((k, r.get(k, '')) for k in FIELDS))


def read_csv(path):
    rows = []
    with open(path) as stream:
        for r in csv.DictReader(stream):
            row = dict(t=float(r['t']), s=float(r['s']), ok=int(r['ok']), reason=r['reason'])
            if row['ok']:
                row['offset'] = float(r['offset'])
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bag')
    parser.add_argument('--out', required=True)
    parser.add_argument('--config-dir', default=os.path.join(PKG, 'config'))
    args = parser.parse_args()
    rows = compute(args.bag, load_setup(args.config_dir))
    write_csv(rows, args.out)
    ok = sum(r['ok'] for r in rows)
    print('%d scans, %d fitted (%.1f%%) -> %s' % (len(rows), ok, 100.0 * ok / max(len(rows), 1), args.out))


if __name__ == '__main__':
    main()
