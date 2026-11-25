#!/usr/bin/env python
#coding=utf-8

import rospy
import numpy as np
from sensor_msgs.msg import LaserScan
from ackermann_msgs.msg import AckermannDrive, AckermannDriveStamped
from nav_msgs.msg import Odometry
from tf.transformations import euler_from_quaternion
import math

rospy.init_node("disparity_extender")
# speed_param = rospy.get_param('~speed_param', 3.5) # Car driving speed
# P_param = rospy.get_param('~P_param', 0.0) # According to the proportion of the corner car turning and decelerating

FILTER_VALUE = 10.0
# Get the distance measured by lidar
def get_range(data, angle, deg=True):     #lidar
    if deg:
        angle = np.deg2rad(angle)
    dis = data.ranges[int((angle - data.angle_min) / data.angle_increment)]    # dis
    if dis < data.range_min or dis > data.range_max:
        dis = FILTER_VALUE
    return dis

DISPARITY_DIF = 0.6 # The threshold to determine whether to touch an obstacle
CAR_WIDTH = 0.16 # Trolley width, from simulator of params.yaml get

# Callback function for laser data/scan
def disparity_extender_callback(data):

    dis = []
    # Get the measured distance of 18orward
    for angle in range(-90, 91):
        dis.append(get_range(data, angle))

    disparities = []
    for i in range(len(dis)):
        if i == len(dis) - 1:
            continue
        # If the threshold value is exceeded, it is considered that a collision may occur
        if abs(dis[i] - dis[i + 1]) > DISPARITY_DIF:
            min_dis = min(dis[i], dis[i + 1]) # Calculate the minimum distance that may collide
            angle_range = math.ceil(
                math.degrees(math.atan(CAR_WIDTH / 2 / min_dis))) # 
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
    # speed = 3.5
    speed = speed_param - P_param * abs(angle)
    
    drive_msg = AckermannDriveStamped()
    drive_msg.drive.steering_angle=angle
    drive_msg.drive.speed=speed
    drive_pub.publish(drive_msg)

if __name__ == '__main__': 
  try:
    scan_sub = rospy.Subscriber('/scan', LaserScan, disparity_extender_callback)
    drive_pub = rospy.Publisher('/drive', AckermannDriveStamped, queue_size=1)
    rospy.spin()
    
  except rospy.ROSInterruptException:
    pass
