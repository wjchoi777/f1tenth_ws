#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""시뮬 전용 실험 장치: 휠 odometry 오차 흉내.

시뮬레이터 odom은 GT와 같아서 AMCL이 scan 없이도 위치를 맞춘다. 그러면 scan 열화가
localization에 영향을 주지 못해 실험이 성립하지 않는다. 실차 VESC odometry처럼
거리 비례 오차가 쌓이는 odom을 만들어 odom->base_link TF와 odom 토픽으로 낸다.

입력은 시뮬레이터 원본 odom(/sim/odom_true)이다. 이 노드는 '시뮬 차량' 쪽 장치이고
제어 로직이 아니므로 GT 기반 입력을 써도 된다. 제어기는 이 노드 출력만 본다.
"""
from __future__ import division

import json
import math
import random
import threading

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped
from nav_msgs.msg import Odometry
from std_msgs.msg import String


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class OdomNoiseNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        self.scale_error = p('scale_error')
        self.yaw_bias_per_m = p('yaw_bias_per_m')
        self.trans_std = p('trans_std_per_sqrt_m')
        self.yaw_std = p('yaw_std_per_sqrt_m')
        self.jump = p('reset_jump_m')
        self.seed = p('seed')
        self.odom_frame = p('odom_frame')
        self.base_frame = p('base_frame')
        self.rng = random.Random(self.seed)
        self.true_last = None
        self.est = None
        self.distance = 0.0
        self.resets = 0
        self.latest = None
        self.br = tf2_ros.TransformBroadcaster()
        self.odom_pub = rospy.Publisher(p('output_topic'), Odometry, queue_size=10)
        self.state_pub = rospy.Publisher(p('state_topic'), String, queue_size=1, latch=True)
        rospy.Subscriber(p('input_topic'), Odometry, self.on_odom, queue_size=50)
        rospy.Timer(rospy.Duration(1.0 / p('publish_rate')), self.publish)
        rospy.Timer(rospy.Duration(1.0 / p('state_rate')), self.publish_state)

    def on_odom(self, msg):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        th = yaw_of(msg.pose.pose.orientation)
        with self.lock:
            if self.true_last is None:
                self.est = [x, y, th]
            else:
                lx, ly, lth = self.true_last
                dx, dy = x - lx, y - ly
                d = math.hypot(dx, dy)
                if d > self.jump:
                    # /initialpose 순간이동은 주행이 아니므로 오차를 쌓지 않고 참값으로 맞춘다.
                    self.est = [x, y, th]
                    self.resets += 1
                else:
                    # 이전 자세 기준 전진/측면 증분으로 바꿔 실제 휠 odom처럼 차체 기준 오차를 넣는다.
                    fwd = math.cos(lth) * dx + math.sin(lth) * dy
                    side = -math.sin(lth) * dx + math.cos(lth) * dy
                    dth = math.atan2(math.sin(th - lth), math.cos(th - lth))
                    sq = math.sqrt(d)
                    # 분산이 거리에 비례하도록 해 메시지 간격(드롭 여부)과 무관한 오차가 되게 한다.
                    fwd = fwd * (1.0 + self.scale_error) + self.rng.gauss(0.0, self.trans_std * sq)
                    dth = dth + self.yaw_bias_per_m * d + self.rng.gauss(0.0, self.yaw_std * sq)
                    ex, ey, eth = self.est
                    ex += math.cos(eth) * fwd - math.sin(eth) * side
                    ey += math.sin(eth) * fwd + math.cos(eth) * side
                    eth = math.atan2(math.sin(eth + dth), math.cos(eth + dth))
                    self.est = [ex, ey, eth]
                    self.distance += d
            self.true_last = (x, y, th)
            self.latest = (msg.header.stamp, msg.twist.twist.linear.x, msg.twist.twist.angular.z)

    def publish(self, event):
        with self.lock:
            if self.latest is None:
                return
            stamp, v, w = self.latest
            ex, ey, eth = self.est
        qz, qw = math.sin(eth / 2.0), math.cos(eth / 2.0)
        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = self.odom_frame
        t.child_frame_id = self.base_frame
        t.transform.translation.x = ex
        t.transform.translation.y = ey
        t.transform.rotation.z = qz
        t.transform.rotation.w = qw
        self.br.sendTransform(t)
        o = Odometry()
        o.header.stamp = stamp
        o.header.frame_id = self.odom_frame
        o.child_frame_id = self.base_frame
        o.pose.pose.position.x = ex
        o.pose.pose.position.y = ey
        o.pose.pose.orientation.z = qz
        o.pose.pose.orientation.w = qw
        # 속도도 휠 odom처럼 같은 스케일 오차를 가진다.
        o.twist.twist.linear.x = v * (1.0 + self.scale_error)
        o.twist.twist.angular.z = w
        self.odom_pub.publish(o)

    def publish_state(self, event):
        with self.lock:
            data = dict(seed=self.seed, scale_error=self.scale_error,
                        yaw_bias_per_m=self.yaw_bias_per_m,
                        trans_std_per_sqrt_m=self.trans_std, yaw_std_per_sqrt_m=self.yaw_std,
                        distance_m=self.distance, resets=self.resets,
                        stamp=rospy.Time.now().to_sec())
        self.state_pub.publish(String(data=json.dumps(data, sort_keys=True)))


if __name__ == '__main__':
    rospy.init_node('odom_noise')
    OdomNoiseNode()
    rospy.spin()
