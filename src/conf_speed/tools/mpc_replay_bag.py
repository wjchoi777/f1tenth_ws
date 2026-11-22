#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""rosbag으로 MPC를 열린 루프로 돌려 명령과 풀이 시간을 기록한다. 차는 움직이지 않는다.

예) python tools/mpc_replay_bag.py ~/conf_speed_trials/trial_001/run.bag \
        --out /tmp/mpc_replay/trial_001 --condition B0

bag의 /amcl_pose, /odom, /trial/distance, /confidence를 MPC에 넣고, MPC가 낸 명령을 받아 CSV로
남긴다. 열린 루프라서 볼 수 있는 것은 "그 상황에서 MPC가 무엇을 명령했겠는가"와 풀이 시간까지다.
궤적, d_min, 충돌은 실차로만 본다(docs/experiment_design.md 6.5).

안전:
  - 실차 roscore와 다른 master 포트를 쓰고 use_sim_time을 켠다(AGENTS.md).
  - MPC 출력은 기본값이 /replay/ackermann_cmd다. 실수로 차에 명령이 가지 않게 한 것이다.
  - bag 안의 /ackermann_cmd는 /bag/ackermann_cmd로 바꿔 재생한다. 기록된 명령과 새로 계산한
    명령이 같은 토픽에서 섞이면 분석이 틀어진다.

pose는 bag에 녹화된 AMCL 결과(/amcl_pose)를 그대로 쓴다. AMCL을 다시 돌리지 않는다. masking
레벨을 바꿔 AMCL과 Quality를 다시 계산하는 쪽은 M2의 재생 도구다(experiment_design.md 6.6).

