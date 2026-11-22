#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""L0 주행 bag을 masking 레벨별로 반복 재생해 AMCL, Quality, Confidence를 새로 계산하고 기록한다.

예) export ROS_MASTER_URI=http://localhost:11313
    python tools/replay_bags.py ~/bags/base_*.bag --out ~/conf_speed_replay
    python tools/replay_bags.py ~/bags --out ~/conf_speed_replay --levels L0 L2 --repeats 3

블록 = 입력 bag 하나. 실행마다 replay.launch를 새로 띄우고 출력 bag과 manifest.json을 남긴다.
실차 roscore(11311)와 섞이지 않게 config의 다른 포트에서만 돌고, 그 포트에 master가 이미 있으면 거부한다.
모터·서보 노드는 띄우지 않는다. 실패한 실행도 manifest를 남기고 지우지 않는다.
"""
from __future__ import division, print_function

import argparse
import datetime
import json
import os
import platform
import shutil
import socket
import subprocess
import sys
import time

import rosbag
import rosgraph
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from run_experiment import stop, wait_for  # noqa: E402
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import load_yaml  # noqa: E402

try:
    from urlparse import urlparse  # Python 2
except ImportError:
    from urllib.parse import urlparse

SNAPSHOT = ('amcl.yaml', 'scan_mask.yaml', 'confidence.yaml', 'quality.yaml', 'course.yaml',
            'trial.yaml', 'replay.yaml', 'distance_trigger.yaml', 'lateral.yaml', 'car_bringup.yaml')


def git_info():
    # trial_ros.git_info와 같은 내용. rospy를 import하지 않으려고 여기서 직접 부른다.
    repo = os.path.dirname(os.path.dirname(PKG))

    def run(*args):
        try:
            with open(os.devnull, 'w') as devnull:
                return subprocess.check_output(('git', '-C', repo) + args, stderr=devnull).decode('utf-8').strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    return dict(commit=run('rev-parse', 'HEAD'), branch=run('rev-parse', '--abbrev-ref', 'HEAD'),
                dirty=bool(run('status', '--porcelain', '--', 'src')))


def find_bags(paths, out_root):
    """인자로 받은 bag 파일과 폴더 안의 *.bag. 재생 출력 폴더 안의 bag은 입력으로 쓰지 않는다."""
    out_root = os.path.realpath(out_root)
    found = []
    for p in paths:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                if os.path.realpath(base).startswith(out_root):
                    continue
                found += [os.path.join(base, f) for f in files if f.endswith('.bag')]
        elif p.endswith('.bag'):
            found.append(p)
    return sorted(set(os.path.realpath(f) for f in found))


def inspect_bag(path, cfg):
    with rosbag.Bag(path) as bag:
        info = bag.get_type_and_topic_info()
        topics = dict((k, v.message_count) for k, v in info.topics.items())
        start, end = bag.get_start_time(), bag.get_end_time()
    scan = next((t for t in cfg['scan_candidates'] if topics.get(t)), None)
    missing = [t for t in ('/odom', '/tf') if not topics.get(t)]
    return dict(path=path, size=os.path.getsize(path), mtime=os.path.getmtime(path), start=start, end=end,
                duration=end - start, topics=topics, scan_topic=scan, missing=missing,
                has_tf_static=bool(topics.get('/tf_static')))


def plan_runs(blocks, levels, repeats):
    # 레벨을 반복마다 번갈아 둔다. 같은 레벨을 몰아서 돌리면 노트북 발열 같은 시간 변화가 레벨 차이에 섞인다.
    return [(b, level, r) for b in blocks for r in range(repeats) for level in levels]


def node_ready(master, topic_sub, topic_pub):
    state = master.getSystemState()
    pubs = dict(state[0])
    subs = dict(state[1])
    return all(n in subs.get(t, []) for t, n in topic_sub) and all(n in pubs.get(t, []) for t, n in topic_pub)


def run_one(cfg, course, trial_cfg, info, level, repeat, out_root, master, dry_run, override=None,
            scan_mask_config=None):
    block = os.path.splitext(os.path.basename(info['path']))[0]
    run_id = '%s_%s_r%d' % (block, level, repeat)
    out = os.path.join(out_root, block, '%s_r%d' % (level, repeat))
    if os.path.exists(os.path.join(out, 'manifest.json')):
        print('  skip (already done): %s' % run_id)
        return None
    if not os.path.isdir(out):
        os.makedirs(out)
    snap = os.path.join(out, 'config')
    if not os.path.isdir(snap):
        os.makedirs(snap)
    for name in SNAPSHOT:
        src = os.path.join(PKG, 'config', name)
        if os.path.exists(src):
            shutil.copy(src, snap)
    # 블록별 덮어쓰기(--overrides). 사후 보정 bag처럼 bag마다 시작 위치와 구간 경계가 다를 때 쓴다.
    # 덮어쓰기가 없으면 예전과 똑같이 config/course.yaml 하나만 쓴다.
    course_file = os.path.join(PKG, 'config', 'course.yaml')
    # masking 레벨 정의 사본(--scan-mask-config). 동결된 config/scan_mask.yaml을 고치지 않고
    # 다른 열화 조건을 재생하려고 쓴다. 사본도 config 사본 폴더에 scan_mask.yaml로 남긴다.
    mask_file = os.path.join(PKG, 'config', 'scan_mask.yaml')
    if scan_mask_config:
        mask_file = os.path.expanduser(scan_mask_config)
        shutil.copy(mask_file, os.path.join(snap, 'scan_mask.yaml'))
    if override and override.get('course_config'):
        course_file = os.path.expanduser(override['course_config'])
        course = load_course(course_file)
        shutil.copy(course_file, os.path.join(snap, 'course.yaml'))
    start_pose = list(override['init_pose']) if override and override.get('init_pose') \
        else course['start_pose']
    launch_args = ['map:=%s' % os.path.join(PKG, course['map']['yaml']), 'level:=%s' % level,
                   'mask_mode:=%s' % cfg['mask_mode'], 'seed:=%d' % cfg['seed'],
                   'laser_tf:=%s' % str(not info['has_tf_static']).lower(),
                   'scan_in:=%s' % cfg['scan_input_topic'], 'tf_in:=%s' % cfg['tf_input_topic'],
                   'course_config:=%s' % course_file, 'scan_mask_config:=%s' % mask_file]
    if cfg['use_course_start_pose']:
        launch_args += ['init_x:=%r' % start_pose[0], 'init_y:=%r' % start_pose[1],
                        'init_a:=%r' % start_pose[2], 'init_cov_xy:=%r' % trial_cfg['initial_cov_xy'],
                        'init_cov_yaw:=%r' % trial_cfg['initial_cov_yaw']]
    topics = [info['scan_topic']] + [t for t in cfg['play_topics'] if info['topics'].get(t)]
    remaps = ['%s:=%s' % (info['scan_topic'], cfg['scan_input_topic']),
              '/tf:=%s' % cfg['tf_input_topic']]
    play_cmd = (['rosbag', 'play', '-q', '--clock', '-r', str(cfg['rate']), info['path']] + remaps +
                ['--topics'] + topics)
    record_cmd = ['rosbag', 'record', '--' + cfg['bag_compression'], '-O', os.path.join(out, 'replay.bag')]
    record_cmd += cfg['record_topics']
    manifest = dict(run_id=run_id, block=block, level=level, repeat=repeat, mask_mode=cfg['mask_mode'],
                    seed=cfg['seed'], input=dict((k, info[k]) for k in
                                                 ('path', 'size', 'mtime', 'start', 'end', 'duration',
                                                  'scan_topic', 'has_tf_static', 'topics')),
                    zones_preset=course['zones_preset'], zones=course['zones'], start_pose=start_pose,
                    corridor=course['corridor'], launch_args=launch_args, play_cmd=play_cmd,
                    course_config=course_file, scan_mask_config=mask_file, override=override,
                    git=git_info(), host=socket.gethostname(), python=platform.python_version(),
                    replay_status=cfg['status'], wall_start=datetime.datetime.now().isoformat())
    if dry_run:
        print('  dry-run %s\n    roslaunch conf_speed replay.launch %s\n    %s' %
              (run_id, ' '.join(launch_args), ' '.join(play_cmd)))
        shutil.rmtree(out)
        return manifest
    log = open(os.path.join(out, 'launch.log'), 'w')
    launch = record = None
    try:
        launch = subprocess.Popen(['roslaunch', 'conf_speed', 'replay.launch'] + launch_args,
                                  stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
        # use_sim_time에서 /clock이 오기 전에는 시각이 0이라 map_server가 /map을 내지 않는다.
        # 재생 전까지 bag 시작 시각을 /clock으로 잠깐 내서 노드들이 bag 시각에서 준비를 마치게 한다.
        secs = int(info['start'])
        clock = subprocess.Popen(['rostopic', 'pub', '-r', '20', '/clock', 'rosgraph_msgs/Clock',
                                  'clock: {secs: %d, nsecs: %d}' % (secs, int((info['start'] - secs) * 1e9))],
                                 stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
        try:
            wait_for(lambda: node_ready(master, [('/scan_loc', '/amcl'), ('/amcl_pose', '/quality'),
                                                 ('/amcl_pose', '/confidence'), ('/odom', '/trial_distance'),
                                                 ('/map', '/amcl')],
                                        [('/map', '/map_server'), ('/tf', '/tf_filter')]),
                     cfg['ready_timeout'], 'replay nodes did not become ready (see launch.log)')
            # AMCL은 /map을 받은 뒤에야 scan을 처리한다. 구독 등록과 맵 수신 사이 여유를 둔다.
            time.sleep(2.0)
        finally:
            stop(clock)
        record = subprocess.Popen(record_cmd, stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
        # 기록기가 구독을 마치기 전에 재생을 시작하면 앞부분이 빠진다.
        wait_for(lambda: any(n.startswith('/record') for t, ns in master.getSystemState()[1] for n in ns),
                 20, 'rosbag record did not start')
        time.sleep(1.0)
        manifest['play_wall_start'] = time.time()
        play = subprocess.Popen(play_cmd, stdout=log, stderr=subprocess.STDOUT, preexec_fn=os.setsid)
        limit = info['duration'] / cfg['rate'] + 60.0
        try:
            wait_for(lambda: play.poll() is not None, limit, 'rosbag play did not finish')
        finally:
            stop(play)
        manifest['play_returncode'] = play.returncode
        time.sleep(cfg['settle_s'])
        manifest['outcome'] = 'completed' if play.returncode == 0 else 'play_error'
    except Exception as error:
        manifest['outcome'] = 'error'
        manifest['error'] = repr(error)
    finally:
        stop(record)
        stop(launch)
        log.close()
        manifest['wall_end'] = datetime.datetime.now().isoformat()
        with open(os.path.join(out, 'manifest.json'), 'w') as stream:
            json.dump(manifest, stream, indent=2, sort_keys=True)
    return manifest


def wait_nodes_gone(master, names, timeout):
    def gone():
        alive = set(n for group in master.getSystemState() for unused, nodes in group for n in nodes)
        return not (alive & set(names))
    wait_for(gone, timeout, 'previous replay nodes still registered')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+', help='입력 bag 파일 또는 폴더')
    parser.add_argument('--out', required=True)
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'replay.yaml'))
    parser.add_argument('--levels', nargs='+')
    parser.add_argument('--repeats', type=int)
    parser.add_argument('--overrides', help='블록별 course_config/init_pose를 담은 yaml(correct_odom.py가 만든다)')
    parser.add_argument('--scan-mask-config', dest='scan_mask_config',
                        help='masking 레벨 정의 사본. 동결된 config/scan_mask.yaml 대신 쓴다(분석용)')
    parser.add_argument('--dry-run', action='store_true', help='명령만 출력하고 실행하지 않는다')
    args = parser.parse_args()
    cfg = load_yaml(args.config)
    levels = args.levels or cfg['levels']
    repeats = args.repeats if args.repeats is not None else cfg['repeats']
    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    trial_cfg = load_yaml(os.path.join(PKG, 'config', 'trial.yaml'))
    overrides = {}
    if args.overrides:
        overrides = (load_yaml(args.overrides) or {}).get('blocks') or {}
        print('overrides for %d blocks from %s' % (len(overrides), args.overrides))
    out_root = os.path.abspath(os.path.expanduser(args.out))
    infos = []
    for path in find_bags(args.bags, out_root):
        info = inspect_bag(path, cfg)
        if info['scan_topic'] is None or info['missing']:
            print('skip %s: scan=%s missing=%s' % (path, info['scan_topic'], info['missing']))
            continue
        infos.append(info)
    if not infos:
        raise SystemExit('no usable input bag')
    runs = plan_runs(infos, levels, repeats)
    print('%d bags x %d levels x %d repeats = %d runs' % (len(infos), len(levels), repeats, len(runs)))
    if args.dry_run:
        for info, level, r in runs:
            block = os.path.splitext(os.path.basename(info['path']))[0]
            run_one(cfg, course, trial_cfg, info, level, r, out_root, None, True,
                    overrides.get(block), args.scan_mask_config)
        return

    uri = rosgraph.get_master_uri()
    port = urlparse(uri).port
    if port == 11311 or port != cfg['ros_master_port']:
        raise SystemExit('set ROS_MASTER_URI=http://localhost:%d (got %s)' % (cfg['ros_master_port'], uri))
    if rosgraph.is_master_online():
        raise SystemExit('ROS master already running at %s: refuse to interfere' % uri)
    if not os.path.isdir(out_root):
        os.makedirs(out_root)
    core_log = open(os.path.join(out_root, 'roscore_%d.log' % os.getpid()), 'w')
    core = subprocess.Popen(['roscore', '-p', str(port)], stdout=core_log, stderr=core_log,
                            preexec_fn=os.setsid)
    results = []
    try:
        wait_for(rosgraph.is_master_online, 20, 'master did not start')
        master = rosgraph.Master('/replay_bags')
        for i, (info, level, r) in enumerate(runs):
            print('[%d/%d] %s %s r%d' % (i + 1, len(runs), os.path.basename(info['path']), level, r))
            block = os.path.splitext(os.path.basename(info['path']))[0]
            m = run_one(cfg, course, trial_cfg, info, level, r, out_root, master, False,
                        overrides.get(block), args.scan_mask_config)
            if m is not None:
                print('  -> %s' % m.get('outcome'))
                results.append(m)
            wait_nodes_gone(master, ['/amcl', '/scan_mask', '/quality', '/map_server'], 30)
    finally:
        stop(core)
        core_log.close()
    print(json.dumps([dict((k, m.get(k)) for k in ('run_id', 'outcome')) for m in results], indent=2))


if __name__ == '__main__':
    main()
