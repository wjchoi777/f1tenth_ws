#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""안전 지표 d_min. 반드시 masking 안 된 /scan_raw로 계산한다.

/scan_loc을 쓰면 열화된 빔이 빠져 위험이 덜 보이므로 안전 지표가 열화에 오염된다.
"""
import rospy
from sensor_msgs.msg import LaserScan

from conf_speed.logic import d_min_of_scan
from conf_speed.msg import DMin


class DMinNode(object):
    def __init__(self):
        p = lambda name: rospy.get_param('~' + name)
        self.lo = p('angle_min')
        self.hi = p('angle_max')
        self.pub = rospy.Publisher(p('output_topic'), DMin, queue_size=40)
        rospy.Subscriber(p('scan_topic'), LaserScan, self.on_scan, queue_size=10)

    def on_scan(self, scan):
        d, angle, valid = d_min_of_scan(scan.ranges, scan.angle_min, scan.angle_increment,
                                        scan.range_min, scan.range_max, self.lo, self.hi)
        out = DMin()
        # 입력 scan의 시각을 그대로 써서 bag에서 scan과 1:1로 맞출 수 있게 한다.
        out.header = scan.header
        out.d_min = d
        out.angle = angle
        out.valid_beams = valid
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('d_min')
    DMinNode()
    rospy.spin()
