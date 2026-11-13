#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AMCL 공분산을 [0, 1] Confidence로 바꾼다.

Confidence는 실제 위치 오차가 아니라 제어용 지표다. GT는 구독하지 않는다.
입력이 끊기거나 오래되면 raw를 0으로 둔다. 모르는 상태를 안전한 쪽(감속)으로 처리하기 위함이다.
"""
from __future__ import division

import threading

import rospy
from geometry_msgs.msg import PoseWithCovarianceStamped

from conf_speed.logic import EmaFilter, raw_confidence, sigmas_from_covariance
from conf_speed.msg import Confidence


class ConfidenceNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        self.cfg = dict((k, p(k)) for k in ('sigma_xy_good', 'sigma_xy_bad',
                                             'sigma_yaw_good', 'sigma_yaw_bad'))
        raw_confidence(0.0, 0.0, self.cfg)  # 잘못된 매핑 설정이면 시작 시 바로 실패시킨다.
        self.timeout = p('pose_timeout')
        self.filter = EmaFilter(p('filter_tau'), initial=0.0)
        self.pose = None
        self.pub = rospy.Publisher(p('output_topic'), Confidence, queue_size=10)
        rospy.Subscriber(p('pose_topic'), PoseWithCovarianceStamped, self.on_pose, queue_size=10)
        rospy.Timer(rospy.Duration(1.0 / p('rate')), self.tick)

    def on_pose(self, msg):
        with self.lock:
            self.pose = msg

    def tick(self, event):
        now = rospy.Time.now()
        with self.lock:
            pose = self.pose
        out = Confidence()
        out.header.stamp = now
        if pose is None:
            out.pose_age = -1.0
            out.sigma_xy = out.sigma_yaw = float('nan')
            out.stale = True
            out.raw = 0.0
        else:
            out.pose_age = (now - pose.header.stamp).to_sec()
            out.sigma_xy, out.sigma_yaw = sigmas_from_covariance(pose.pose.covariance)
            # AMCL은 움직여야 갱신되므로 정지 중에는 오래된 값이 된다. 이때도 감속 쪽으로 둔다.
            out.stale = out.pose_age > self.timeout
            out.raw = 0.0 if out.stale else raw_confidence(out.sigma_xy, out.sigma_yaw, self.cfg)
        out.confidence = self.filter.update(out.raw, now.to_sec())
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('confidence')
    ConfidenceNode()
    rospy.spin()
