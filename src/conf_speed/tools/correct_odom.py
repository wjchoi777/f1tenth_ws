#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""2026-11-20 기본 bag 6개의 오도메트리를 VESC ERPM과 서보 명령으로 다시 계산해 보정 bag을 만든다.

왜 필요한가: 기록 당시 car_vesc.yaml의 speed_to_erpm_gain이 2000이었지만 실제 값은 약 7630이다.
그래서 /odom 속도가 약 3.81배 부풀었고, 조향에서 나오는 yaw 변화율(v*tan(delta)/L)도 같은 배수로 부풀어
직선 복도를 달렸는데 odom yaw가 2.4rad까지 돌아갔다. 결과적으로 AMCL이 6개 모두 맵 밖으로 발산했다.
그래서 속도만 나누는 것이 아니라 궤적을 처음부터 다시 적분한다.

원본 bag은 건드리지 않고 `<이름>_corrected.bag`을 새로 쓴다. 다시 계산하는 것:
  /odom                      pose(x, y, yaw), twist(vx, wz)
  /tf 의 odom->base_link     위와 같은 궤적
  /trial/distance(_state)    출발 마커 기준 station(= 녹화 전 이동 거리 + 녹화 후 주행 거리)
  /initialpose               보정한 녹화 시작 위치(맵 좌표)
그 밖의 토픽은 그대로 복사한다. bag 안의 /amcl_pose, /quality, /confidence는 발산한 실차 AMCL 출력이므로
보정 bag에 남아 있어도 결과로 쓰지 않는다(docs/phase5.md 한계). /tf 의 map->odom도 같은 이유로 그대로 두고
재생 때 tf_filter_node가 뺀다.

구간 경계는 course.yaml의 station이지만 재생 쪽 trial_distance_node는 bag 시작에서 s=0으로 다시 세기 때문에
bag마다 "녹화 전 이동 거리"만큼 당긴 course yaml을 같이 만들고, replay_bags.py --overrides로 넘긴다.

