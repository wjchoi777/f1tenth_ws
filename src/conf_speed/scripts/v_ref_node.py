#!/usr/bin/env python
# -*- coding: utf-8 -*-
u"""MPC 목표 속도(v_ref) 노드. B0/B1/P 세 조건이 갈리는 유일한 곳이다.

Confidence는 목표 속도만 조절한다. MPC의 비용 가중치와 제약은 조건과 Confidence에 따라
바뀌지 않는다(docs/experiment_design.md 1.3). 그 약속을 코드 구조로 지키기 위해 목표 속도를
별도 노드로 떼어 두었다. MPC 노드는 이 토픽의 숫자만 받고 조건이 무엇인지 모른다.

정지는 이 노드가 하지 않는다. 주행 거리 기반 정지와 비상 정지는 MPC 노드가 처리한다.
"""
from __future__ import division

import json
import threading

import rospy
from std_msgs.msg import Bool, Float64, String

from conf_speed.msg import Confidence
from conf_speed.mpc_speed import CONDITIONS, VrefShaper


class VrefNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        condition = p('condition')
        if condition not in CONDITIONS:
            raise ValueError('모르는 조건: %r' % (condition,))
        cfg = dict(v_base=p('v_base'), v_min=p('v_min'), v_max=p('v_max'),
                   f_of_c=p('f_of_c'), rate_limit=p('rate_limit'),
                   hysteresis=p('hysteresis'), v_b1=rospy.get_param('~v_b1', None))
        self.shaper = VrefShaper(condition, cfg)
        self.conf_timeout = p('confidence_timeout')
        self.conf = None
        self.enabled = False

        self.pub = rospy.Publisher(p('output_topic'), Float64, queue_size=10)
        self.state_pub = rospy.Publisher(p('state_topic'), String, queue_size=10)
        rospy.Subscriber(p('confidence_topic'), Confidence, self.on_conf, queue_size=10)
        rospy.Subscriber(p('enable_topic'), Bool, self.on_enable, queue_size=10)
        rospy.Timer(rospy.Duration(1.0 / p('rate')), self.tick)
        rospy.loginfo('v_ref: condition=%s v_base=%.2f v_min=%.2f v_max=%.2f',
                      condition, cfg['v_base'], cfg['v_min'], cfg['v_max'])

    def on_conf(self, msg):
        with self.lock:
            self.conf = msg

    def on_enable(self, msg):
        with self.lock:
            was = self.enabled
            self.enabled = bool(msg.data)
            # 출발할 때 램프를 초기화한다. 지난 trial의 v_ref가 남으면 가속이 달라진다.
            if self.enabled and not was:
                self.shaper.reset()
        rospy.loginfo('v_ref: enabled=%s', self.enabled)

    def tick(self, event):
        now = rospy.Time.now()
        with self.lock:
            enabled = self.enabled
            conf = self.conf

        if not enabled:
            # 비활성이면 목표 속도 0이다. 실제 정지는 MPC 노드가 0 명령으로 낸다.
            self.pub.publish(Float64(data=0.0))
            self.state_pub.publish(String(data=json.dumps(
                dict(stamp=now.to_sec(), mode='disabled', v_ref=0.0,
                     condition=self.shaper.condition), sort_keys=True)))
            return

        c, conf_ok, conf_age = 0.0, False, None
        if conf is not None:
            conf_age = (now - conf.header.stamp).to_sec()
            if conf_age <= self.conf_timeout and not conf.stale:
                c, conf_ok = conf.confidence, True

        v_ref, state = self.shaper.update(c, conf_ok, now.to_sec())
        self.pub.publish(Float64(data=v_ref))
        state.update(stamp=now.to_sec(), mode='drive', confidence_age=conf_age)
        self.state_pub.publish(String(data=json.dumps(state, sort_keys=True)))


if __name__ == '__main__':
    rospy.init_node('v_ref')
    VrefNode()
    rospy.spin()
