#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
import math
import random
import threading
import timeit

import rospy
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String


class PreservedScan(LaserScan):
    # rospy가 publish 때 header.seq를 다시 쓰므로 입력 header의 완전 보존이 필요하다.
    _has_header = False


def finite(value):
    return not (math.isnan(value) or math.isinf(value))


def validate_presets(presets):
    for name in ('L0', 'L1', 'L2'):
        preset = presets[name]
        ratio = preset['random_drop_ratio']
        if not finite(ratio) or not 0 <= ratio <= 1:
            raise ValueError('Invalid random_drop_ratio: ' + name)
        for lo, hi in preset['angle_intervals']:
            if not finite(lo) or not finite(hi) or lo > hi:
                raise ValueError('Invalid angle interval: ' + name)
    if presets['L0']['angle_intervals'] or presets['L0']['random_drop_ratio'] != 0:
        raise ValueError('L0 must preserve all beams')


def mask_scan(scan, preset, rng, no_return, margin):
    result = PreservedScan(*[getattr(scan, slot) for slot in LaserScan.__slots__])
    # ranges만 복사하여 원본과 intensities, 시각 정보를 훼손하지 않는다.
    if not preset['angle_intervals'] and preset['random_drop_ratio'] == 0:
        return result, 0, 0
    values = list(scan.ranges)
    remaining = []
    angular = []
    for i in range(len(values)):
        angle = scan.angle_min + i * scan.angle_increment
        if any(lo <= angle <= hi for lo, hi in preset['angle_intervals']):
            angular.append(i)
        else:
            remaining.append(i)
    # 겹친 빔 때문에 비율이 모호해지지 않도록 각도 구간 밖에서 정확한 개수를 뽑는다.
    count = int(len(remaining) * preset['random_drop_ratio'])
    dropped = rng.sample(remaining, count)
    # Melodic AMCL likelihood_field 계열은 최대 거리 이상을 건너뛴다.
    # beam 모델에는 이 보장이 없으므로 README의 모델 조건을 함께 적용해야 한다.
    value = scan.range_max + margin if no_return == 'over_max' else float(no_return)
    for i in angular + dropped:
        values[i] = value
    result.ranges = values
    return result, len(angular), count


class ScanMaskNode(object):
    def __init__(self):
        self.lock = threading.RLock()
        self.presets = rospy.get_param('~levels')
        validate_presets(self.presets)
        self.level = rospy.get_param('~level')
        if self.level not in self.presets:
            raise ValueError('Unknown initial level')
        self.seed = rospy.get_param('~seed')
        # always: 레벨 고정, segment: 구간 트리거가 레벨 명령을 보낸다. 기록에 남겨 조건을 구분한다.
        self.mode = rospy.get_param('~mode')
        if self.mode not in ('always', 'segment'):
            raise ValueError('Unknown mode')
        self.no_return = rospy.get_param('~no_return')
        self.margin = rospy.get_param('~over_max_margin')
        if self.no_return not in ('inf', 'nan', 'over_max'):
            raise ValueError('Unknown no_return mode')
        if not finite(self.margin) or self.margin <= 0:
            raise ValueError('over_max_margin must be positive and finite')
        self.topics = dict((key, rospy.get_param('~' + key)) for key in
                           ('input_topic', 'raw_topic', 'loc_topic', 'level_topic', 'state_topic'))
        resolved = [rospy.resolve_name(topic) for topic in self.topics.values()]
        if len(set(resolved)) != len(resolved):
            raise ValueError('Topics must be distinct to avoid feedback')
        self.rng = random.Random(self.seed)
        self.epoch = 0
        self.scans = 0
        self.last = {}
        queue = rospy.get_param('~queue_size')
        self.raw_pub = rospy.Publisher(self.topics['raw_topic'], LaserScan, queue_size=queue)
        self.loc_pub = rospy.Publisher(self.topics['loc_topic'], LaserScan, queue_size=queue)
        self.state_pub = rospy.Publisher(self.topics['state_topic'], String, queue_size=queue, latch=True)
        self.level_sub = rospy.Subscriber(self.topics['level_topic'], String, self.change_level,
                                          queue_size=queue)
        self.scan_sub = rospy.Subscriber(self.topics['input_topic'], LaserScan, self.scan,
                                         queue_size=queue)
        self.timer = rospy.Timer(rospy.Duration(1.0 / rospy.get_param('~state_rate')), self.state)
        self.state()

    def change_level(self, message):
        with self.lock:
            if message.data not in self.presets:
                rospy.logwarn('Unknown masking level: %s', message.data)
                return
            if self.level != message.data:
                self.level = message.data
                # 레벨 진입마다 같은 난수열을 사용해 실행 간 비교를 재현한다.
                self.rng = random.Random(self.seed)
                self.epoch += 1
                self.scans = 0
                self.last = {}
            self.state()

    def scan(self, message):
        start = timeit.default_timer()
        with self.lock:
            raw = PreservedScan(*[getattr(message, slot) for slot in LaserScan.__slots__])
            loc, angular, random_count = mask_scan(
                message, self.presets[self.level], self.rng, self.no_return, self.margin)
            self.raw_pub.publish(raw)
            self.loc_pub.publish(loc)
            self.scans += 1
            self.last = dict(stamp_secs=message.header.stamp.secs,
                             stamp_nsecs=message.header.stamp.nsecs, seq=message.header.seq,
                             angular_count=angular, random_count=random_count,
                             beam_count=len(message.ranges),
                             processing_ms=(timeit.default_timer() - start) * 1000.0)

    def state(self, event=None):
        with self.lock:
            data = dict(level=self.level, parameters=self.presets[self.level], seed=self.seed,
                        no_return=self.no_return, over_max_margin=self.margin, mode=self.mode,
                        epoch=self.epoch, scans_in_epoch=self.scans, last_scan=self.last,
                        topics=self.topics, stamp=rospy.Time.now().to_sec(),
                        random_policy='floor(ratio * beams_outside_angles); reset_on_level_change')
            self.state_pub.publish(String(data=json.dumps(data, sort_keys=True)))


if __name__ == '__main__':
    rospy.init_node('scan_mask')
    ScanMaskNode()
    rospy.spin()
