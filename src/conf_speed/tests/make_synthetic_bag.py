#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""재생 도구 연결 점검용 합성 bag. 맵을 레이 캐스팅해 직선 코스를 일정 속도로 지나는 scan과 오도메트리를 만든다.

예) python tests/make_synthetic_bag.py /tmp/synth.bag --speed 1.0

**도구가 끝까지 도는지(토픽, TF, 트리거, 기록, 분석) 확인하는 용도로만 쓴다.**
맵과 똑같은 깨끗한 scan이라 실제 라이다·오도메트리와 다르다. 여기서 나온 Quality 숫자는 결과로 쓰지 않는다.
실차 trial bag처럼 실차 AMCL의 map->odom을 /tf에 일부러 넣는다(tf_filter가 빼는지 보려고).
"""
from __future__ import division, print_function

import argparse
import math
import os
import sys

import numpy as np
import rosbag
import rospy
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from tf2_msgs.msg import TFMessage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'src'))
from conf_speed.course import GridMap, load_course  # noqa: E402
from conf_speed.trial import load_yaml  # noqa: E402


def tf(parent, child, stamp, x, y, yaw):
    t = TransformStamped()
    t.header.stamp = stamp
    t.header.frame_id = parent
    t.child_frame_id = child
    t.transform.translation.x = x
    t.transform.translation.y = y
    t.transform.rotation.z = math.sin(yaw / 2.0)
    t.transform.rotation.w = math.cos(yaw / 2.0)
    return t


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out')
    parser.add_argument('--speed', type=float, default=1.0)
    parser.add_argument('--still', type=float, default=3.0, help='출발 전 정지 시간(s)')
    parser.add_argument('--beams', type=int, default=1081)
    parser.add_argument('--end', type=float, help='이 거리에서 멈춘다(기본: 정지 구간 끝). check_bags 실패 점검용')
    args = parser.parse_args()
    course = load_course(os.path.join(ROOT, 'config', 'course.yaml'))
    laser = load_yaml(os.path.join(ROOT, 'config', 'car_bringup.yaml'))['laser_static_tf']
    grid = GridMap(os.path.join(ROOT, course['map']['yaml']))
    occ, free = grid.occupancy()
    blocked = ~free
    x0, y0, h = course['start_pose']
    end_s = args.end if args.end is not None else course['zones']['stop'][1]
    fov, max_r, step = 4.7124, 8.0, 0.025
    angles = -fov / 2 + np.arange(args.beams) * fov / (args.beams - 1)
    radii = np.arange(0.05, max_r, step)
    t0 = 1000.0
    drive_t = end_s / args.speed
    total = args.still + drive_t + 2.0

    def pose_at(t):
        s = min(max(t - args.still, 0.0) * args.speed, end_s)
        v = args.speed if 0 < t - args.still < drive_t else 0.0
        return s, v

    with rosbag.Bag(args.out, 'w') as bag:
        st = rospy.Time(t0)
        # 실차 static TF 발행자처럼 latch로 기록한다. 그래야 재생 때 늦게 붙은 구독자(AMCL)도 받는다.
        static = TFMessage(transforms=[tf('base_link', 'laser', st, laser['x'], laser['y'], laser['yaw'])])
        header = dict(topic='/tf_static', type=static._type, md5sum=static._md5sum,
                      message_definition=static._full_text, callerid='/synthetic', latching='1')
        bag.write('/tf_static', static, st, connection_header=header)
        # odom 원점 = 출발점. map->odom은 실차 AMCL이 낸 것처럼 출발점 변환으로 넣는다(재생에서 빠져야 한다).
        for k in range(int(total * 50)):
            t = k / 50.0
            stamp = rospy.Time(t0 + t)
            s, v = pose_at(t)
            o = Odometry()
            o.header.stamp = stamp
            o.header.frame_id = 'odom'
            o.child_frame_id = 'base_link'
            o.pose.pose.position.x = s
            o.pose.pose.orientation.w = 1.0
            o.twist.twist.linear.x = v
            bag.write('/odom', o, stamp)
            msgs = [tf('odom', 'base_link', stamp, s, 0.0, 0.0)]
            if k % 10 == 0:
                msgs.append(tf('map', 'odom', stamp, x0, y0, h))
            bag.write('/tf', TFMessage(transforms=msgs), stamp)
        for k in range(int(total * 40)):
            t = k / 40.0
            stamp = rospy.Time(t0 + t)
            s, unused = pose_at(t)
            bx, by = x0 + s * math.cos(h), y0 + s * math.sin(h)
            lx, ly = bx + laser['x'] * math.cos(h), by + laser['x'] * math.sin(h)
            a = h + laser['yaw'] + angles
            px = lx + np.outer(np.cos(a), radii)
            py = ly + np.outer(np.sin(a), radii)
            cols = np.floor((px - grid.ox) / grid.res).astype(int)
            rows = grid.height - 1 - np.floor((py - grid.oy) / grid.res).astype(int)
            inside = (cols >= 0) & (cols < grid.width) & (rows >= 0) & (rows < grid.height)
            hit = np.zeros_like(inside)
            hit[inside] = blocked[rows[inside], cols[inside]]
            first = np.where(hit.any(axis=1), hit.argmax(axis=1), -1)
            ranges = np.where(first >= 0, radii[np.maximum(first, 0)], np.inf)
            scan = LaserScan()
            scan.header.stamp = stamp
            scan.header.frame_id = 'laser'
            scan.angle_min, scan.angle_max = -fov / 2, fov / 2
            scan.angle_increment = fov / (args.beams - 1)
            scan.scan_time = 0.025
            scan.range_min, scan.range_max = 0.02, 10.0
            scan.ranges = ranges.tolist()
            bag.write('/scan_raw', scan, stamp)
    print('wrote %s (%.1fs, end s=%.1f)' % (args.out, total, end_s))


if __name__ == '__main__':
    main()
