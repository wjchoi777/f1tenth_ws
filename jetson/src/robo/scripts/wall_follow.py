#!/usr/bin/env python3  
#-*- coding: utf-8 -*-

import rospy
from sensor_msgs.msg import LaserScan
from ackermann_msgs.msg import AckermannDriveStamped
from math import *

class Wall_follow:
    def __init__(self):
        rospy.init_node("wall_follow")
        # self.pub = rospy.Publisher("/nav",Twist, queue_size=1)
        rospy.Subscriber("/scan",LaserScan, self.lidar_CB) 
        self.drive_pub = rospy.Publisher("/vesc/low_level/ackermann_cmd_mux/input/teleop",AckermannDriveStamped, queue_size=10) 
        self.scan_msg = LaserScan()
        self.drive_msg = AckermannDriveStamped()


        self.velocity = 0
        self.length = self.velocity *0.2 
        self.Disered_Distance_Left = 1.6784/2 # 원하는 벽 거리(폭의 절반)
        self.error = 0
        self.error_old = 0
        self.error_s = 0
        self.error_d = 0

    def lidar_CB(self,msg):
        self.scan_msg= msg

        degree_min = self.scan_msg.angle_min * 180/pi
        degree_max = self.scan_msg.angle_max * 180/pi
        degree_angle_increment = self.scan_msg.angle_increment * 180/pi
        degrees = [degree_min + degree_angle_increment * index for index, value in enumerate(self.scan_msg.ranges)] #각도값

        self.error = self.follow_Right(degrees, self.Disered_Distance_Left)
        self.pid_control(self.error)

        # for index, value in enumerate(self.scan_msg.ranges):
        #     if -90.5 < degrees[index] < -89.5 and 0 < value < 1:
        #         print(degrees[index])
        #         print(index)
        #     if -30.5 < degrees[index] < -29.5 and 0 < value < 10:
        #         print(degrees[index])
        #         print(index)
        #         print("------------")


    def follow_Right(self, degrees, Disered_Distance_Left):
        #오른쪽 벽 따라감
        a,b,theta=self.get_a_b_theta(self.scan_msg, degrees)

        alpha = atan((a*cos(theta)-b)/a*sin(theta))

        D_current = b*cos(alpha)
        D_further = D_current + self.length*sin(alpha)

        error = D_further - Disered_Distance_Left

        return error

    def get_a_b_theta(self,msg,degrees):
        # 코스에 따라 필요한 각도 달라 질 수 있음
        a = msg.ranges[420] # -30도
        b = msg.ranges[180] # -90도 
        theta = -degrees[180] + degrees[420]

        return a, b, theta
    
    def pid_control(self, error):
        # rate = rospy.Rate(10)  

        kp = 1 
        ki = 0
        kd = 0
        self.error_s += error
        self.error_d = error - self.error_old

        angle = kp * error + kd * self.error_d + ki * self.error_s

        if angle < -0.34:
            angle = -0.34
        elif angle > 0.34:
            angle = 0.34

        print(error)
        # print(self.error_old)
        # print(self.error_s)
        # print(self.error_d)
        print(-angle)
        print("------------")

        self.error_old = error

        self.drive_msg.header.frame_id = "laser"
        self.drive_msg.drive.steering_angle = -angle
        self.drive_msg.drive.speed = self.velocity

        for _ in range(1000):  # To ensure publishing in the loop for 1 second at 1000 Hz
             self.drive_pub.publish(self.drive_msg)


def main():
    try:
        wall_follow = Wall_follow()
        rospy.spin()
    except rospy.ROSInterruptException:
        pass

if __name__=="__main__":
    main()