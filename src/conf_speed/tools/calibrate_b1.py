#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""B1 고정 속도 보정. calibration 단계의 P 실행에서 레벨별 평균 속도(GT)를 구한다.

예) python tools/calibrate_b1.py /tmp/conf_speed_runs/calibration --out config/b1_calibration.yaml

완주한 실행만 평균에 쓴다. 충돌 실행의 평균 속도는 한 바퀴 전체를 대표하지 않기 때문이다.
제외한 실행도 파일에 남긴다. 이 값은 main 단계 전에 커밋해 동결한다.
"""
from __future__ import division, print_function

import argparse
import datetime
import math
import os
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze_runs import PKG, analyze_run, find_runs  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root')
    parser.add_argument('--out', required=True)
    parser.add_argument('--config', default=os.path.join(PKG, 'config', 'experiment.yaml'))
    args = parser.parse_args()
    with open(args.config) as stream:
        cfg = yaml.safe_load(stream)
    rows = [analyze_run(d, cfg) for d in find_runs(args.root)]
    rows = [r for r in rows if r['phase'] == 'calibration' and r['condition'] == 'P']
    result = dict(generated=datetime.datetime.now().isoformat(), source=os.path.abspath(args.root),
                  experiment_status=cfg['status'], v_b1={}, detail={})
    for level in sorted(set(r['level'] for r in rows)):
        used = [r for r in rows if r['level'] == level and r['outcome'] == 'completed'
                and r.get('mean_speed_gt') is not None]
        excluded = [r['run_id'] for r in rows if r['level'] == level and r not in used]
        if not used:
            print('no completed P run for', level)
            continue
        speeds = [r['mean_speed_gt'] for r in used]
        mu = sum(speeds) / len(speeds)
        sd = (math.sqrt(sum((s - mu) ** 2 for s in speeds) / (len(speeds) - 1))
              if len(speeds) > 1 else None)
        result['v_b1'][level] = round(mu, 4)
        result['detail'][level] = dict(n=len(used), sd=sd, runs=[r['run_id'] for r in used],
                                       excluded=excluded)
    with open(args.out, 'w') as stream:
        stream.write('# tools/calibrate_b1.py 출력. 손으로 고치지 않는다.\n')
        yaml.safe_dump(result, stream, default_flow_style=False, allow_unicode=True)
    print(yaml.safe_dump(result, default_flow_style=False))


if __name__ == '__main__':
    main()
