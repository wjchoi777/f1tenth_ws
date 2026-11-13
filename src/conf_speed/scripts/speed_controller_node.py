#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B0/B1/P 공통 주행 노드.

세 조건은 목표 속도 함수만 다르고, 경로·조향·클리핑·발행 경로는 모두 같다.
조향은 localization pose(map->base_link TF) 기반 pure pursuit다. scan으로 조향하면
위치 추정 품질이 안전성에 영향을 주지 못해 비교 자체가 의미를 잃기 때문이다.
최저 속도와 조향 클리핑은 여기서만 하고, 발행한 값을 그대로 state에 남긴다.
GT(/gt_pose)는 쓰지 않는다.
"""
from __future__ import division

import json
import math
import threading

import rospy
import tf2_ros
from ackermann_msgs.msg import AckermannDriveStamped
from std_msgs.msg import Bool, String

from conf_speed.logic import CONDITIONS, limit_command, target_speed
from conf_speed.msg import Confidence
from conf_speed.path import LapCounter, LoopPath, pure_pursuit


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class SpeedControllerNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        self.condition = p('condition')
        if self.condition not in CONDITIONS:
            raise ValueError('Unknown condition: %s' % self.condition)
        b1 = rospy.get_param('~v_b1', None)
        self.cfg = dict(v_nominal=p('v_nominal'), v_min=p('v_min'), v_max=p('v_max'),
                        v_b1=None if b1 in (None, '', 'none') else float(b1),
                        max_steering=p('max_steering'))
        if not 0 < self.cfg['v_min'] <= self.cfg['v_nominal'] <= self.cfg['v_max']:
            raise ValueError('Need 0 < v_min <= v_nominal <= v_max')
        # B1 속도가 보정되지 않았으면 주행 전에 멈춘다. 임의 값으로 달리면 비교가 틀어진다.
        target_speed(self.condition, 1.0, self.cfg)
        self.path = LoopPath.load_csv(p('path_file'))
        self.lookahead = p('lookahead')
        self.wheelbase = p('wheelbase')
        self.map_frame = p('map_frame')
        self.base_frame = p('base_frame')
        self.tf_timeout = p('tf_timeout')
        self.conf_timeout = p('confidence_timeout')
        self.enabled = p('start_enabled')
        self.conf = None
        self.laps = LapCounter(self.path.length)
        self.buffer = tf2_ros.Buffer()
        self.listener = tf2_ros.TransformListener(self.buffer)
        self.drive_pub = rospy.Publisher(p('drive_topic'), AckermannDriveStamped, queue_size=10)
        self.state_pub = rospy.Publisher(p('state_topic'), String, queue_size=10)
        rospy.Subscriber(p('confidence_topic'), Confidence, self.on_conf, queue_size=10)
        rospy.Subscriber(p('enable_topic'), Bool, self.on_enable, queue_size=10)
        rospy.Timer(rospy.Duration(1.0 / p('rate')), self.tick)

    def on_conf(self, msg):
        with self.lock:
            self.conf = msg

    def on_enable(self, msg):
        with self.lock:
            self.enabled = bool(msg.data)
        rospy.loginfo('speed_controller enabled=%s', self.enabled)

    def publish(self, now, speed, steering, state):
        cmd = AckermannDriveStamped()
        cmd.header.stamp = now
        cmd.header.frame_id = self.base_frame
        cmd.drive.speed = speed
        cmd.drive.steering_angle = steering
        self.drive_pub.publish(cmd)
        state.update(stamp=now.to_sec(), condition=self.condition, speed_cmd=speed,
                     steering_cmd=steering)
        self.state_pub.publish(String(data=json.dumps(state, sort_keys=True)))

    def tick(self, event):
        now = rospy.Time.now()
        with self.lock:
            enabled = self.enabled
            conf = self.conf
        if not enabled:
            # 비활성 상태의 0 명령은 정지이고, 최저 속도 제한 대상(주행 중 명령)이 아니다.
            self.publish(now, 0.0, 0.0, dict(mode='disabled'))
            return
        try:
            tf = self.buffer.lookup_transform(self.map_frame, self.base_frame, rospy.Time(0))
        except (tf2_ros.LookupException, tf2_ros.ConnectivityException,
                tf2_ros.ExtrapolationException) as error:
            self.publish(now, 0.0, 0.0, dict(mode='no_pose', error=str(error)))
            return
        tf_age = (now - tf.header.stamp).to_sec()
        if tf_age > self.tf_timeout:
            self.publish(now, 0.0, 0.0, dict(mode='stale_pose', tf_age=tf_age))
            return
        x = tf.transform.translation.x
        y = tf.transform.translation.y
        yaw = yaw_of(tf.transform.rotation)
        index = self.path.nearest(x, y)
        steering_raw, target = pure_pursuit(self.path, x, y, yaw, index, self.lookahead,
                                            self.wheelbase)
        s = self.path.progress(x, y, index)
        # P에서 Confidence가 없거나 오래되면 0으로 본다(최저 속도). B0/B1은 값을 쓰지 않는다.
        c, c_age = 0.0, None
        if conf is not None:
            c_age = (now - conf.header.stamp).to_sec()
            if c_age <= self.conf_timeout:
                c = conf.confidence
        speed_raw = target_speed(self.condition, c, self.cfg)
        speed, steering = limit_command(speed_raw, steering_raw, self.cfg)
        self.publish(now, speed, steering, dict(
            mode='drive', confidence_used=c, confidence_age=c_age, speed_raw=speed_raw,
            steering_raw=steering_raw, speed_clipped=speed != speed_raw,
            steering_clipped=steering != steering_raw, x=x, y=y, yaw=yaw, tf_age=tf_age,
            s=s, laps_est=self.laps.update(s),
            cross_track_est=self.path.cross_track(x, y, index), target=target))


if __name__ == '__main__':
    rospy.init_node('speed_controller')
    SpeedControllerNode()
    rospy.spin()
