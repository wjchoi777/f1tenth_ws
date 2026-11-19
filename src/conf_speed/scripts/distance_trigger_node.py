#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""주행 거리 s(/trial/distance)로 열화 구간에서만 masking 레벨을 바꾼다(scan_mask mode: segment).

구간 경계는 course.yaml zones_preset의 degradation 하나만 쓴다. localization pose를 쓰지 않으므로
masking이 판정 입력을 바꾸는 순환이 없다. 거리 리셋(/trial/distance_state의 resets 증가)마다
trial 하나로 보고 트리거를 처음 상태로 돌린다. 재생 분석과 실차가 같은 노드를 쓴다.
"""
from __future__ import division

import json
import threading

import rospy
from std_msgs.msg import Float64, String

from conf_speed.course import resolve_zones
from conf_speed.trial import DegradationTrigger


class DistanceTriggerNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        zones = resolve_zones(rospy.get_param('~course'))
        self.trigger = DegradationTrigger(zones['degradation'], p('active_level'), p('inactive_level'))
        self.level = None
        self.s = None
        self.resets = None
        self.level_pub = rospy.Publisher(p('level_topic'), String, queue_size=10, latch=True)
        self.state_pub = rospy.Publisher(p('state_topic'), String, queue_size=10, latch=True)
        rospy.Subscriber(p('distance_state_topic'), String, self.on_state, queue_size=10)
        rospy.Subscriber(p('distance_topic'), Float64, self.on_distance, queue_size=10)
        # scan_mask가 늦게 떠서 첫 명령을 놓쳐도 맞도록 다시 보낸다. 같은 레벨 재전송은 난수열을 초기화하지 않는다.
        rospy.Timer(rospy.Duration(p('resend_period')), self.resend)
        self.send(self.trigger.inactive)

    def on_state(self, msg):
        resets = json.loads(msg.data).get('resets')
        with self.lock:
            if self.resets is not None and resets != self.resets:
                self.trigger.reset()
            self.resets = resets

    def on_distance(self, msg):
        with self.lock:
            self.s = msg.data
            level = self.trigger.update(msg.data)
            changed = level != self.level
        if changed:
            self.send(level)

    def send(self, level):
        with self.lock:
            self.level = level
            data = dict(s=self.s, level=level, inside=self.trigger.inside, done=self.trigger.done,
                        entries=self.trigger.entries, zone=list(self.trigger.zone), resets=self.resets,
                        active_level=self.trigger.active, inactive_level=self.trigger.inactive,
                        source='trial_distance', stamp=rospy.get_time())
        self.level_pub.publish(String(data=level))
        self.state_pub.publish(String(data=json.dumps(data, sort_keys=True)))

    def resend(self, event):
        with self.lock:
            level = self.level
        if level is not None:
            self.level_pub.publish(String(data=level))


if __name__ == '__main__':
    rospy.init_node('distance_trigger')
    DistanceTriggerNode()
    rospy.spin()
