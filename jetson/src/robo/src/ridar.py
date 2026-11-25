#!/usr/bin/env python

import rospy
from std_msgs.msg import Float64
from sensor_msgs.msg import LaserScan
from math import *
class Webot_control:
    def __init__(self):
        rospy.init_node("webot_node")
        self.webot_ctrl_pub = rospy.Publisher("/commands/motor/speed",Float64,queue_size=1)
        rospy.Subscriber("/scan",LaserScan,self.Laser_CB)
        self.rate = rospy.Rate(10)
        self.laser_msg = LaserScan()
        self.safe_range = 0.30

    def Laser_CB(self,msg):
        # print("angle_min_degree:", {msg.angle_min*180/pi}) #-135
        # print("angle_max_degree:", {msg.angle_max*180/pi}) #135
        # print("angle_increment_degree: ",{msg.angle_increment*180/pi}) #0.2499999
        # print("range_min:",{msg.range_min}) # 0.02
        # print("range_max:", {msg.range_max}) # 30
        print("---------------------")
        # print(msg.ranges)
        # num = 0
        # degrees = [(msg.angle_min + msg.angle_increment * index)*180/pi for index, value in enumerate(msg.ranges)]
        
        # for index, value in enumerate(msg.ranges):
        #     if 150 < abs(degrees[index]) and 0< value <self.safe_range:
        #         num=+1
        #     else :
        #         pass
        # if num > 10:
        #     speed = 0
        #     print("stop")
        # else : 
        #     speed = 1000
        #     print("go")

        # self.webot_ctrl_pub.publish(speed)
                
                

def main():
    webot_control = Webot_control()
    rospy.spin()

if __name__=="__main__":
    main()