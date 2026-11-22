# -*- coding: utf-8 -*-
"""trial 운영 도구(tools/set_initial_pose.py, tools/start_trial.py)가 같이 쓰는 ROS 헬퍼.

이 모듈의 함수는 모터·서보 명령을 내지 않는다. 주행 거리 리셋, AMCL 초기 위치, 상태 읽기만 한다.
"""
from __future__ import division

import json
import os
import subprocess

import rospy
import rostopic
from geometry_msgs.msg import PoseWithCovarianceStamped
from std_msgs.msg import String
from std_srvs.srv import Trigger

from conf_speed.trial import initialpose_values, pose_error, yaw_from_quaternion

PKG = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
REPO = os.path.dirname(os.path.dirname(PKG))


def make_initialpose(cfg):
    v = initialpose_values(cfg['start_pose'], cfg['initial_cov_xy'], cfg['initial_cov_yaw'])
    msg = PoseWithCovarianceStamped()
    msg.header.frame_id = cfg['tools']['map_frame']
    msg.header.stamp = rospy.Time.now()
    msg.pose.pose.position.x = v['x']
    msg.pose.pose.position.y = v['y']
    msg.pose.pose.orientation.z = v['qz']
    msg.pose.pose.orientation.w = v['qw']
    msg.pose.covariance = v['covariance']
    return msg


def wait_json(topic, timeout):
    try:
        msg = rospy.wait_for_message(topic, String, timeout=timeout)
    except rospy.ROSException:
        return None
    return json.loads(msg.data)


def reset_distance(cfg, timeout=5.0):
    name = cfg['distance']['reset_service']
    rospy.wait_for_service(name, timeout=timeout)
    resp = rospy.ServiceProxy(name, Trigger)()
    if not resp.success:
        raise RuntimeError('distance reset failed: %s' % resp.message)
    return resp.message


def reset_estop(cfg, timeout=5.0):
    u"""전방 비상 정지 래치를 푼다. trial 시작 때 부른다.

    비상 정지는 자동으로 풀리지 않으므로(docs/estop.md), 지난 trial에서 걸린 채로 남아 있으면
    다음 trial이 출발하지 못한다. 전방에 장애물이 있거나 scan이 끊긴 상태면 노드가 해제를
    거부하는데, 그것은 설정이 아직 안 됐다는 뜻이라 trial을 시작하지 않고 멈춘다.
    """
    name = cfg['tools'].get('estop_reset_service')
    if not name:
        return 'estop_reset_service가 trial.yaml에 없어 건너뛴다'
    try:
        rospy.wait_for_service(name, timeout=timeout)
    except rospy.ROSException:
        # 바퀴 띄운 점검에서 car.launch estop:=false로 띄울 수 있다. 그 사실을 기록에 남긴다.
        return 'estop reset service(%s)가 없다 - estop 노드가 꺼져 있다' % name
    resp = rospy.ServiceProxy(name, Trigger)()
    if not resp.success:
        raise RuntimeError('estop reset failed: %s' % resp.message)
    return resp.message


def send_initial_pose(cfg, wait_amcl=True):
    """출발점 좌표를 /initialpose로 보내고, AMCL이 그 근처로 수렴했는지 확인한다.

    AMCL은 정지 상태에서 새 /amcl_pose를 늦게 낼 수 있어서 수렴할 때까지 일정 간격으로 다시 보낸다.
    결과(오차, 수렴 여부)는 trial 기록에 남겨 출발 조건 변동을 나중에 볼 수 있게 한다.
    """
    t = cfg['tools']
    pub = rospy.Publisher(t['initialpose_topic'], PoseWithCovarianceStamped, queue_size=1, latch=True)
    deadline = rospy.get_time() + 5.0
    while pub.get_num_connections() == 0 and rospy.get_time() < deadline:
        rospy.sleep(0.1)
    if pub.get_num_connections() == 0:
        raise RuntimeError('no subscriber on %s (is AMCL running?)' % t['initialpose_topic'])
    result = dict(sent=0, converged=False, position_error=None, yaw_error=None, std_xy=None)
    if not wait_amcl:
        pub.publish(make_initialpose(cfg))
        result['sent'] = 1
        return result
    latest = {}

    def on_pose(msg):
        latest['msg'] = msg

    sub = rospy.Subscriber(t['amcl_pose_topic'], PoseWithCovarianceStamped, on_pose, queue_size=1)
    try:
        end = rospy.get_time() + t['amcl_wait_s']
        next_send = 0.0
        while rospy.get_time() < end and not rospy.is_shutdown():
            now = rospy.get_time()
            if now >= next_send:
                latest.pop('msg', None)
                pub.publish(make_initialpose(cfg))
                result['sent'] += 1
                next_send = now + t['initialpose_resend_s']
            msg = latest.get('msg')
            if msg is not None:
                p, q = msg.pose.pose.position, msg.pose.pose.orientation
                d, dyaw = pose_error(cfg['start_pose'], p.x, p.y,
                                     yaw_from_quaternion(q.x, q.y, q.z, q.w))
                cov = msg.pose.covariance
                result.update(position_error=d, yaw_error=dyaw,
                              std_xy=max(cov[0], cov[7]) ** 0.5,
                              amcl_x=p.x, amcl_y=p.y)
                if d <= t['amcl_position_tol'] and dyaw <= t['amcl_yaw_tol']:
                    result['converged'] = True
                    break
            rospy.sleep(0.05)
    finally:
        sub.unregister()
    return result


def read_battery(cfg):
    """VESC 입력 전압. vesc_msgs가 없는 환경(개발 컨테이너)에서는 None을 돌려준다."""
    topic = cfg['tools']['vesc_state_topic']
    try:
        cls, real_topic, _ = rostopic.get_topic_class(topic)
        if cls is None:
            return None
        msg = rospy.wait_for_message(real_topic, cls, timeout=cfg['tools']['battery_wait_s'])
        return float(msg.state.voltage_input)
    except (rospy.ROSException, AttributeError, ImportError):
        return None


def git_info():
    def run(*args):
        try:
            return subprocess.check_output(('git', '-C', REPO) + args).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    return dict(commit=run('rev-parse', 'HEAD'), branch=run('rev-parse', '--abbrev-ref', 'HEAD'),
                dirty=bool(run('status', '--porcelain', '--', 'src')))
