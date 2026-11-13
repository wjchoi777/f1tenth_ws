#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""시뮬 전용 실험 장치: 경로 구간 s_start~s_end 안에서만 masking 레벨을 바꾼다.

localization pose로 구간을 판정하면 열화가 판정 입력을 바꾸는 순환이 생기므로
시뮬은 /gt_pose로 판정한다. 이 노드의 출력은 scan_mask 레벨 명령과 기록뿐이며
제어기는 이 노드를 구독하지 않는다. 실험 러너는 lap 종료 판정에 이 노드의 GT lap을 쓴다.
"""
from __future__ import division

import json
import threading

import rospy
from geometry_msgs.msg import PoseStamped
from std_msgs.msg import String

from conf_speed.path import LapCounter, LoopPath, in_segment


class SegmentTriggerNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        self.path = LoopPath.load_csv(p('path_file'))
        self.start = p('s_start')
        self.end = p('s_end')
        for value in (self.start, self.end):
            if not 0 <= value < self.path.length:
                raise ValueError('Segment bound outside path length %.2f' % self.path.length)
        self.active = p('active_level')
        self.inactive = p('inactive_level')
        self.window = p('search_window')
        self.min_period = 1.0 / p('max_rate')
        self.laps = LapCounter(self.path.length)
        self.index = None
        self.s = None
        self.inside = None
        self.entries = 0
        self.last_t = None
        self.last_cmd_t = None
        self.level_pub = rospy.Publisher(p('level_topic'), String, queue_size=10, latch=True)
        self.state_pub = rospy.Publisher(p('state_topic'), String, queue_size=10, latch=True)
        rospy.Subscriber(p('pose_topic'), PoseStamped, self.on_pose, queue_size=1)
        rospy.Timer(rospy.Duration(1.0 / p('state_rate')), self.publish_state)
        rospy.Timer(rospy.Duration(p('resend_period')), self.resend)

    def on_pose(self, msg):
        now = rospy.get_time()
        # /gt_pose는 1000Hz라 전부 처리하지 않는다. 경계 판정 지연은 최대 1/max_rate 초다.
        if self.last_t is not None and now - self.last_t < self.min_period:
            return
        self.last_t = now
        x, y = msg.pose.position.x, msg.pose.position.y
        with self.lock:
            self.index = self.path.nearest(x, y, self.index, None if self.index is None
                                           else self.window)
            self.s = self.path.progress(x, y, self.index)
            self.laps.update(self.s)
            inside = in_segment(self.s, self.start, self.end, self.path.length)
            changed = inside != self.inside
            if changed and inside:
                self.entries += 1
            self.inside = inside
        if changed:
            self.send()
            self.publish_state()

    def send(self):
        with self.lock:
            level = self.active if self.inside else self.inactive
            self.last_cmd_t = rospy.get_time()
        self.level_pub.publish(String(data=level))

    def resend(self, event):
        # scan_mask가 늦게 떠서 첫 명령을 놓쳐도 맞춰지도록 주기적으로 다시 보낸다.
        # 같은 레벨 명령은 scan_mask의 난수열을 초기화하지 않으므로 재현성에 영향이 없다.
        if self.inside is not None:
            self.send()

    def publish_state(self, event=None):
        with self.lock:
            data = dict(s=self.s, laps=self.laps.laps, in_segment=self.inside,
                        level=None if self.inside is None else
                        (self.active if self.inside else self.inactive),
                        active_level=self.active, inactive_level=self.inactive,
                        s_start=self.start, s_end=self.end, path_length=self.path.length,
                        entries=self.entries, source='gt_pose', stamp=rospy.get_time())
        self.state_pub.publish(String(data=json.dumps(data, sort_keys=True)))


if __name__ == '__main__':
    rospy.init_node('segment_trigger')
    SegmentTriggerNode()
    rospy.spin()
