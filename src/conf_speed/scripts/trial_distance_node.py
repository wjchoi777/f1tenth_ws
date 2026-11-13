#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""출발점 기준 주행 거리 s를 VESC 오도메트리(/odom)로 누적하고, 서비스로 0으로 리셋한다.

열화 구간과 자동 정지는 localization이 아니라 이 거리로 판정할 예정이다(docs/experiment_design.md).
지금은 거리와 구간 이름을 발행하고 기록만 한다. 판정 로직은 다음 작업에서 이 값을 쓴다.
"""
from __future__ import division

import json
import threading

import rospy
from nav_msgs.msg import Odometry
from std_msgs.msg import Float64, String
from std_srvs.srv import Trigger, TriggerResponse

from conf_speed.course import resolve_zones
from conf_speed.trial import DistanceAccumulator, validate_zones, zone_of


class TrialDistanceNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        cfg = rospy.get_param('~distance')
        # 구간 경계는 course.yaml(launch가 ~course 아래에 로드)의 zones_preset 배치에서만 읽는다.
        self.zones = resolve_zones(rospy.get_param('~course'))
        validate_zones(self.zones)
        self.acc = DistanceAccumulator(cfg['max_step_m'], cfg['min_speed'])
        self.resets = 0
        self.reset_stamp = None
        self.last_odom_t = None
        self.dist_pub = rospy.Publisher(cfg['distance_topic'], Float64, queue_size=10)
        # 리셋 직후 상태를 늦게 붙은 기록기도 받을 수 있게 latch한다.
        self.state_pub = rospy.Publisher(cfg['state_topic'], String, queue_size=10, latch=True)
        rospy.Subscriber(cfg['odom_topic'], Odometry, self.on_odom, queue_size=50)
        rospy.Service(cfg['reset_service'], Trigger, self.on_reset)
        rospy.Timer(rospy.Duration(1.0 / cfg['publish_rate']), self.publish)

    def on_odom(self, msg):
        p = msg.pose.pose.position
        with self.lock:
            self.acc.update(p.x, p.y, msg.twist.twist.linear.x)
            self.last_odom_t = msg.header.stamp.to_sec()

    def on_reset(self, req):
        with self.lock:
            self.acc.reset()
            self.resets += 1
            self.reset_stamp = rospy.get_time()
        self.publish()
        rospy.loginfo('trial distance reset (%d)', self.resets)
        return TriggerResponse(success=True, message='distance reset at %.3f' % self.reset_stamp)

    def publish(self, event=None):
        with self.lock:
            s = self.acc.s
            data = dict(s=s, travel=self.acc.travel, zone=zone_of(s, self.zones),
                        resets=self.resets, reset_stamp=self.reset_stamp, skipped_jumps=self.acc.skipped,
                        last_odom_t=self.last_odom_t, source='odom', stamp=rospy.get_time())
        self.dist_pub.publish(Float64(data=s))
        self.state_pub.publish(String(data=json.dumps(data, sort_keys=True)))


if __name__ == '__main__':
    rospy.init_node('trial_distance')
    TrialDistanceNode()
    rospy.spin()
