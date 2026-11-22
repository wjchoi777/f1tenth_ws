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
  MpcDebug.msg  # MPC(M3)
  EstopState.msg  # 전방 비상 정지(3.3)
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
  scripts/v_ref_node.py  # MPC(M3)
  scripts/estop_node.py  # 전방 비상 정지(3.3)
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

# ===== MPC 시작 (M3) =====
# M2 작업과 충돌을 줄이려고 MPC 관련 줄은 여기 한 덩어리로 모아 둔다.
# 위쪽 기존 블록에 들어간 MPC 줄은 add_message_files의 MpcDebug.msg와
# catkin_install_python의 v_ref_node.py 두 줄뿐이다.
#
# OSQP 경로는 환경마다 달라서 여기에 박지 않는다(AGENTS.md).
#   컨테이너: 이미지의 ENV osqp_DIR이 알려 준다
#   Jetson:   catkin_make -Dosqp_DIR=$HOME/opt/osqp/lib/cmake/osqp
# 설치와 주의사항은 docs/osqp_jetson.md.
find_package(roscpp REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(Eigen3 REQUIRED)
find_package(osqp REQUIRED)

# Melodic(GCC 7.5) 기준 C++14
add_compile_options(-std=c++14)

set(MPC_SOURCES
  src/mpc/mpc_core.cpp
  src/mpc/ref_path.cpp
)

add_executable(mpc_node src/mpc/mpc_node.cpp ${MPC_SOURCES})
target_include_directories(mpc_node PRIVATE
  ${catkin_INCLUDE_DIRS}
  ${roscpp_INCLUDE_DIRS}
  ${tf2_ros_INCLUDE_DIRS}
  ${EIGEN3_INCLUDE_DIR}
  src/mpc
)
# osqpstatic은 dl, m 의존을 전달하지 않는다(OSQP 0.6.3). 빼면 dlerror 링크 오류가 난다.
target_link_libraries(mpc_node
  ${catkin_LIBRARIES}
  ${roscpp_LIBRARIES}
  ${tf2_ros_LIBRARIES}
  osqp::osqpstatic
  ${CMAKE_DL_LIBS}
  m
)
# MpcDebug.msg 헤더가 먼저 생성돼야 한다
add_dependencies(mpc_node ${${PROJECT_NAME}_EXPORTED_TARGETS} ${catkin_EXPORTED_TARGETS})

if(CATKIN_ENABLE_TESTING)
  # catkin_make run_tests_conf_speed 로 돈다. ROS master가 필요 없다.
  catkin_add_gtest(test_mpc_core src/mpc/test_mpc_core.cpp ${MPC_SOURCES})
  target_include_directories(test_mpc_core PRIVATE ${EIGEN3_INCLUDE_DIR} src/mpc)
  # 실제 course_straight.csv를 읽는 테스트에 경로를 넘긴다
  target_compile_definitions(test_mpc_core PRIVATE
    CONF_SPEED_CONFIG_DIR="${CMAKE_CURRENT_SOURCE_DIR}/config")
  target_link_libraries(test_mpc_core osqp::osqpstatic ${CMAKE_DL_LIBS} m)
endif()
# ===== MPC 끝 (M3) =====
