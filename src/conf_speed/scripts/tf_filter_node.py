#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""rosbag의 /tf를 다시 낼 때 지정한 (부모, 자식) 변환을 뺀다. 재생 분석 전용.

실차 trial bag에는 실차 AMCL이 낸 map->odom이 들어 있다. 재생에서 새 AMCL을 돌리면서 이것까지 같이 내면
같은 프레임에 부모가 두 개인 TF가 섞여 결과가 틀어진다. 그래서 bag의 /tf는 다른 이름으로 재생하고
이 노드가 map->odom만 빼서 /tf로 넘긴다. odom->base_link(VESC 오도메트리)는 그대로 둔다.
"""
import rospy
from tf2_msgs.msg import TFMessage


def main():
    rospy.init_node('tf_filter')
    drop = set(tuple(pair) for pair in rospy.get_param('~tf_drop'))
    pub = rospy.Publisher(rospy.get_param('~output_topic'), TFMessage, queue_size=100)
    counts = dict(passed=0, dropped=0)

    def on_tf(msg):
        keep = [t for t in msg.transforms
                if (t.header.frame_id.lstrip('/'), t.child_frame_id.lstrip('/')) not in drop]
        counts['dropped'] += len(msg.transforms) - len(keep)
        counts['passed'] += len(keep)
        if keep:
            pub.publish(TFMessage(transforms=keep))

    rospy.Subscriber(rospy.get_param('~input_topic'), TFMessage, on_tf, queue_size=100)
    rospy.on_shutdown(lambda: rospy.loginfo('tf_filter passed %d dropped %d transforms',
                                            counts['passed'], counts['dropped']))
    rospy.spin()


if __name__ == '__main__':
    main()
