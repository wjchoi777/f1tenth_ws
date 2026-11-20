#!/usr/bin/env python
# -*- coding: utf-8 -*-
u"""전방 비상 정지 노드. /scan_raw의 전방 직사각형 구역만 보고 /safety/estop을 낸다.

roadmap 3.3의 남은 항목이다. 거리 기반 열화 트리거는 distance_trigger_node.py(M2),
거리 기반 정지는 mpc_node 안에 있고, 이 노드가 전방 비상 정지를 담당한다.

판정식은 src/conf_speed/estop.py에 있고 ROS 없이 테스트한다. 이 파일은 토픽과 서비스 연결만 한다.

정지 쪽이 항상 이긴다: mpc_node는 이 토픽이 true면 다른 어떤 계산보다 먼저 속도 0을 낸다.
한 번 걸리면 자동으로 풀리지 않는다. 해제는 /safety/estop_reset 서비스뿐이고, 사람이 부르거나
start_trial.py가 다음 trial을 시작할 때 부른다. 해제와 래치가 한 곳에만 있어야 두 노드가 서로
다른 판단을 하지 않는다.
"""
from __future__ import division

import threading

import rospy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool
from std_srvs.srv import Trigger, TriggerResponse

from conf_speed.estop import ForwardEstop, scan_zone, zone_bounds
from conf_speed.msg import EstopState


class EstopNode(object):
    def __init__(self):
        # 입력(scan, 속도)과 래치 상태를 각각 보호한다. 구역 계산이 빔 수백 개를 도는 동안
        # scan 콜백을 막지 않도록 분리했다.
        self.input_lock = threading.Lock()
        self.latch_lock = threading.Lock()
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
        rospy.loginfo('estop: 자동 해제 없음. 해제는 %s 서비스뿐이다', p('reset_service'))

        # latch 발행: 늦게 뜬 제어기도 현재 상태를 바로 받는다. 안전 신호라서 놓치면 안 된다.
        self.pub = rospy.Publisher(p('estop_topic'), Bool, queue_size=1, latch=True)
        self.state_pub = rospy.Publisher(p('state_topic'), EstopState, queue_size=10)
        rospy.Subscriber(p('scan_topic'), LaserScan, self.on_scan, queue_size=1)
        rospy.Subscriber(p('odom_topic'), Odometry, self.on_odom, queue_size=10)
        self.reset_srv = rospy.Service(p('reset_service'), Trigger, self.on_reset)
        rospy.Timer(rospy.Duration(1.0 / p('rate')), self.tick)

    def on_scan(self, scan):
        with self.input_lock:
            # queue_size 1에 최신 것만 쓴다. 비상 정지는 지난 scan을 처리하는 것이 의미가 없다.
            self.scan = scan
            self.scan_stamp = scan.header.stamp

    def on_odom(self, msg):
        with self.input_lock:
            self.speed = msg.twist.twist.linear.x

    def evaluate(self, now):
        u"""지금 입력으로 구역과 구역 안 빔을 계산한다. 주기 처리와 해제 요청이 같이 쓴다."""
        with self.input_lock:
            scan = self.scan
            stamp = self.scan_stamp
            speed = self.speed
        scan_age = None if stamp is None else (now - stamp).to_sec()
        x_min, x_max, half = zone_bounds(speed, self.cfg)
        beams, min_range = 0, float('nan')
        if scan is not None:
            beams, min_range = scan_zone(scan.ranges, scan.angle_min, scan.angle_increment,
                                         scan.range_min, scan.range_max, x_min, x_max, half)
        frame = '' if scan is None else scan.header.frame_id
        return dict(beams=beams, min_range=min_range, scan_age=scan_age, speed=speed,
                    x_min=x_min, x_max=x_max, half=half, frame=frame)

    def on_reset(self, request):
        u"""해제 요청. 원인이 남아 있으면 거부하고 그대로 걸어 둔다."""
        now = rospy.Time.now()
        state = self.evaluate(now)
        with self.latch_lock:
            ok, message = self.estop.try_reset(now.to_sec(), state['beams'], state['scan_age'])
            latched = self.estop.latched
        if ok:
            rospy.loginfo('estop: %s', message)
        else:
            rospy.logwarn('estop: 해제 거부 - %s', message)
        # 해제 결과를 바로 발행한다. 다음 주기를 기다리지 않는다.
        self.pub.publish(Bool(data=latched))
        return TriggerResponse(success=ok, message=message)

    def tick(self, event):
        now = rospy.Time.now()
        state = self.evaluate(now)
        with self.latch_lock:
            latched, reason = self.estop.update(now.to_sec(), state['beams'], state['scan_age'])
            resets = self.estop.resets
        self.pub.publish(Bool(data=latched))

        msg = EstopState()
        msg.header.stamp = now
        # 입력 scan의 frame을 그대로 쓴다. 구역 숫자가 어느 좌표계인지 bag만 보고 알 수 있게 한다.
        msg.header.frame_id = state['frame']
        msg.latched = latched
        msg.reason = reason
        msg.beams_in_zone = state['beams']
        msg.min_range = state['min_range']
        msg.min_beams = self.cfg['min_beams']
        msg.resets = resets
        msg.zone_x_min = state['x_min']
        msg.zone_x_max = state['x_max']
        msg.zone_half_width = state['half']
        msg.speed = state['speed']
        msg.scan_age = -1.0 if state['scan_age'] is None else state['scan_age']
        self.state_pub.publish(msg)

        if latched:
            rospy.logwarn_throttle(2.0,
                                   'estop: 걸림(%s) 구역 x %.2f~%.2f 빔 %d 최소 %.2fm. '
                                   '해제는 사람이 한다',
                                   reason, state['x_min'], state['x_max'], state['beams'],
                                   state['min_range'])


if __name__ == '__main__':
    rospy.init_node('estop')
    EstopNode()
    rospy.spin()
