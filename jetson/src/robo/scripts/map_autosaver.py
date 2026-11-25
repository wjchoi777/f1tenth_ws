#!/usr/bin/env python
import os
import math
import threading
import time

import numpy as np
import rospy
from nav_msgs.msg import OccupancyGrid


class MapAutoSaver(object):
    def __init__(self):
        self.map_topic = rospy.get_param('~map_topic', '/map')
        self.map_dir = os.path.expanduser(rospy.get_param('~map_dir', '~/maps'))
        self.map_name = rospy.get_param('~map_name', 'map')
        self.crop_margin = int(rospy.get_param('~crop_margin', 20))
        self.save_period = float(rospy.get_param('~save_period', 30.0))
        self.occupied_thresh = int(rospy.get_param('~occupied_thresh', 65))
        self.free_thresh = int(rospy.get_param('~free_thresh', 25))

        stamp = time.strftime('%Y%m%d_%H%M%S')
        self.base = os.path.join(self.map_dir, '%s_%s' % (self.map_name, stamp))
        self.lock = threading.Lock()
        self.latest = None
        self.saved_seq = None

        if not os.path.isdir(self.map_dir):
            os.makedirs(self.map_dir)

        rospy.Subscriber(self.map_topic, OccupancyGrid, self.on_map, queue_size=1)
        rospy.on_shutdown(self.on_shutdown)
        if self.save_period > 0.0:
            rospy.Timer(rospy.Duration(self.save_period), self.on_timer)
        rospy.loginfo('map_autosaver: will save %s.pgm/.yaml on shutdown', self.base)

    def on_map(self, msg):
        with self.lock:
            self.latest = msg

    def on_timer(self, _event):
        self.save('periodic')

    def on_shutdown(self):
        self.save('shutdown')

    def save(self, reason):
        with self.lock:
            msg = self.latest
        if msg is None:
            rospy.logwarn('map_autosaver: no map received on %s, nothing saved (%s)', self.map_topic, reason)
            return
        if reason == 'periodic' and self.saved_seq == msg.header.seq:
            return

        info = msg.info
        width, height, res = info.width, info.height, info.resolution
        grid = np.array(msg.data, dtype=np.int16).reshape((height, width))

        q = info.origin.orientation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        ox, oy = info.origin.position.x, info.origin.position.y

        known = np.argwhere(grid != -1)
        if known.size > 0 and abs(yaw) < 1e-6:
            r0, c0 = known.min(axis=0)
            r1, c1 = known.max(axis=0)
            m = self.crop_margin
            r0, c0 = max(r0 - m, 0), max(c0 - m, 0)
            r1, c1 = min(r1 + m, height - 1), min(c1 + m, width - 1)
            grid = grid[r0:r1 + 1, c0:c1 + 1]
            ox += c0 * res
            oy += r0 * res

        img = np.full(grid.shape, 205, dtype=np.uint8)
        img[(grid >= 0) & (grid <= self.free_thresh)] = 254
        img[grid >= self.occupied_thresh] = 0
        img = np.flipud(img)

        pgm_path = self.base + '.pgm'
        yaml_path = self.base + '.yaml'
        tmp_pgm = pgm_path + '.tmp'
        tmp_yaml = yaml_path + '.tmp'

        with open(tmp_pgm, 'wb') as f:
            f.write(('P5\n# CREATOR: map_autosaver.py %.3f m/pix\n%d %d\n255\n'
                     % (res, img.shape[1], img.shape[0])).encode('ascii'))
            f.write(img.tobytes())
        with open(tmp_yaml, 'w') as f:
            f.write('image: %s\n' % os.path.basename(pgm_path))
            f.write('resolution: %f\n' % res)
            f.write('origin: [%f, %f, %f]\n' % (ox, oy, yaw))
            f.write('negate: 0\n')
            f.write('occupied_thresh: 0.65\n')
            f.write('free_thresh: 0.196\n\n')
        os.rename(tmp_pgm, pgm_path)
        os.rename(tmp_yaml, yaml_path)

        self.saved_seq = msg.header.seq
        log = rospy.loginfo if reason == 'shutdown' else rospy.logdebug
        log('map_autosaver: saved %s (%dx%d, %s)', yaml_path, img.shape[1], img.shape[0], reason)
        if reason == 'shutdown':
            print('map_autosaver: saved %s' % yaml_path)


if __name__ == '__main__':
    rospy.init_node('map_autosaver')
    MapAutoSaver()
    rospy.spin()
