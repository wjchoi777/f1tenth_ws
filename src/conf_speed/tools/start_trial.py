#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""실차 trial 1회 시작: 확인 → 주행 거리 리셋 → AMCL 초기 위치 → 기록(manifest, /trial/info) → rosbag 시작.

출발 명령(/speed_control/enable)은 넣지 않는다. 사람이 따로 내린다.
정지 후 이 터미널에서 Ctrl+C를 누르면 rosbag을 닫고 trial 목록 CSV에 한 줄을 남긴다.
car.launch가 이미 떠 있어야 한다(controller:=true, 같은 condition과 scan_mask_level).
예) python tools/start_trial.py --condition B0 --level L0 --trial 1 --placement "marker ok"
"""
from __future__ import division, print_function

import argparse
import csv
import datetime
import json
import os
import shutil
import signal
import subprocess
import sys
import time

import rosgraph
import rospy
from std_msgs.msg import Float64, String

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, 'src'))

from conf_speed.course import active_boxes, layout_name  # noqa: E402
from conf_speed.trial import load_trial_config  # noqa: E402
from conf_speed.trial_ros import (git_info, read_battery, reset_distance, reset_estop,  # noqa: E402
                                  send_initial_pose, wait_json)

CSV_FIELDS = ['trial', 'date', 'wall_start', 'wall_end', 'condition', 'level', 'layout', 'trial_dir',
              'battery_start_v', 'battery_end_v', 'initialpose_converged', 'initialpose_position_error',
              'initialpose_yaw_error', 'initialpose_std_xy', 'distance_at_end', 'placement', 'outcome',
              'note', 'git_commit', 'git_dirty', 'config_status']


def fail(message):
    print('ERROR: ' + message)
    sys.exit(1)


def existing_trials(path):
    if not os.path.isfile(path):
        return set()
    with open(path) as f:
        return set(row['trial'] for row in csv.DictReader(f))


def check_setup(cfg, args):
    # 조건과 레벨이 launch 설정과 다르면 기록이 틀어지므로 리셋 전에 멈춘다.
    t = cfg['tools']
    mask = wait_json(t['scan_mask_state_topic'], 5.0)
    if mask is None:
        fail('no %s (is car.launch running?)' % t['scan_mask_state_topic'])
    if mask.get('mode') == 'segment':
        # segment 모드는 출발 때 L0이고 열화 구간에서만 trial 레벨이 된다. 그래서 트리거의 active 레벨을 본다.
        trig = wait_json(t['trigger_state_topic'], 5.0)
        if trig is None:
            fail('no %s (car.launch mask_mode:=segment needs distance_trigger)' % t['trigger_state_topic'])
        if trig['active_level'] != args.level:
            fail('distance_trigger active level is %s, not %s' % (trig['active_level'], args.level))
    elif mask['level'] != args.level:
        fail('scan_mask level is %s, not %s' % (mask['level'], args.level))
    ctrl = wait_json(t['controller_state_topic'], 5.0)
    if ctrl is None:
        if not args.no_controller:
            fail('no %s (car.launch controller:=true?)' % t['controller_state_topic'])
        return mask, None
    if ctrl.get('condition') != args.condition:
        fail('controller condition is %s, not %s' % (ctrl.get('condition'), args.condition))
    # 출발은 사람이 한다. 이미 enable 상태면 리셋하는 동안 차가 움직일 수 있으므로 멈춘다.
    if ctrl.get('mode') != 'disabled':
        fail('controller is not disabled (mode=%s). Disable it before starting a trial.' % ctrl.get('mode'))
    return mask, ctrl


def start_bag(cfg, out, tags):
    t = cfg['tools']
    prefix = 'trial_%03d_%s_%s' % (tags['trial'], tags['condition'], tags['level'])
    cmd = ['rosbag', 'record', '-O', os.path.join(out, prefix + '.bag')]
    if t.get('bag_compression') in ('lz4', 'bz2'):
        cmd.append('--' + t['bag_compression'])
    cmd += cfg['record_topics']
    log = open(os.path.join(out, 'rosbag.log'), 'w')
    proc = subprocess.Popen(cmd, stdout=log, stderr=log, preexec_fn=os.setsid)
    active = os.path.join(out, prefix + '.bag.active')
    deadline = time.time() + 10.0
    while not os.path.exists(active) and time.time() < deadline:
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    if not os.path.exists(active):
        stop_bag(proc)
        fail('rosbag did not start (see %s)' % os.path.join(out, 'rosbag.log'))
    return proc, log


def stop_bag(proc, timeout=20.0):
    # rosbag은 SIGINT로 끝내야 인덱스를 쓰고 .active를 정상 파일로 바꾼다.
    if proc.poll() is not None:
        return
    os.killpg(proc.pid, signal.SIGINT)
    deadline = time.time() + timeout
    while proc.poll() is None and time.time() < deadline:
        time.sleep(0.1)
    if proc.poll() is None:
        os.killpg(proc.pid, signal.SIGKILL)
    proc.wait()


def ask(prompt, default=''):
    if not sys.stdin.isatty():
        return default
    try:
        value = raw_input(prompt)
    except EOFError:
        return default
    return value.strip() or default


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--condition', required=True, choices=['B0', 'B1', 'P'])
    parser.add_argument('--level', required=True, choices=['L0', 'L1', 'L2'])
    parser.add_argument('--trial', required=True, type=int, help='trial 번호(전체 실험에서 겹치지 않게)')
    parser.add_argument('--placement', default='', help='재배치 확인 결과(예: "marker ok, yaw guide ok")')
    parser.add_argument('--note', default='')
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'trial.yaml'))
    parser.add_argument('--no-controller', action='store_true',
                        help='제어기 없이 기록만 점검할 때(controller:=false)')
    args = parser.parse_args()

    cfg = load_trial_config(args.config, PKG)
    layout = layout_name(cfg['course'])
    t = cfg['tools']
    root = os.path.expanduser(t['out_dir'])
    csv_path = os.path.join(root, t['log_csv'])
    if str(args.trial) in existing_trials(csv_path):
        fail('trial %d already exists in %s' % (args.trial, csv_path))
    if not rosgraph.is_master_online():
        fail('ROS master is not running')
    rospy.init_node('start_trial', anonymous=True, disable_signals=True)

    mask, ctrl = check_setup(cfg, args)
    print('[1/6] check ok: condition=%s level=%s layout=%s' % (args.condition, args.level, layout))
    reset_msg = reset_distance(cfg)
    print('[2/6] distance reset: %s' % reset_msg)
    # 비상 정지는 자동으로 풀리지 않는다. 지난 trial에서 걸린 채로 남으면 출발하지 못한다.
    estop_msg = reset_estop(cfg)
    print('[3/6] estop reset: %s' % estop_msg)
    pose = send_initial_pose(cfg, wait_amcl=True)
    print('[4/6] initial pose: %s' % json.dumps(pose, sort_keys=True))
    if not pose['converged']:
        fail('AMCL did not converge near start_pose. Re-place the car and run again (nothing recorded).')
    battery_start = read_battery(cfg)

    now = datetime.datetime.now()
    out = os.path.join(root, now.strftime('%Y%m%d'),
                       'trial_%03d_%s_%s_%s' % (args.trial, args.condition, args.level,
                                                now.strftime('%H%M%S')))
    os.makedirs(out)
    shutil.copytree(os.path.join(PKG, 'config'), os.path.join(out, 'config'))
    git = git_info()
    tags = dict(trial=args.trial, condition=args.condition, level=args.level,
                wall_start=now.isoformat(), battery_start_v=battery_start, placement=args.placement,
                note=args.note, start_pose=cfg['start_pose'], initialpose=pose, layout=layout,
                boxes=active_boxes(cfg['course']), course_status=cfg['course']['status'],
                scan_mask=dict(level=mask['level'], mode=mask['mode'], seed=mask['seed']),
                controller=ctrl, git=git, config_status=cfg['status'],
                estop_reset=estop_msg)
    manifest_path = os.path.join(out, 'manifest.json')
    with open(manifest_path, 'w') as f:
        json.dump(tags, f, indent=2, sort_keys=True)
    # rosbag에는 태그 기능이 없어서 latch된 /trial/info 토픽을 bag 안에 같이 기록한다.
    info_pub = rospy.Publisher(t['trial_info_topic'], String, queue_size=1, latch=True)
    info_pub.publish(String(data=json.dumps(tags, sort_keys=True)))
    print('[5/6] manifest: %s (battery %s V)' % (manifest_path, battery_start))
    bag, bag_log = start_bag(cfg, out, tags)
    print('[6/6] rosbag recording in %s' % out)

    distance = {}
    rospy.Subscriber(cfg['distance']['distance_topic'], Float64,
                     lambda m: distance.__setitem__('s', m.data), queue_size=1)
    print('')
    print('Ready. Start is manual (run in another terminal when safe):')
    print('  rostopic pub -1 /speed_control/enable std_msgs/Bool "data: true"')
    print('After the car stops, disable it, then press Ctrl+C here to close the trial.')
    try:
        while True:
            time.sleep(1.0)
            sys.stdout.write('\r  s = %7.2f m ' % distance.get('s', float('nan')))
            sys.stdout.flush()
    except KeyboardInterrupt:
        print('')

    stop_bag(bag)
    bag_log.close()
    battery_end = read_battery(cfg)
    outcome = ask('outcome [ok/fail/abort] (empty = unknown): ', 'unknown')
    note = ask('note (enter to keep "%s"): ' % args.note, args.note)
    end = datetime.datetime.now()
    tags.update(wall_end=end.isoformat(), battery_end_v=battery_end, outcome=outcome, note=note,
                distance_at_end=distance.get('s'))
    with open(manifest_path, 'w') as f:
        json.dump(tags, f, indent=2, sort_keys=True)

    row = dict(trial=args.trial, date=now.strftime('%Y-%m-%d'), wall_start=now.isoformat(),
               wall_end=end.isoformat(), condition=args.condition, level=args.level, layout=layout,
               trial_dir=out,
               battery_start_v=battery_start, battery_end_v=battery_end,
               initialpose_converged=pose['converged'], initialpose_position_error=pose['position_error'],
               initialpose_yaw_error=pose['yaw_error'], initialpose_std_xy=pose['std_xy'],
               distance_at_end=distance.get('s'), placement=args.placement, outcome=outcome, note=note,
               git_commit=git['commit'], git_dirty=git['dirty'], config_status=cfg['status'])
    new_file = not os.path.isfile(csv_path)
    with open(csv_path, 'ab') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow(dict((k, '' if v is None else v) for k, v in row.items()))
    print('trial %d closed: %s' % (args.trial, csv_path))
    rospy.signal_shutdown('done')


if __name__ == '__main__':
    main()
