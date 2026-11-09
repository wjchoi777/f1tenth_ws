#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""컨테이너에서 실행. 기존 ROS master가 없을 때만 자체 sim.launch를 띄운다."""
import copy
import imp
import json
import math
import os
import random
import signal
import subprocess
import threading
import time
import timeit
from cStringIO import StringIO

import rospy
import rosgraph
import yaml
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mask = imp.load_source('scan_mask_node', os.path.join(ROOT, 'scripts/scan_mask_node.py'))


def wire(msg):
    stream = StringIO()
    msg.serialize(stream)
    return stream.getvalue()


def run():
    with open(os.path.join(ROOT, 'config/scan_mask.yaml')) as stream:
        cfg = yaml.safe_load(stream)
    rospy.init_node('verify_scan_mask', anonymous=True)
    lock = threading.Lock()
    messages = dict((key, {}) for key in ('input', 'raw', 'loc'))
    arrivals = dict((key, []) for key in messages)
    states = []

    def receive(msg, key):
        with lock:
            stamp = (msg.header.stamp.secs, msg.header.stamp.nsecs)
            messages[key][stamp] = (msg, timeit.default_timer())
            arrivals[key].append(timeit.default_timer())

    def state(msg):
        with lock:
            states.append(json.loads(msg.data))

    subscribers = [rospy.Subscriber(cfg[key + '_topic'], LaserScan, receive,
                                   callback_args=key, queue_size=100)
                   for key in ('input', 'raw', 'loc')]
    subscribers.append(rospy.Subscriber(cfg['state_topic'], String, state))
    change = rospy.Publisher(cfg['level_topic'], String, queue_size=10)
    deadline = time.time() + 30
    while not messages['loc'] and time.time() < deadline:
        time.sleep(0.1)
    assert messages['loc'], 'No scan received'
    report = {}
    for level in ('L0', 'L2'):
        change.publish(String(data=level))
        deadline = time.time() + 5
        while time.time() < deadline:
            with lock:
                ready = states and states[-1]['level'] == level
            if ready:
                break
            time.sleep(0.05)
        assert ready, 'State did not switch'
        time.sleep(0.3)
        with lock:
            for key in messages:
                messages[key].clear()
                arrivals[key][:] = []
            states[:] = []
        time.sleep(6)
        with lock:
            snapshot = copy.deepcopy(messages)
            times = copy.deepcopy(arrivals)
            state_samples = copy.deepcopy(states)
        shared = sorted(set(snapshot['input']) & set(snapshot['raw']) & set(snapshot['loc']))
        assert len(shared) > 150, 'Too few paired scans'
        durations = []
        masked_counts = []
        for stamp in shared:
            original = snapshot['input'][stamp][0]
            raw = snapshot['raw'][stamp][0]
            loc = snapshot['loc'][stamp][0]
            assert wire(original) == wire(raw), 'Raw differs, including header'
            assert original.header == loc.header
            assert len(original.ranges) == 1081
            assert abs(original.angle_min + 2.35619449) < 1e-6
            assert abs(original.angle_max - 2.35619449) < 1e-6
            if level == 'L0':
                assert wire(original) == wire(loc)
            else:
                preset = cfg['levels'][level]
                angular = [i for i in range(len(original.ranges)) if any(
                    lo <= original.angle_min + i * original.angle_increment <= hi
                    for lo, hi in preset['angle_intervals'])]
                changed = [i for i, (a, b) in enumerate(zip(original.ranges, loc.ranges)) if a != b]
                assert all(math.isinf(loc.ranges[i]) for i in angular)
                expected = len(angular) + int((len(original.ranges) - len(angular)) * preset['random_drop_ratio'])
                assert len(changed) == expected
                restored = copy.deepcopy(loc)
                restored.ranges = original.ranges
                assert wire(restored) == wire(original), 'Non-range fields changed'
                masked_counts.append(expected)
            durations.append((snapshot['loc'][stamp][1] - snapshot['input'][stamp][1]) * 1000)
        rates = dict((key, (len(ts)-1)/(ts[-1]-ts[0])) for key, ts in times.items())
        assert all(36 < rate < 44 for rate in rates.values()), rates
        assert state_samples and all(s['level'] == level for s in state_samples)
        processing = [s['last_scan']['processing_ms'] for s in state_samples if s['last_scan']]
        report[level] = dict(paired_scans=len(shared), rates_hz=rates,
                            callback_ms_mean=sum(processing)/len(processing),
                            callback_ms_max=max(processing),
                            observer_delta_ms_mean=sum(durations)/len(durations),
                            observer_delta_ms_max=max(durations),
                            masked_count=masked_counts[0] if masked_counts else 0,
                            angle_min=original.angle_min, angle_max=original.angle_max,
                            beams=len(original.ranges))
    # 합성 입력으로 원본에 이미 무반사 값이 있는 경우도 확인한다.
    sample = copy.deepcopy(original)
    sample.ranges = [1.0] * 1081
    sample.ranges[0] = float('nan')
    sample.ranges[1] = float('inf')
    assert wire(mask.mask_scan(sample, cfg['levels']['L0'], random.Random(42), 'inf', 1)[0]) == wire(sample)
    for mode in ('inf', 'nan', 'over_max'):
        a = random.Random(cfg['seed'])
        b = random.Random(cfg['seed'])
        for unused in range(20):
            x = mask.mask_scan(sample, cfg['levels']['L2'], a, mode, cfg['over_max_margin'])[0]
            y = mask.mask_scan(sample, cfg['levels']['L2'], b, mode, cfg['over_max_margin'])[0]
            assert wire(x) == wire(y), 'Seed reproducibility failed'
            value = x.ranges[len(x.ranges)//2]
            assert (math.isinf(value) if mode == 'inf' else math.isnan(value) if mode == 'nan'
                    else value > sample.range_max)
    elapsed = []
    rng = random.Random(cfg['seed'])
    for unused in range(1000):
        start = timeit.default_timer()
        mask.mask_scan(sample, cfg['levels']['L2'], rng, cfg['no_return'], cfg['over_max_margin'])
        elapsed.append((timeit.default_timer()-start)*1000)
    report['mask_benchmark_ms'] = dict(mean=sum(elapsed)/len(elapsed),
                                      p95=sorted(elapsed)[949], maximum=max(elapsed))
    report['seed_reproducible_all_modes'] = True
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == '__main__':
    if rosgraph.is_master_online():
        raise RuntimeError('Existing ROS master: refuse to interfere with existing nodes')
    log = open('/tmp/scan_mask_verify_launch.log', 'w')
    process = subprocess.Popen(['roslaunch', 'conf_speed', 'sim.launch', 'bridge:=false'],
                               stdout=log, stderr=log, preexec_fn=os.setsid)
    try:
        deadline = time.time() + 20
        while not rosgraph.is_master_online() and time.time() < deadline:
            time.sleep(0.1)
        run()
    finally:
        # 예외가 생겨도 이번 검증에서 띄운 프로세스 그룹만 회수한다.
        rospy.signal_shutdown('verification finished')
        os.killpg(process.pid, signal.SIGINT)
        deadline = time.time() + 15
        while process.poll() is None and time.time() < deadline:
            time.sleep(0.1)
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        log.close()
