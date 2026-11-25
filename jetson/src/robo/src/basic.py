#!/usr/bin/env python

import rospy
from std_msgs.msg import Float64
from geometry_msgs.msg import Twist

class RCCarControl:
    def __init__(self):
        rospy.init_node('rc_car_control')
        

        self.motor_pub = rospy.Publisher('/commands/motor/speed', Float64, queue_size=10)
        self.servo_pub = rospy.Publisher('/commands/servo/position', Float64, queue_size=10)
        
# asdzzdas
        self.keyboard_control()

    def keyboard_control(self):
        rate = rospy.Rate(10)  

        while not rospy.is_shutdown():

            self.motor_pub.publish(1000)
            self.servo_pub.publish(0.7)

            rate.sleep()

if __name__ == '__main__':
    try:
        rc_car_control = RCCarControl()
        rospy.spin()
    except rospy.ROSInterruptException:
        pass