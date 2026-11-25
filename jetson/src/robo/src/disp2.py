#!/usr/bin/env python

import importlib

import rospy
import numpy as np
import math
from math import *
from sensor_msgs.msg import LaserScan
# from nav_msgs.msg import Odometry
from std_msgs.msg import Float64, Bool , String
from ackermann_msgs.msg import AckermannDriveStamped,AckermannDrive
import os
import time
import matplotlib.pyplot as plt

class Disparity():
    def __init__(self):
        rospy.Subscriber('/scan', LaserScan, self.disparity_extender_callback)
        self.drive_pub = rospy.Publisher('/disp', AckermannDriveStamped, queue_size=10)
        # self.steer_pub = rospy.Publisher('/commands/servo/position', Float64, queue_size=10)
        # self.speed_pub = rospy.Publisher('/commands/motor/speed', Float64, queue_size=10)

        # rospy.Subscriber('odom_topic', Odometry, self.odom_callback)

        # self.max_speed = rospy.get_param('~max_speed', default=0.0)
        # self.max_steering_angle = rospy.get_param('~max_steering_angle', default=0.0)

        # self.disp_pub = rospy.Publisher("/disp", AckermannDriveStamped, queue_size=10)
        # self.bool_pub = rospy.Publisher('/control/Lane_Return', Bool, queue_size=1)
        # self.RBbool_pub = rospy.Publisher('/detect/RB', Bool, queue_size=1)
        self.DISPARITY_DIF_LOW = 0.5 #################### (?) 
        self.DISPARITY_DIF_HIGH = 3.0 #################### (?) 
        self.CAR_WIDTH = 0.2032 # 0.2032
        # self.smoothing_factor = 0.7
        # self.motor_steer = 0
        # self.current_angle = 0.5


        ########################################
        self.lidar = None              # 
        self.wall_data = 0          # 
        self.lidarRate = 0           # lidar hz 
        self.minrange=100           # 
        self.FILTER_VALUE = 10.0
        #################### disparity  #################### 
        self.list_line = []
        self.threshold = 1
        self.brake = False
        self.offset = 20     # steering offset
        self.degree_flag = False
        self.safe_range = 0.5

    def get_range(self,data, angle, deg=True):
        # angle_increment = 0.01745329238474369  #radian change
        if deg:
            angle = np.deg2rad(angle)
        dis = data.ranges[int((angle - data.angle_min) / data.angle_increment)]
        if dis < data.range_min or dis > data.range_max:
            dis = self.FILTER_VALUE
        return dis

    # def angle_filter(self, current_angle, computed_angle, max_angle_change):
    #     angle_diff = abs(computed_angle - current_angle)

    #     if angle_diff > max_angle_change:  
    #         return current_angle  
    #     else:
    #         return computed_angle  
        
    
            
####################################
    def disparity_extender_callback(self,data):
        e_stop_degree_list = []
        
        if self.degree_flag == False :
            self.degrees = [data.angle_min*180/np.pi + data.angle_increment*180/np.pi * index for index, value in enumerate(data.ranges)]
            self.degree_flag = True

        # for index, value in enumerate(data.ranges) :
        #     if abs(self.degrees[index]) < 10  and 0 < value < self.safe_range :
        #         e_stop_degree_list.append(self.degrees[index])
                
        # # print(len(e_stop_degree_list))

        # if len(e_stop_degree_list) < 30 :
        #     speed = 5.0
        #     # speed = 6000
        # elif len(e_stop_degree_list) >= 30 :
        #     speed = 0





        dis = []
        # warning = []
        # Get the measured distance of 18forward
        for angle in range(-90, 91):
            dis.append(self.get_range(data, angle))
        # print(len(dis))
        # print(len(data.ranges))

        disparities = []
        for i in range(len(dis)):
            if i == len(dis) - 1:  # 
                continue
            # If the threshold value is exceeded, it is considered that a collision may occur
            if self.DISPARITY_DIF_LOW < abs(dis[i] - dis[i + 1]) :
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


        # angle = max_index  if   max_index < 75 or max_index > 105  else 90  
        angle = max_index -90  if abs(max_index -90) > 3 else 0      #corner bump = down, corner sooweol = up            # angle = angle / 180 + 0.5
        angle =  angle* np.pi/ 180
        # angle = (-angle+self.offset)/(2*self.offset)
        
        # angle = - angle + 0.5
        # if angle > 1.0:
            # angle = 1.0
        # elif angle < 0:
            # angle = 0
        # print(max_index)
 
        
        # P_param = 10000
        # angle = (-angle+self.offset)/(2*self.offset) # for smoothing angle
        # speed = speed - P_param * (abs(angle-0.5))

        # self.speed_pub.publish(-speed)    
        # self.steer_pub.publish(0.5304) 
        
        speed = 6 # first : 5   
        P_param = 2 # max angle -> speed 
        
        speed = speed - P_param * abs(angle) #max abs(angle) =1.57
        drive_msg = AckermannDriveStamped()
        drive_msg.drive.steering_angle=angle
        drive_msg.drive.speed=-speed
        self.drive_pub.publish(drive_msg)
        # print(angle)
        # print(speed)
        # speed = max(s
        

        # self.motor_steer = (1 - self.smoothing_factor) * self.motor_steer + self.smoothing_factor * new_steer
        # self.steer_angle = self.angle_filter(self.current_angle, self.motor_steer, 0.2)
1
        
        # speed  = 0 
        # print(angle)
        # self.steer_pub.publish(self.steer_angle)

        # self.current_angle = self.steer_angle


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