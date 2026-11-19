cmake_minimum_required(VERSION 3.0.2)
project(conf_speed)

find_package(catkin REQUIRED COMPONENTS
  rospy
  sensor_msgs
  std_msgs
  nav_msgs
  ackermann_msgs
  geometry_msgs
  message_generation
)

# 노드와 분석 도구가 같은 계산식(src/conf_speed)을 쓰도록 Python 모듈로 설치한다.
catkin_python_setup()

add_message_files(FILES
  Confidence.msg
  DMin.msg
  Quality.msg
)

generate_messages(DEPENDENCIES std_msgs)

catkin_package(
  CATKIN_DEPENDS rospy sensor_msgs std_msgs nav_msgs ackermann_msgs geometry_msgs message_runtime
)

install(DIRECTORY launch config
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION}
)

catkin_install_python(PROGRAMS
  scripts/scan_mask_node.py
  scripts/odom_noise_node.py
  scripts/confidence_node.py
  scripts/d_min_node.py
  scripts/speed_controller_node.py
  scripts/segment_trigger_node.py
  scripts/trial_distance_node.py
  scripts/static_tf_node.py
  scripts/quality_node.py
  scripts/distance_trigger_node.py
  scripts/tf_filter_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)
