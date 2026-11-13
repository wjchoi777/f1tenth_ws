#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AMCL 연결 검증. 컨테이너에서 실행한다.

기존에 떠 있는 sim.launch를 건드리지 않도록 ROS_MASTER_URI의 포트로 별도 master를 띄운다.
예) ROS_MASTER_URI=http://localhost:11312 python src/conf_speed/tests/verify_amcl.py

roscore는 한 번만 띄우고, 레벨마다 sim.launch를 새로 띄워 AMCL 상태가 이전 실행에 오염되지 않게 하고,
키보드 채널로 같은 직진 명령을 준 뒤 /amcl_pose와 /gt_pose를 기록한다.
/gt_pose는 이 검증에서만 쓰며 제어 로직에는 쓰지 않는다.
"""
import argparse
import json
import math
import os
import signal
import subprocess
import threading
import time
import urlparse

import rosgraph
import rospy
import tf2_ros
import yaml
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from std_msgs.msg import String


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def angle_diff(a, b):
    return math.atan2(math.sin(a - b), math.cos(a - b))


def wait_for(predicate, timeout, message):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise AssertionError(message)


def check_graph():
    # AMCL이 /scan_loc만 구독하는지 master에 등록된 구독 관계로 확인한다.
    master = rosgraph.Master('/verify_amcl')

    def amcl_topics():
        unused, subscribers, unused2 = master.getSystemState()
        return sorted(topic for topic, nodes in subscribers if '/amcl' in nodes)
    # 노드가 늘어 AMCL 기동이 늦을 수 있으므로 구독이 생길 때까지 기다린다.
    wait_for(lambda: '/scan_loc' in amcl_topics(), 30, 'AMCL did not subscribe /scan_loc')
    subscribed = amcl_topics()
    assert '/scan_loc' in subscribed, subscribed
    assert '/scan' not in subscribed and '/scan_raw' not in subscribed, subscribed
    sim_map_frame = rospy.get_param('/f1tenth_simulator/map_frame')
    assert sim_map_frame == 'odom', sim_map_frame
    return subscribed


def check_tf(buffer):
    # base_link의 부모가 하나(odom)이고, map->odom은 AMCL만 발행하는지 확인한다.
    wait_for(lambda: buffer.can_transform('map', 'laser', rospy.Time(0)), 15, 'No map->laser TF')
    frames = yaml.safe_load(buffer.all_frames_as_yaml())
    tree = dict((name, dict(parent=info['parent'], broadcaster=info['broadcaster']))
                for name, info in frames.items() if name in ('odom', 'base_link', 'laser'))
    assert tree['odom']['parent'] == 'map' and tree['odom']['broadcaster'] == '/amcl', tree
    assert tree['base_link']['parent'] == 'odom', tree
    assert tree['laser']['parent'] == 'base_link', tree
    return tree


def run_level(level, key, drive_seconds, settle_seconds):
    lock = threading.Lock()
    amcl = []
    gt = {'last': None}

    def on_gt(msg):
        # 시뮬레이터가 /gt_pose stamp를 채우지 않으므로 수신 시각으로 짝을 맞춘다(수 ms 오차).
        with lock:
            gt['last'] = msg

    def on_amcl(msg):
        with lock:
            truth = gt['last']
        if truth is None:
            return
        p = msg.pose.pose
        cov = msg.pose.covariance
        with lock:
            amcl.append(dict(
                t=rospy.get_time(),
                error_xy=math.hypot(p.position.x - truth.pose.position.x,
                                    p.position.y - truth.pose.position.y),
                error_yaw=abs(angle_diff(yaw_of(p.orientation), yaw_of(truth.pose.orientation))),
                std_x=math.sqrt(max(cov[0], 0.0)), std_y=math.sqrt(max(cov[7], 0.0)),
                std_yaw=math.sqrt(max(cov[35], 0.0)),
                gt_x=truth.pose.position.x))

    subs = [rospy.Subscriber('/gt_pose', PoseStamped, on_gt, queue_size=50),
            rospy.Subscriber('/amcl_pose', PoseWithCovarianceStamped, on_amcl, queue_size=50)]
    buffer = tf2_ros.Buffer()
    listener = tf2_ros.TransformListener(buffer)

    wait_for(lambda: gt['last'] is not None, 30, 'No /gt_pose')
    subscribed = check_graph()
    tree = check_tf(buffer)
    wait_for(lambda: key.get_num_connections() >= 2, 10, 'mux/behavior not subscribed to /key')
    time.sleep(settle_seconds)
    with lock:
        initial_updates = len(amcl)

    # 키보드 채널을 켜고 직진한다. k는 토글이라 한 번만 보낸다.
    key.publish(String(data='k'))
    time.sleep(0.5)
    key.publish(String(data='w'))
    time.sleep(drive_seconds)
    key.publish(String(data=' '))
    time.sleep(1.0)

    for sub in subs:
        sub.unregister()
    listener.unregister()
    with lock:
        samples = list(amcl)
    moving = samples[initial_updates:]
    assert len(moving) >= 10, 'Too few AMCL updates while driving: %d' % len(moving)
    span = moving[-1]['t'] - moving[0]['t']

    def stats(field):
        values = [s[field] for s in moving]
        return dict(mean=sum(values) / len(values), max=max(values), final=values[-1])

    return dict(level=level, amcl_subscribed=subscribed, tf=tree,
                updates_while_driving=len(moving),
                update_rate_hz=(len(moving) - 1) / span if span > 0 else None,
                distance_m=moving[-1]['gt_x'] - moving[0]['gt_x'],
                error_xy_m=stats('error_xy'), error_yaw_rad=stats('error_yaw'),
                std_x_m=stats('std_x'), std_y_m=stats('std_y'), std_yaw_rad=stats('std_yaw'))


def stop(process):
    # 이번 검증에서 띄운 프로세스 그룹만 회수한다.
    if process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGINT)
    deadline = time.time() + 20
    while process.poll() is None and time.time() < deadline:
        time.sleep(0.1)
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def wait_nodes_gone(names, timeout):
    master = rosgraph.Master('/verify_amcl')

    def gone():
        state = master.getSystemState()
        alive = set(n for group in state for unused, nodes in group for n in nodes)
        return not (alive & set(names))
    wait_for(gone, timeout, 'Previous launch nodes still registered')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--levels', default='L0,L2')
    parser.add_argument('--drive-seconds', type=float, default=8.0)
    parser.add_argument('--settle-seconds', type=float, default=2.0)
    args = parser.parse_args()

    uri = rosgraph.get_master_uri()
    port = urlparse.urlparse(uri).port
    if port == 11311:
        raise RuntimeError('Use a separate ROS_MASTER_URI port (e.g. 11312) to avoid the main sim')
    if rosgraph.is_master_online():
        raise RuntimeError('Existing ROS master at %s: refuse to interfere' % uri)

    core_log = open('/tmp/amcl_verify_roscore.log', 'w')
    core = subprocess.Popen(['roscore', '-p', str(port)], stdout=core_log, stderr=core_log,
                            preexec_fn=os.setsid)
    reports = []
    try:
        wait_for(rosgraph.is_master_online, 20, 'Master did not start')
        rospy.init_node('verify_amcl', anonymous=True, disable_signals=True)
        key = rospy.Publisher('/key', String, queue_size=10)
        for level in args.levels.split(','):
            log = open('/tmp/amcl_verify_%s.log' % level, 'w')
            process = subprocess.Popen(['roslaunch', 'conf_speed', 'sim.launch', 'bridge:=false',
                                        'scan_mask_level:=' + level],
                                       stdout=log, stderr=log, preexec_fn=os.setsid)
            try:
                reports.append(run_level(level, key, args.drive_seconds, args.settle_seconds))
            finally:
                stop(process)
                log.close()
            # 다음 레벨의 노드가 이전 노드와 섞이지 않도록 등록 해제를 기다린다.
            wait_nodes_gone(['/amcl', '/f1tenth_simulator', '/mux_controller'], 20)
    finally:
        rospy.signal_shutdown('verification finished')
        stop(core)
        core_log.close()
    print(json.dumps(reports, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()