예) python tools/correct_odom.py ~/f1tenth_ws/bags/20261120 --out ~/f1tenth_ws/bags/corrected/20261120
"""
from __future__ import division, print_function

import argparse
import datetime
import glob
import json
import math
import os
import sys

import rosbag
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PKG, 'src'))
from conf_speed.course import load_course  # noqa: E402
from conf_speed.trial import DistanceAccumulator, load_yaml, validate_zones, zone_of  # noqa: E402

SEQUENCE = ('accel', 'entry', 'degradation', 'recovery', 'stop')
# 기록 당시 쓰인 값. 보정 배수를 bag에서 확인할 때 쓴다(/odom vx == -erpm / RECORDED_GAIN).
RECORDED_GAIN = 2000.0


def yaw_to_quat(yaw):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


def quat_to_yaw(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def stamp_sec(msg, bag_t):
    """header.stamp가 비어 있으면(0) bag 기록 시각으로 대신한다."""
    try:
        s = msg.header.stamp.to_sec()
    except AttributeError:
        return bag_t
    return s if s > 0.0 else bag_t


class Trajectory(object):
    """ERPM과 서보 명령으로 자전거 모델 궤적을 적분한 결과. 임의 시각으로 값을 꺼낼 수 있다."""

    def __init__(self, t, x, y, yaw, v, wz, s):
        self.t, self.x, self.y, self.yaw, self.v, self.wz, self.s = t, x, y, yaw, v, wz, s

    def at(self, t):
        """(x, y, yaw, v, wz, s). 범위를 벗어나면 끝 값을 쓴다."""
        ts = self.t
        if t <= ts[0]:
            i, f = 0, 0.0
        elif t >= ts[-1]:
            i, f = len(ts) - 2, 1.0
        else:
            lo, hi = 0, len(ts) - 1
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if ts[mid] <= t:
                    lo = mid
                else:
                    hi = mid
            i = lo
            span = ts[i + 1] - ts[i]
            f = (t - ts[i]) / span if span > 1e-12 else 0.0

        def lerp(a):
            return a[i] + (a[i + 1] - a[i]) * f
        # yaw는 적분값을 unwrap한 상태로 들고 있어서 그냥 선형 보간해도 된다.
        return lerp(self.x), lerp(self.y), lerp(self.yaw), lerp(self.v), lerp(self.wz), lerp(self.s)


def integrate(core, servo, gain, erpm_offset, forward_sign, servo_gain, servo_offset, wheelbase,
              max_steering, dist_cfg):
    """core = [(t, erpm)], servo = [(t, position)] -> Trajectory.

    자전거 모델: v = forward_sign * (erpm - offset) / gain, delta = (servo - offset) / gain,
    wz = v * tan(delta) / wheelbase. 각 구간에서 yaw는 중점값을 써서 적분한다.
    """
    st = [p[0] for p in servo]
    sv = [p[1] for p in servo]
    si = 0
    t = [core[0][0]]
    x, y, yaw = [0.0], [0.0], [0.0]
    acc = DistanceAccumulator(dist_cfg['max_step_m'], dist_cfg['min_speed'])

    def speed(erpm):
        return forward_sign * (erpm - erpm_offset) / gain

    def steering(ts):
        # 그 시각 이전의 마지막 서보 명령을 유지한다(명령은 계단 함수다).
        nonlocal_si = si
        while nonlocal_si + 1 < len(st) and st[nonlocal_si + 1] <= ts:
            nonlocal_si += 1
        d = (sv[nonlocal_si] - servo_offset) / servo_gain
        return max(-max_steering, min(max_steering, d)), nonlocal_si

    d0, si = steering(core[0][0])
    v = [speed(core[0][1])]
    wz = [v[0] * math.tan(d0) / wheelbase]
    acc.update(0.0, 0.0, v[0])
    s = [0.0]
    for k in range(1, len(core)):
        t_prev, e_prev = core[k - 1]
        t_cur, e_cur = core[k]
        dt = t_cur - t_prev
        if dt <= 0.0 or dt > 1.0:
            # 기록 끊김이나 시각 역행. 자세를 유지하고 넘어간다(거리에도 더하지 않는다).
            dt = 0.0
        vk = speed(e_prev)
        dk, si = steering(t_prev)
        wk = vk * math.tan(dk) / wheelbase
        yaw_mid = yaw[-1] + 0.5 * wk * dt
        nx = x[-1] + vk * math.cos(yaw_mid) * dt
        ny = y[-1] + vk * math.sin(yaw_mid) * dt
        nyaw = yaw[-1] + wk * dt
        v_cur = speed(e_cur)
        d_cur, si = steering(t_cur)
        t.append(t_cur)
        x.append(nx)
        y.append(ny)
        yaw.append(nyaw)
        v.append(v_cur)
        wz.append(v_cur * math.tan(d_cur) / wheelbase)
        s.append(acc.update(nx, ny, vk))
    return Trajectory(t, x, y, yaw, v, wz, s)


def shift_course(course_path, pre_move):
    """구간 경계를 "녹화 전 이동 거리"만큼 당긴 course 사본.

    재생 쪽 trial_distance_node는 bag 시작에서 s=0으로 다시 세는데 그 지점은 이미 출발 마커에서
    pre_move만큼 간 곳이다. accel 시작은 0이어야 하므로(validate_zones) 경계를 평행 이동하는 대신
    accel을 그만큼 짧게 만든다. 나머지 경계는 모두 course.yaml station - pre_move다.
    """
    course = load_yaml(course_path)
    preset = course['zones_preset']
    zones = dict(course['zone_presets'][preset])
    out = {'start_zone': [zones['start_zone'][0], 0.0]}
    for name in SEQUENCE:
        a, b = zones[name]
        out[name] = [max(0.0, round(a - pre_move, 6)), round(b - pre_move, 6)]
    if out['accel'][1] <= 0.0:
        raise ValueError('pre_move %.3f m is past the accel zone end' % pre_move)
    out['accel'][0] = 0.0
    validate_zones(out)
    course['zone_presets'][preset] = out
    course['_corrected'] = dict(
        pre_move_m=round(pre_move, 4),
        note=('zones are course.yaml stations minus pre_move (distance driven before recording started); '
              'accel was shortened instead of shifted so accel starts at s = 0'))
    return course, out


def correct_bag(path, out_dir, cfg, course, dist_cfg, report):
    name = os.path.splitext(os.path.basename(path))[0]
    block = name + '_corrected'
    out_bag = os.path.join(out_dir, block + '.bag')
    gain, wheelbase = cfg['gain'], cfg['wheelbase']
    core, servo = [], []
    orig_dist = []
    with rosbag.Bag(path) as bag:
        t0 = bag.get_start_time()
        for topic, msg, t in bag.read_messages(topics=['/sensors/core', '/commands/servo/position',
                                                       '/trial/distance', '/odom']):
            bt = t.to_sec()
            if topic == '/sensors/core':
                core.append((stamp_sec(msg, bt), float(msg.state.speed)))
            elif topic == '/commands/servo/position':
                servo.append((bt, float(msg.data)))
            elif topic == '/trial/distance':
                orig_dist.append((bt, float(msg.data)))
            elif topic == '/odom' and len(report.setdefault('_ratio', [])) < 200:
                report['_ratio'].append((stamp_sec(msg, bt), float(msg.twist.twist.linear.x)))
    if not core or not servo:
        raise SystemExit('%s: missing /sensors/core or /commands/servo/position' % path)
    core.sort()
    servo.sort()

    # 기록 당시 gain을 bag에서 확인한다(/odom vx == -erpm / 2000). 보정 배수의 근거를 남기려고.
    checks = []
    ci = 0
    for ts, vx in report.pop('_ratio'):
        while ci + 1 < len(core) and core[ci + 1][0] <= ts:
            ci += 1
        if abs(vx) > 0.2:
            checks.append(-core[ci][1] / vx)
    recorded_gain = sorted(checks)[len(checks) // 2] if checks else float('nan')

    traj = integrate(core, servo, gain, cfg['erpm_offset'], cfg['forward_sign'],
                     cfg['servo_gain'], cfg['servo_offset'], wheelbase, cfg['max_steering'], dist_cfg)

    # 녹화 전 이동 거리: 실차 누적 거리의 첫 값을 보정 배수로 나눈다. 경로 길이는 gain에 정확히 비례한다
    # (|v|dt의 적분이고 yaw는 길이에 영향을 주지 않는다). 그래서 이 환산만은 원본 /trial/distance를 쓴다.
    scale = recorded_gain / gain if recorded_gain == recorded_gain else RECORDED_GAIN / gain
    pre_move = orig_dist[0][1] * scale if orig_dist else 0.0

    shifted_course, shifted_zones = shift_course(os.path.join(PKG, 'config', 'course.yaml'), pre_move)
    course_out = os.path.join(out_dir, block + '_course.yaml')
    with open(course_out, 'w') as stream:
        yaml.safe_dump(shifted_course, stream, default_flow_style=False, allow_unicode=True)

    # 보정한 녹화 시작 위치(맵 좌표). 출발 마커 x + 녹화 전 이동 거리, y는 복도 중심선 위.
    start_x = course['start_pose'][0] + pre_move
    corr = course['corridor']
    start_y = corr['slope'] * start_x + corr['intercept']
    start_a = corr['heading']

    written = {}
    with rosbag.Bag(path) as src, rosbag.Bag(out_bag, 'w', compression=rosbag.Compression.LZ4) as dst:
        for topic, msg, t in src.read_messages():
            bt = t.to_sec()
            if topic == '/odom':
                ts = stamp_sec(msg, bt)
                x, y, yaw, v, w, unused = traj.at(ts)
                msg.pose.pose.position.x = x
                msg.pose.pose.position.y = y
                msg.pose.pose.position.z = 0.0
                qx, qy, qz, qw = yaw_to_quat(yaw)
                msg.pose.pose.orientation.x, msg.pose.pose.orientation.y = qx, qy
                msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = qz, qw
                msg.twist.twist.linear.x = v
                msg.twist.twist.linear.y = 0.0
                msg.twist.twist.angular.z = w
                written['/odom'] = written.get('/odom', 0) + 1
            elif topic == '/tf':
                for tr in msg.transforms:
                    if tr.header.frame_id == 'odom' and tr.child_frame_id == 'base_link':
                        x, y, yaw, unused_v, unused_w, unused_s = traj.at(tr.header.stamp.to_sec())
                        tr.transform.translation.x = x
                        tr.transform.translation.y = y
                        tr.transform.translation.z = 0.0
                        qx, qy, qz, qw = yaw_to_quat(yaw)
                        tr.transform.rotation.x, tr.transform.rotation.y = qx, qy
                        tr.transform.rotation.z, tr.transform.rotation.w = qz, qw
                        written['/tf odom->base_link'] = written.get('/tf odom->base_link', 0) + 1
            elif topic == '/trial/distance':
                msg.data = pre_move + traj.at(bt)[5]
                written['/trial/distance'] = written.get('/trial/distance', 0) + 1
            elif topic == '/trial/distance_state':
                try:
                    data = json.loads(msg.data)
                except ValueError:
                    data = {}
                s_station = pre_move + traj.at(bt)[5]
                data['s'] = s_station
                data['zone'] = zone_of(s_station, course['zones'])
                data['source'] = 'odom (corrected gain %.1f)' % gain
                msg.data = json.dumps(data, sort_keys=True)
                written['/trial/distance_state'] = written.get('/trial/distance_state', 0) + 1
            elif topic == '/initialpose':
                msg.header.frame_id = 'map'
                msg.pose.pose.position.x = start_x
                msg.pose.pose.position.y = start_y
                msg.pose.pose.position.z = 0.0
                qx, qy, qz, qw = yaw_to_quat(start_a)
                msg.pose.pose.orientation.x, msg.pose.pose.orientation.y = qx, qy
                msg.pose.pose.orientation.z, msg.pose.pose.orientation.w = qz, qw
                written['/initialpose'] = written.get('/initialpose', 0) + 1
            dst.write(topic, msg, t)

    s_end = traj.s[-1]
    info = dict(
        block=block, source=path, out_bag=out_bag, course_yaml=course_out,
        recorded_gain=round(recorded_gain, 2), corrected_gain=gain, scale=round(scale, 6),
        pre_move_m=round(pre_move, 4),
        orig_distance_first=round(orig_dist[0][1], 4) if orig_dist else None,
        orig_distance_last=round(orig_dist[-1][1], 4) if orig_dist else None,
        recorded_s_m=round(s_end, 3), final_station_m=round(pre_move + s_end, 3),
        start_pose_map=[round(start_x, 4), round(start_y, 4), round(start_a, 5)],
        odom_yaw_end_rad=round(traj.yaw[-1], 4),
        duration_s=round(core[-1][0] - core[0][0], 2),
        zones_replay_s=shifted_zones, zones_station=course['zones'],
        rewritten=written)
    return info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('bags', nargs='+', help='보정할 bag 파일 또는 폴더')
    parser.add_argument('--out', required=True)
    parser.add_argument('--gain', type=float, default=7630.0, help='speed_to_erpm_gain 실제값')
    parser.add_argument('--wheelbase', type=float, default=None, help='기본값은 course.yaml vehicle.wheelbase')
    args = parser.parse_args()

    course = load_course(os.path.join(PKG, 'config', 'course.yaml'))
    vesc = load_yaml(os.path.join(PKG, 'config', 'car_vesc.yaml'))
    trial_cfg = load_yaml(os.path.join(PKG, 'config', 'trial.yaml'))
    cfg = dict(gain=args.gain, erpm_offset=float(vesc['speed_to_erpm_offset']),
               # 전진이 음수 ERPM이다(2026-11-20 Jetson 진단, bag에서 /odom vx = -erpm/2000로 확인).
               forward_sign=-1.0,
               servo_gain=float(vesc['steering_angle_to_servo_gain']),
               servo_offset=float(vesc['steering_angle_to_servo_offset']),
               max_steering=float(vesc['max_steering_angle']),
               wheelbase=args.wheelbase if args.wheelbase else float(course['vehicle']['wheelbase']))

    paths = []
    for p in args.bags:
        p = os.path.expanduser(p)
        if os.path.isdir(p):
            for base, dirs, files in os.walk(p):
                paths += [os.path.join(base, f) for f in files
                          if f.endswith('.bag') and not f.endswith('_corrected.bag')]
        else:
            paths.append(p)
    paths = sorted(set(paths))
    if not paths:
        raise SystemExit('no input bag')
    out_dir = os.path.abspath(os.path.expanduser(args.out))
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    print('gain %.1f -> %.1f, wheelbase %.3f, forward = negative ERPM'
          % (RECORDED_GAIN, cfg['gain'], cfg['wheelbase']))
    infos, overrides = [], {}
    for path in paths:
        print('--- %s' % os.path.basename(path))
        info = correct_bag(path, out_dir, cfg, course, trial_cfg['distance'], {})
        infos.append(info)
        overrides[info['block']] = dict(course_config=info['course_yaml'],
                                        init_pose=info['start_pose_map'],
                                        pre_move_m=info['pre_move_m'])
        print('    pre_move %.3f m (orig s0 %.3f / %.4f), station end %.2f m, odom yaw end %.3f rad'
              % (info['pre_move_m'], info['orig_distance_first'], info['scale'],
                 info['final_station_m'], info['odom_yaw_end_rad']))
        print('    replay-s degradation [%.3f, %.3f], init pose %s'
              % (info['zones_replay_s']['degradation'][0], info['zones_replay_s']['degradation'][1],
                 info['start_pose_map']))

    ov_path = os.path.join(out_dir, 'replay_overrides.yaml')
    with open(ov_path, 'w') as stream:
        yaml.safe_dump(dict(blocks=overrides), stream, default_flow_style=False, allow_unicode=True)
    rp_path = os.path.join(out_dir, 'correction_report.json')
    with open(rp_path, 'w') as stream:
        json.dump(dict(created=datetime.datetime.now().isoformat(), config=cfg,
                       recorded_gain_assumed=RECORDED_GAIN, bags=infos), stream, indent=2, sort_keys=True)
    print('\noverrides -> %s\nreport    -> %s' % (ov_path, rp_path))


if __name__ == '__main__':
    main()
