#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""시뮬 실험 러너. 컨테이너에서 실행한다(Python 2).

한 번에 한 단계(pilot/calibration/main)를 config/experiment.yaml 계획대로 실행한다.
실행마다 sim.launch를 새로 띄우고, rosbag과 manifest.json을 남긴다. 실패/충돌 실행도 지우지 않는다.

예)
  export ROS_MASTER_URI=http://localhost:11312
  python tools/run_experiment.py --phase pilot --out /tmp/conf_speed_runs
  python tools/run_experiment.py --phase main --out ... --b1-file config/b1_calibration.yaml

기존 시뮬(11311)과 섞이지 않도록 11311 포트에서는 실행을 거부한다.
"""
from __future__ import division, print_function

import argparse
import datetime
import hashlib
import json
import os
import platform
import random
import shutil
import signal
import socket
import subprocess
import threading
import time
import urlparse

import rosgraph
import rospy
import yaml
from std_msgs.msg import Bool, Int32MultiArray, String

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(os.path.dirname(PKG))


def wait_for(predicate, timeout, message):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise RuntimeError(message)


def stop(process, timeout=20):
    # 이번 실행에서 띄운 프로세스 그룹만 회수한다. rosbag은 SIGINT여야 파일을 정상 종료한다.
    if process is None or process.poll() is not None:
        return
    os.killpg(process.pid, signal.SIGINT)
    deadline = time.time() + timeout
    while process.poll() is None and time.time() < deadline:
        time.sleep(0.1)
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def git_info():
    def run(*args):
        try:
            return subprocess.check_output(('git', '-C', REPO) + args).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    diff = run('diff', 'HEAD', '--', 'src')
    return dict(commit=run('rev-parse', 'HEAD'), branch=run('rev-parse', '--abbrev-ref', 'HEAD'),
                dirty=bool(run('status', '--porcelain', '--', 'src')),
                src_diff_sha1=hashlib.sha1(diff).hexdigest() if diff else None)


class Monitor(object):
    """러너가 실행 종료를 판정할 때 보는 토픽. GT lap은 segment_trigger에서 받는다."""

    def __init__(self):
        self.lock = threading.Lock()
        self.trigger = None
        self.conf = False
        self.dmin = False
        self.mux = None
        self.ctrl = None
        self.subs = [
            rospy.Subscriber('/segment_trigger/state', String, self.on_trigger, queue_size=10),
            rospy.Subscriber('/confidence', rospy.AnyMsg, self.on_conf, queue_size=1),
            rospy.Subscriber('/safety/d_min', rospy.AnyMsg, self.on_dmin, queue_size=1),
            rospy.Subscriber('/mux', Int32MultiArray, self.on_mux, queue_size=10),
            rospy.Subscriber('/speed_control/state', String, self.on_ctrl, queue_size=1)]

    def on_trigger(self, msg):
        with self.lock:
            self.trigger = json.loads(msg.data)

    def on_conf(self, msg):
        self.conf = True

    def on_dmin(self, msg):
        self.dmin = True

    def on_mux(self, msg):
        with self.lock:
            self.mux = list(msg.data)

    def on_ctrl(self, msg):
        with self.lock:
            self.ctrl = json.loads(msg.data)

    def get(self):
        with self.lock:
            return self.trigger, self.mux, self.ctrl

    def close(self):
        for sub in self.subs:
            sub.unregister()


def run_one(cfg, phase, condition, level, seed, b1_speed, out_root, key, enable):
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    run_id = '%s_%s_%s_s%d_%s' % (phase, condition, level, seed, stamp)
    out = os.path.join(out_root, run_id)
    os.makedirs(out)
    args = ['bridge:=false', 'controller:=true', 'mask_mode:=segment',
            'segment_level:=' + level, 'condition:=' + condition, 'seed:=%d' % seed,
            'b1_speed:=%s' % ('none' if b1_speed is None else repr(float(b1_speed)))]
    manifest = dict(run_id=run_id, phase=phase, condition=condition, level=level, seed=seed,
                    b1_speed=b1_speed, laps_target=cfg['laps'], launch_args=args,
                    git=git_info(), host=socket.gethostname(), python=platform.python_version(),
                    ros_distro=os.environ.get('ROS_DISTRO'), experiment_status=cfg['status'],
                    wall_start=datetime.datetime.now().isoformat(), outcome='error')
    shutil.copytree(os.path.join(PKG, 'config'), os.path.join(out, 'config'))
    log = open(os.path.join(out, 'launch.log'), 'w')
    launch = subprocess.Popen(['roslaunch', 'conf_speed', 'sim.launch'] + args,
                              stdout=log, stderr=log, preexec_fn=os.setsid)
    bag = None
    monitor = Monitor()
    try:
        def ready():
            trigger, mux, ctrl = monitor.get()
            return (trigger is not None and trigger.get('s') is not None and monitor.conf
                    and monitor.dmin and ctrl is not None and key.get_num_connections() >= 2)
        wait_for(ready, cfg['startup_timeout_s'], 'Pipeline did not become ready')
        # 실제로 적용된 파라미터를 남긴다(설정 파일 사본과 launch 인자 덮어쓰기 결과 모두).
        subprocess.check_call(['rosparam', 'dump', os.path.join(out, 'params.yaml')])
        bag_log = open(os.path.join(out, 'rosbag.log'), 'w')
        bag = subprocess.Popen(['rosbag', 'record', '--' + cfg['bag_compression'], '-O',
                                os.path.join(out, 'run.bag')] + cfg['record_topics'],
                               stdout=bag_log, stderr=bag_log, preexec_fn=os.setsid)
        time.sleep(cfg['settle_s'])
        start_laps = monitor.get()[0]['laps']
        # mux의 nav 채널을 켠다. 'n'은 토글이라 한 번만 보낸다.
        key.publish(String(data='n'))
        wait_for(lambda: (monitor.get()[1] or [0] * 5)[4] == 1, 5, 'Nav mux did not turn on')
        enable.publish(Bool(data=True))
        manifest['ros_start'] = rospy.get_time()
        deadline = time.time() + cfg['run_timeout_s']
        while True:
            trigger, mux, ctrl = monitor.get()
            if trigger['laps'] - start_laps >= cfg['laps']:
                manifest['outcome'] = 'completed'
                break
            if mux is not None and not any(mux):
                # behavior_controller가 충돌(TTC)을 감지하면 mux를 모두 끈다.
                manifest['outcome'] = 'collision'
                break
            if time.time() > deadline:
                manifest['outcome'] = 'timeout'
                break
            time.sleep(0.05)
        manifest['ros_end'] = rospy.get_time()
        manifest['laps_completed'] = monitor.get()[0]['laps'] - start_laps
        enable.publish(Bool(data=False))
        time.sleep(1.0)
    except Exception as error:
        manifest['error'] = repr(error)
        raise
    finally:
        monitor.close()
        stop(bag)
        stop(launch)
        log.close()
        manifest['wall_end'] = datetime.datetime.now().isoformat()
        with open(os.path.join(out, 'manifest.json'), 'w') as stream:
            json.dump(manifest, stream, indent=2, sort_keys=True)
    return manifest


def wait_nodes_gone(names, timeout):
    master = rosgraph.Master('/run_experiment')

    def gone():
        alive = set(n for group in master.getSystemState() for unused, nodes in group
                    for n in nodes)
        return not (alive & set(names))
    wait_for(gone, timeout, 'Previous launch nodes still registered')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'experiment.yaml'))
    parser.add_argument('--b1-file', help='calibrate_b1.py 출력. B1 셀이 있으면 필요')
    parser.add_argument('--only', help='예: P:L2  (계획 중 한 셀만, 점검용)')
    args = parser.parse_args()
    with open(args.config) as stream:
        cfg = yaml.safe_load(stream)
    plan = cfg['phases'][args.phase]
    if args.phase == 'main' and cfg['status'] != 'FROZEN':
        raise RuntimeError('main phase requires status: FROZEN in experiment.yaml')
    b1 = {}
    if args.b1_file:
        with open(args.b1_file) as stream:
            b1 = yaml.safe_load(stream)['v_b1']
    runs = [(c, l, s) for c, l in plan['cells'] for s in plan['seeds']]
    if args.only:
        c, l = args.only.split(':')
        runs = [r for r in runs if r[0] == c and r[1] == l]
    random.Random(plan['order_seed']).shuffle(runs)
    missing = sorted(set(l for c, l, s in runs if c == 'B1' and l not in b1))
    if missing:
        raise RuntimeError('B1 speed not calibrated for %s; pass --b1-file' % missing)

    uri = rosgraph.get_master_uri()
    port = urlparse.urlparse(uri).port
    if port != cfg['ros_master_port']:
        raise RuntimeError('Set ROS_MASTER_URI port to %d' % cfg['ros_master_port'])
    if rosgraph.is_master_online():
        raise RuntimeError('ROS master already running at %s: refuse to interfere' % uri)
    out_root = os.path.join(args.out, args.phase)
    if not os.path.isdir(out_root):
        os.makedirs(out_root)
    core_log = open(os.path.join(out_root, 'roscore_%d.log' % os.getpid()), 'w')
    core = subprocess.Popen(['roscore', '-p', str(port)], stdout=core_log, stderr=core_log,
                            preexec_fn=os.setsid)
    results = []
    try:
        wait_for(rosgraph.is_master_online, 20, 'Master did not start')
        rospy.init_node('run_experiment', anonymous=True, disable_signals=True)
        key = rospy.Publisher('/key', String, queue_size=10)
        enable = rospy.Publisher('/speed_control/enable', Bool, queue_size=10, latch=True)
        for i, (condition, level, seed) in enumerate(runs):
            print('[%d/%d] %s %s seed=%d' % (i + 1, len(runs), condition, level, seed))
            enable.publish(Bool(data=False))
            try:
                m = run_one(cfg, args.phase, condition, level, seed,
                            b1.get(level) if condition == 'B1' else None, out_root, key, enable)
                print('  -> %s laps=%s' % (m['outcome'], m.get('laps_completed')))
                results.append(m)
            except Exception as error:
                # 실패한 실행도 manifest가 남아 있으므로 다음 실행으로 넘어간다.
                print('  -> error: %r' % (error,))
            wait_nodes_gone(['/f1tenth_simulator', '/amcl', '/speed_controller'], 30)
    finally:
        rospy.signal_shutdown('done')
        stop(core)
        core_log.close()
    print(json.dumps([dict((k, m.get(k)) for k in ('run_id', 'outcome', 'laps_completed'))
                      for m in results], indent=2))


if __name__ == '__main__':
    main()