읽을 때 주의: speed_cmd는 "지금 측정 속도에서 한 주기 뒤 속도"다. 열린 루프라서 bag의 측정
속도는 명령과 무관하게 녹화된 값 그대로 흘러간다. 그래서 v_ref가 낮아져도 speed_cmd는 v_ref로
수렴하지 않고 "최대 감속 한 단계만큼 낮은 값"에 머문다. 이것이 정상이며 감속 추종을 보려면
실차로 봐야 한다. 이 도구로 볼 것은 모드 전환, 명령의 부호와 크기, 제약 위반 여부, 풀이 시간이다.
"""
from __future__ import division, print_function

import argparse
import atexit
import csv
import datetime
import json
import os
import platform
import signal
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(PKG))

FIELDS = ['t', 'mode', 'note', 'e_y', 'e_psi', 'path_s', 'curvature', 'e_y_predicted',
          'e_psi_predicted', 'v', 'v_ref_in', 'v_ref_used', 'v_ref_age', 'speed_cmd',
          'steering_cmd', 'accel_cmd', 'solved', 'solver_status', 'iterations', 'solve_time_ms',
          'solve_fail_count', 'slack_used', 'slack_max', 'e_y_limit', 'pose_age', 'confidence',
          'confidence_age', 'confidence_stale', 'distance', 'has_distance']

# QP를 아예 돌리지 않는 모드. 여기서 solved=False인 것은 풀이 실패가 아니다.
NO_QP_MODES = ('estop', 'estop_lost', 'disabled', 'no_pose', 'stale_pose', 'stop_hard')

PROCS = []


def git_info():
    def run(args):
        try:
            return subprocess.check_output(('git', '-C', REPO) + args).strip()
        except (subprocess.CalledProcessError, OSError):
            return None
    return dict(commit=run(('rev-parse', 'HEAD')), branch=run(('rev-parse', '--abbrev-ref', 'HEAD')),
                dirty=bool(run(('status', '--porcelain'))))


def spawn(args, env, log_path):
    stream = open(log_path, 'w')
    proc = subprocess.Popen(args, env=env, stdout=stream, stderr=subprocess.STDOUT,
                            preexec_fn=os.setsid)
    PROCS.append((proc, stream))
    return proc


def shutdown():
    # 검증용으로 띄운 프로세스는 전부 끈다(AGENTS.md). 프로세스 그룹째 보낸다.
    for proc, stream in reversed(PROCS):
        if proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGINT)
            except OSError:
                pass
    deadline = time.time() + 10.0
    for proc, stream in reversed(PROCS):
        while proc.poll() is None and time.time() < deadline:
            time.sleep(0.2)
        if proc.poll() is None:
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except OSError:
                pass
        stream.close()
    del PROCS[:]


def bag_info(bag, env):
    out = subprocess.check_output(('rosbag', 'info', '--yaml', bag), env=env)
    import yaml
    return yaml.safe_load(out)


def main():
    parser = argparse.ArgumentParser(description='rosbag으로 MPC 열린 루프 점검')
    parser.add_argument('bag')
    parser.add_argument('--out', required=True, help='CSV와 manifest를 쓸 폴더')
    parser.add_argument('--condition', default='B0', choices=('B0', 'B1', 'P'))
    parser.add_argument('--b1-speed', default='none', help='B1 고정 속도(m/s)')
    parser.add_argument('--port', type=int, default=11399,
                        help='이 도구용 roscore 포트. 실차 roscore(11311)와 달라야 한다')
    parser.add_argument('--rate', type=float, default=1.0, help='rosbag play 속도')
    parser.add_argument('--pose-source', default='amcl_pose', choices=('amcl_pose', 'tf'))
    parser.add_argument('--drive-topic', default='/replay/ackermann_cmd',
                        help='MPC 출력 토픽. 차로 가는 토픽을 쓰지 않는다')
    parser.add_argument('--settle', type=float, default=6.0, help='노드가 뜰 때까지 기다리는 시간(s)')
    parser.add_argument('--no-v-ref-node', action='store_true',
                        help='v_ref 노드를 띄우지 않는다. v_ref를 직접 넣어 볼 때 쓴다')
    args = parser.parse_args()

    if args.port == 11311:
        parser.error('실차 roscore와 같은 포트(11311)는 쓸 수 없다. 다른 포트를 지정한다')
    if args.drive_topic == '/ackermann_cmd':
        parser.error('/ackermann_cmd로는 내보내지 않는다. 열린 루프 점검이라 차에 명령이 가면 안 된다')
    bag = os.path.abspath(os.path.expanduser(args.bag))
    if not os.path.isfile(bag):
        parser.error('bag 파일이 없다: %s' % bag)
    out_dir = os.path.abspath(os.path.expanduser(args.out))
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    env = dict(os.environ)
    env['ROS_MASTER_URI'] = 'http://localhost:%d' % args.port
    atexit.register(shutdown)

    print('roscore 포트 %d' % args.port)
    spawn(('roscore', '-p', str(args.port)), env, os.path.join(out_dir, 'roscore.log'))
    time.sleep(4.0)

    info = bag_info(bag, env)
    topics = dict((t['topic'], t) for t in (info.get('topics') or []))
    required = ['/odom', '/trial/distance']
    required.append('/amcl_pose' if args.pose_source == 'amcl_pose' else '/tf')
    missing = [t for t in required if t not in topics]
    if missing:
        print('경고: bag에 없는 토픽 %s. 그 입력이 없으면 MPC가 정지 모드로만 돈다' % missing,
              file=sys.stderr)
    if args.condition == 'P' and '/confidence' not in topics:
        print('경고: bag에 /confidence가 없다. P는 Confidence 끊김으로 보고 가장 느린 목표 속도를 쓴다',
              file=sys.stderr)

    subprocess.check_call(('rosparam', 'set', '/use_sim_time', 'true'), env=env)

    launch = ['roslaunch', 'conf_speed', 'mpc.launch',
              'condition:=%s' % args.condition,
              'b1_speed:=%s' % args.b1_speed,
              'pose_source:=%s' % args.pose_source,
              'drive_topic:=%s' % args.drive_topic]
    if args.no_v_ref_node:
        launch.append('v_ref_node:=false')
    print('mpc.launch (%s, 출력 %s)' % (args.condition, args.drive_topic))
    spawn(tuple(launch), env, os.path.join(out_dir, 'mpc.log'))
    time.sleep(args.settle)

    # 수집기를 ROS 노드로 띄운다. import rospy는 여기서 해야 ROS_MASTER_URI가 반영된다.
    os.environ['ROS_MASTER_URI'] = env['ROS_MASTER_URI']
    import rospy
    from std_msgs.msg import Bool
    # 메시지는 devel의 설치된 패키지에서 가져온다. src/conf_speed를 sys.path 앞에 넣으면
    # 거기에는 msg 하위 패키지가 없어서 import가 깨진다. devel/setup.bash를 먼저 source한다.
    from conf_speed.msg import MpcDebug

    rows = []
    rospy.init_node('mpc_replay', anonymous=True, disable_signals=True)

    def on_debug(msg):
        rows.append([
            msg.header.stamp.to_sec(), msg.mode, msg.note, msg.e_y, msg.e_psi, msg.path_s,
            msg.curvature, msg.e_y_predicted, msg.e_psi_predicted, msg.v, msg.v_ref_in,
            msg.v_ref_used, msg.v_ref_age, msg.speed_cmd, msg.steering_cmd, msg.accel_cmd,
            msg.solved, msg.solver_status, msg.iterations, msg.solve_time_ms,
            msg.solve_fail_count, msg.slack_used, msg.slack_max, msg.e_y_limit, msg.pose_age,
            msg.confidence, msg.confidence_age, msg.confidence_stale, msg.distance,
            msg.has_distance])

    rospy.Subscriber('/mpc/debug', MpcDebug, on_debug, queue_size=200)
    # 열린 루프라서 사람이 출발을 누르는 과정이 없다. 도구가 enable을 latch로 넣는다.
    enable = rospy.Publisher('/speed_control/enable', Bool, queue_size=1, latch=True)
    time.sleep(1.0)
    enable.publish(Bool(data=True))

    play = ['rosbag', 'play', '--clock', '--rate', str(args.rate), bag,
            '/ackermann_cmd:=/bag/ackermann_cmd',
            '/mpc/debug:=/bag/mpc_debug',
            '/mpc/v_ref:=/bag/mpc_v_ref',
            '/speed_control/enable:=/bag/speed_control_enable']
    print('rosbag play (배속 %.2f, 길이 %.1fs)' % (args.rate, info.get('duration', 0.0)))
    proc = spawn(tuple(play), env, os.path.join(out_dir, 'play.log'))
    while proc.poll() is None:
        time.sleep(0.5)
    time.sleep(1.0)

    csv_path = os.path.join(out_dir, 'mpc_replay.csv')
    with open(csv_path, 'w') as stream:
        writer = csv.writer(stream)
        writer.writerow(FIELDS)
        writer.writerows(rows)

    solve_ms = sorted(r[FIELDS.index('solve_time_ms')] for r in rows
                      if r[FIELDS.index('solved')])
    modes = {}
    qp_samples = 0
    fails = 0
    for row in rows:
        modes[row[1]] = modes.get(row[1], 0) + 1
        if row[1] in NO_QP_MODES:
            continue
        qp_samples += 1
        if not row[FIELDS.index('solved')]:
            fails += 1

    def pct(p):
        if not solve_ms:
            return None
        return solve_ms[min(len(solve_ms) - 1, int(p * (len(solve_ms) - 1) + 0.5))]

    summary = dict(
        bag=bag, bag_duration_s=info.get('duration'), condition=args.condition,
        b1_speed=args.b1_speed, pose_source=args.pose_source, drive_topic=args.drive_topic,
        play_rate=args.rate, samples=len(rows), qp_samples=qp_samples,
        solve_failures=fails, modes=modes,
        solve_ms_p50=pct(0.50), solve_ms_p95=pct(0.95), solve_ms_p99=pct(0.99),
        solve_ms_max=solve_ms[-1] if solve_ms else None,
        slack_used_samples=sum(1 for r in rows if r[FIELDS.index('slack_used')]),
        open_loop=True,
        note='열린 루프다. 명령과 풀이 시간만 의미가 있고 궤적과 d_min은 실차로만 본다',
        git=git_info(), host=socket.gethostname(), python=platform.python_version(),
        wall_time=datetime.datetime.now().isoformat())
    with open(os.path.join(out_dir, 'manifest.json'), 'w') as stream:
        json.dump(summary, stream, indent=2, sort_keys=True)

    shutdown()
    print('')
    print('표본 %d개 (QP를 돌린 표본 %d개), 풀이 실패 %d개' % (len(rows), qp_samples, fails))
    print('모드 분포: %s' % modes)
    if solve_ms:
        print('풀이 시간 p50 %.3fms p95 %.3fms p99 %.3fms max %.3fms'
              % (pct(0.50), pct(0.95), pct(0.99), solve_ms[-1]))
    print('CSV: %s' % csv_path)
    return 0 if rows else 1


if __name__ == '__main__':
    sys.exit(main())
