#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""config의 base_link → laser 오프셋을 static TF로 낸다.

tf의 static_transform_publisher는 값을 launch 인자로만 받아서 숫자가 launch에 박힌다.
오프셋을 config(car_bringup.yaml)에 두고 실측 후 한 곳만 고치려고 이 노드를 쓴다.
"""
import math

import rospy
import tf2_ros
from geometry_msgs.msg import TransformStamped


def main():
    rospy.init_node('laser_static_tf')
    c = dict((k, rospy.get_param('~' + k)) for k in
             ('parent_frame', 'child_frame', 'x', 'y', 'z', 'yaw'))
    t = TransformStamped()
    t.header.stamp = rospy.Time.now()
    t.header.frame_id = c['parent_frame']
    t.child_frame_id = c['child_frame']
    t.transform.translation.x = float(c['x'])
    t.transform.translation.y = float(c['y'])
    t.transform.translation.z = float(c['z'])
    yaw = float(c['yaw'])
    t.transform.rotation.z = math.sin(yaw / 2.0)
    t.transform.rotation.w = math.cos(yaw / 2.0)
    # static TF는 latch되므로 한 번만 보내고 노드는 살아 있기만 하면 된다.
    broadcaster = tf2_ros.StaticTransformBroadcaster()
    broadcaster.sendTransform(t)
    rospy.loginfo('static TF %s -> %s: x=%.3f y=%.3f z=%.3f yaw=%.3f', c['parent_frame'],
                  c['child_frame'], t.transform.translation.x, t.transform.translation.y,
                  t.transform.translation.z, yaw)
    rospy.spin()


if __name__ == '__main__':
    main()
