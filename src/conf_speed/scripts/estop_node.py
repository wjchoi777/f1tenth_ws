#!/usr/bin/env python
# -*- coding: utf-8 -*-
u"""전방 비상 정지 노드. /scan_raw의 전방 직사각형 구역만 보고 /safety/estop을 낸다.

roadmap 3.3의 남은 항목이다. 거리 기반 열화 트리거는 distance_trigger_node.py(M2),
거리 기반 정지는 mpc_node 안에 있고, 이 노드가 전방 비상 정지를 담당한다.

판정식은 src/conf_speed/estop.py에 있고 ROS 없이 테스트한다. 이 파일은 토픽 연결만 한다.

정지 쪽이 항상 이긴다: mpc_node는 이 토픽이 true면 다른 어떤 계산보다 먼저 속도 0을 낸다.
해제는 이 노드가 한다(장애물이 사라지고 차가 멈춘 뒤). mpc_node는 받은 값을 그대로 쓴다.
"""
from __future__ import division

import threading

import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool

from conf_speed.estop import ForwardEstop, scan_zone, zone_bounds
from conf_speed.msg import EstopState


class EstopNode(object):
    def __init__(self):
        self.lock = threading.Lock()
        p = lambda name: rospy.get_param('~' + name)
        zone = p('zone')
        latch = p('latch')
        # 차 폭은 course.yaml 한 곳에서만 읽는다. launch가 course를 ns로 올려 준다.
        self.cfg = dict(car_width=rospy.get_param('~course/vehicle/width'),
                        lateral_margin=zone['lateral_margin'],
                        front_offset=zone['front_offset'],
                        decel=zone['decel'],
                        reaction_time=zone['reaction_time'],
                        margin=zone['margin'],
                        min_beams=latch['min_beams'],
                        hold_s=latch['hold_s'],
                        release_speed=latch['release_speed'],
                        scan_timeout=latch['scan_timeout'])
        # 설정이 모순되면 시작할 때 바로 실패시킨다. 주행 중에 알면 늦다.
        zone_bounds(0.0, self.cfg)
        self.estop = ForwardEstop(self.cfg)

        self.scan = None
        self.scan_stamp = None
        self.speed = 0.0

        x_min, x_max, half = zone_bounds(0.0, self.cfg)
        rospy.loginfo('estop: 구역 x %.2f~%.2f(정지시) 반폭 %.3f min_beams %d scan %s',
                      x_min, x_max, half, self.cfg['min_beams'], p('scan_topic'))

        # latch 발행: 늦게 뜬 제어기도 현재 상태를 바로 받는다. 안전 신호라서 놓치면 안 된다.
        self.pub = rospy.Publisher(p('estop_topic'), Bool, queue_size=1, latch=True)
        self.state_pub = rospy.Publisher(p('state_topic'), EstopState, queue_size=10)
        rospy.Subscriber(p('scan_topic'), LaserScan, self.on_scan, queue_size=1)
        rospy.Subscriber(p('odom_topic'), Odometry, self.on_odom, queue_size=10)
        rospy.Timer(rospy.Duration(1.0 / p('rate')), self.tick)

    def on_scan(self, scan):
        with self.lock:
            # queue_size 1에 최신 것만 쓴다. 비상 정지는 지난 scan을 처리하는 것이 의미가 없다.
            self.scan = scan
            self.scan_stamp = scan.header.stamp

    def on_odom(self, msg):
        with self.lock:
            self.speed = msg.twist.twist.linear.x

    def tick(self, event):
        now = rospy.Time.now()
        with self.lock:
            scan = self.scan
            stamp = self.scan_stamp
            speed = self.speed

        scan_age = None if stamp is None else (now - stamp).to_sec()
        x_min, x_max, half = zone_bounds(speed, self.cfg)
        beams, min_range = 0, float('nan')
        if scan is not None:
            beams, min_range = scan_zone(scan.ranges, scan.angle_min, scan.angle_increment,
                                         scan.range_min, scan.range_max, x_min, x_max, half)

        latched, reason = self.estop.update(now.to_sec(), beams, scan_age, speed)
        self.pub.publish(Bool(data=latched))

        state = EstopState()
        state.header.stamp = now
        # 입력 scan의 frame을 그대로 쓴다. 구역 숫자가 어느 좌표계인지 bag만 보고 알 수 있게 한다.
        state.header.frame_id = '' if scan is None else scan.header.frame_id
        state.latched = latched
        state.reason = reason
        state.beams_in_zone = beams
        state.min_range = min_range
        state.min_beams = self.cfg['min_beams']
        state.zone_x_min = x_min
        state.zone_x_max = x_max
        state.zone_half_width = half
        state.speed = speed
        state.scan_age = -1.0 if scan_age is None else scan_age
        self.state_pub.publish(state)

        if latched:
            rospy.logwarn_throttle(1.0, 'estop: 걸림(%s) 구역 x %.2f~%.2f 빔 %d 최소 %.2fm',
                                   reason, x_min, x_max, beams, min_range)


if __name__ == '__main__':
    rospy.init_node('estop')
    EstopNode()
    rospy.spin()
