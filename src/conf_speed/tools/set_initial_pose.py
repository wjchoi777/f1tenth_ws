#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""config/course.yaml의 출발점 좌표를 AMCL 초기 위치(/initialpose)로 보낸다.

사람이 차를 출발 마커에 놓은 뒤 쓴다. 차를 움직이는 명령은 보내지 않는다.
예) python tools/set_initial_pose.py
    python tools/set_initial_pose.py --no-wait      # AMCL 수렴 확인 없이 한 번만 보낸다
"""
from __future__ import print_function

import argparse
import json
import os
import sys

import rospy

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PKG, 'src'))

from conf_speed.trial import load_trial_config  # noqa: E402
from conf_speed.trial_ros import send_initial_pose  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'trial.yaml'))
    parser.add_argument('--no-wait', action='store_true', help='AMCL 수렴을 기다리지 않는다')
    args = parser.parse_args()
    cfg = load_trial_config(args.config, PKG)
    rospy.init_node('set_initial_pose', anonymous=True)
    result = send_initial_pose(cfg, wait_amcl=not args.no_wait)
    print(json.dumps(result, indent=2, sort_keys=True))
    if not args.no_wait and not result['converged']:
        print('AMCL did not converge near start_pose. Check the car placement and the map.')
        sys.exit(1)


if __name__ == '__main__':
    main()
