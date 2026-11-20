#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AMCL 출력(/amcl_pose, /particlecloud)에서 Quality 후보 신호를 계산해 /quality로 낸다.

AMCL이 pose를 낼 때마다 한 번 낸다. 타이머로 내면 같은 값이 여러 번 기록되어 구간 통계가 갱신 횟수가 아니라
시간에 가중되고, 정지 중(AMCL 미갱신) 값이 과대 반영된다.
이 노드의 출력은 기록과 분석용이다. 제어기는 Confidence만 쓴다.
"""
from __future__ import division

import threading

import rospy
from geometry_msgs.msg import PoseArray, PoseWithCovarianceStamped

from conf_speed.course import load_course
from conf_speed.logic import sigmas_from_covariance
from conf_speed.msg import Quality
from conf_speed.quality import corridor_lateral, particle_spread, project_covariance
from conf_speed.trial import yaw_from_quaternion


class QualityNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        # 복도 축은 course.yaml 한 곳에서 읽는다. 맵을 다시 만들면 거기만 고친다.
        course = load_course(p('course_file'))
        self.corridor = course['corridor']
        self.heading = self.corridor['heading']
        self.cloud = None
        self.cloud_t = None
        self.pub = rospy.Publisher(p('output_topic'), Quality, queue_size=20)
        rospy.Subscriber(p('cloud_topic'), PoseArray, self.on_cloud, queue_size=2)
        rospy.Subscriber(p('pose_topic'), PoseWithCovarianceStamped, self.on_pose, queue_size=20)

    def on_cloud(self, msg):
        # 파티클 수천 개의 통계는 여기서 한 번만 계산해 두고 pose 콜백에서는 재사용한다.
        xs = [q.position.x for q in msg.poses]
        ys = [q.position.y for q in msg.poses]
        yaws = [yaw_from_quaternion(q.orientation.x, q.orientation.y, q.orientation.z, q.orientation.w)
                for q in msg.poses]
        spread = particle_spread(xs, ys, yaws, self.heading)
        with self.lock:
            self.cloud = spread
            self.cloud_t = msg.header.stamp

    def on_pose(self, msg):
        cov = msg.pose.covariance
        out = Quality()
        out.header = msg.header
        out.sigma_xy, out.sigma_yaw = sigmas_from_covariance(cov)
        out.sigma_along, out.sigma_cross = project_covariance(cov, self.heading)
        p = msg.pose.pose.position
        out.lateral = corridor_lateral(p.x, p.y, self.corridor)
        with self.lock:
            cloud, cloud_t = self.cloud, self.cloud_t
        if cloud is None:
            out.particle_count = 0
            out.spread_along = out.spread_cross = out.spread_yaw = float('nan')
            out.cloud_age = -1.0
        else:
            out.particle_count = cloud['count']
            out.spread_along, out.spread_cross, out.spread_yaw = cloud['along'], cloud['cross'], cloud['yaw']
            out.cloud_age = (msg.header.stamp - cloud_t).to_sec()
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('quality')
    QualityNode()
    rospy.spin()
