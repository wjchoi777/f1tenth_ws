cmake_minimum_required(VERSION 3.0.2)
project(conf_speed)

find_package(catkin REQUIRED COMPONENTS
  rospy
  sensor_msgs
  std_msgs
  nav_msgs
  ackermann_msgs
)

catkin_package(
  CATKIN_DEPENDS rospy sensor_msgs std_msgs nav_msgs ackermann_msgs
)

install(DIRECTORY launch config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)
