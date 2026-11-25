#!/usr/bin/env python

import importlib

import rospy
import numpy as np
import math
from sensor_msgs.msg import LaserScan
# from nav_msgs.msg import Odometry
from std_msgs.msg import Float64, Bool , String
from ackermann_msgs.msg import AckermannDriveStamped
import os
import time
import matplotlib.pyplot as plt

class Disparity():
    def __init__(self):
        rospy.Subscriber('/scan', LaserScan, self.disparity_extender_callback)
        # self.drive_pub = rospy.Publisher('/disp', AckermannDriveStamped, queue_size=10)
        self.speed_pub = rospy.Publisher('/commands/motor/speed', Float64, queue_size=10)
        self.steer_pub = rospy.Publisher('/commands/servo/position', Float64, queue_size=10)

        # rospy.Subscriber('odom_topic', Odometry, self.odom_callback)

        # self.max_speed = rospy.get_param('~max_speed', default=0.0)
        # self.max_steering_angle = rospy.get_param('~max_steering_angle', default=0.0)

        # self.disp_pub = rospy.Publisher("/disp", AckermannDriveStamped, queue_size=10)
        # self.bool_pub = rospy.Publisher('/control/Lane_Return', Bool, queue_size=1)
        # self.RBbool_pub = rospy.Publisher('/detect/RB', Bool, queue_size=1)
        self.DISPARITY_DIF = 0.1#################### (?) 
        self.CAR_WIDTH = 0.2032


        ########################################
        self.lidar = None              # 
        self.wall_data = 0          # 
        self.lidarRate = 0           # lidar hz 
        self.minrange=100           # 
        self.FILTER_VALUE = 10.0
        #################### disparity  ####################
        self.offset =10     # 
        self.list_line = []
        self.threshold = 1
        self.brake = False
    def get_range(self,data, angle, deg=True):
        # angle_increment = 0.01745329238474369  #radian change
        if deg:
            angle = np.deg2rad(angle)
        dis = data.ranges[int((angle - data.angle_min) / data.angle_increment)]
        if dis < data.range_min or dis > data.range_max:
            dis = self.FILTER_VALUE
        return dis
        
    
            
####################################
    def disparity_extender_callback(self,data):

        dis = []
        warning = []
        # Get the measured distance of 18forward
        for angle in range(-90, 91):
            dis.append(self.get_range(data, angle))
            if abs(angle) <= 18 :
                warning.append(self.get_range(data, angle))
        # print(len(dis))
        # print(len(data.ranges))

        disparities = []
        for i in range(len(dis)):
            if i == len(dis) - 1:  # 
                continue
            # If the threshold value is exceeded, it is considered that a collision may occur
            if abs(dis[i] - dis[i + 1]) > self.DISPARITY_DIF:
                min_dis = min(dis[i], dis[i + 1]) # Calculate the minimum distance that may collide
                angle_range = math.ceil(
                    math.degrees(math.atan(self.CAR_WIDTH / 2 / min_dis))) # 
                angle_range += 15 # 
                # 
                side_range = range(int(i - angle_range + 1), i + 1) if dis[i + 1] == min_dis else range(i + 1, int(i + 1 + angle_range))
                disparities.append((min_dis, side_range))

        # 
        for min_dis, side_range in disparities:
            for i in side_range:
                if i >= 0 and i < len(dis):
                    dis[i] = min(dis[i], min_dis)

        max_index = np.argmax(dis) # 
        max_dis = dis[max_index]

        # 
        angle = max_index - 90 if abs(max_index - 90) > 15 else 0
        angle = angle * np.pi / 180
        angle = -angle+0.5
        if angle > 1.0:
            angle = 1.0
        elif angle < 0.0:
            angle = 0.0
        # angle = (angle + 90) / 180
        # speed = 3.5
        for TTC in warning :
            if TTC < self.threshold :
                speed = 0
                self.brake = True 
                # print("AEB!!")

            else:
                self.brake = False
        # print(self.brake)
        if self.brake == True :
                speed =0 
                angle = 0.5
        else :
            # speed = self.max_speed - P_param * abs(angle)
            speed = 2000
        # P_param = 10
        # speed = speed_param - P_param * abs(angle)

        # drive_msg = AckermannDriveStamped()
        # drive_msg.drive.steering_angle=angle
        # drive_msg.drive.speed=speed
        # self.drive_pub.publish(drive_msg)
        
        # print(angle)
        self.speed_pub.publish(speed)
        self.steer_pub.publish(angle)


    ############################################################################################################################################################|            

# createTrackbar
def nothing(a=1):
    return
        
def run():
    rospy.init_node('Disparity')
    Disparity()
    rospy.spin()

if __name__=='__main__':
    run()