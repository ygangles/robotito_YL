"""
Step 2 test: DFRobot SEN0696 IMU (no motors move).

  python scripts/rdk_check_imu.py            -> prints gyro (rad/s) and accelero (m/s^2) in the ROBOT frame
  python scripts/rdk_check_imu.py --raw      -> prints chip-frame data (g, deg/s) and the read rate

Robot upright and still: accelero ~= [0, 0, +9.8], gyro ~= [0, 0, 0].
If not, run scripts/rdk_calibrate_imu.py
"""

import argparse
import time

import numpy as np

from mini_bdx_runtime.duck_config import DuckConfig
from mini_bdx_runtime.hardware import make_imu

parser = argparse.ArgumentParser()
parser.add_argument("--raw", action="store_true")
args = parser.parse_args()

cfg = DuckConfig(ignore_default=True)

if args.raw:
    from mini_bdx_runtime.dfrobot_imu import SEN0696

    s = SEN0696(cfg.imu_i2c_bus, cfg.imu_i2c_address, cfg.imu_read_delay_s, cfg.imu_accel_range_g, cfg.imu_gyro_range_dps)
    n, t0 = 0, time.time()
    while True:
        a, g = s.read_raw()
        n += 1
        if n % 10 == 0:
            hz = n / (time.time() - t0)
            print(f"chip accel[g]={np.around(a, 3)} |a|={np.linalg.norm(a):.3f}  chip gyro[dps]={np.around(g, 1)}  rate={hz:.0f} Hz")
else:
    imu = make_imu(cfg, sampling_freq=50)
    while True:
        d = imu.get_data()
        print(f"gyro[rad/s]={np.around(d['gyro'], 3)}  accelero[m/s2]={np.around(d['accelero'], 2)}")
        time.sleep(0.1)
