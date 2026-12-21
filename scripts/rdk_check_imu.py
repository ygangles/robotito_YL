"""
Step 2 test: BNO055 IMU (DFRobot SEN0253), no motors move.

  python scripts/rdk_check_imu.py            -> gyro (rad/s) and accelero (m/s^2) in the ROBOT frame
  python scripts/rdk_check_imu.py --raw      -> chip-frame data, BNO055 calibration status and read rate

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
    from mini_bdx_runtime.bno055_imu import BNO055

    s = BNO055(cfg.imu_i2c_bus, cfg.imu_i2c_address, cfg.imu_mode)
    n, errors, t0 = 0, 0, time.time()
    while True:
        try:
            a, g = s.read_raw()
        except OSError as e:
            errors += 1
            print("read error:", e)
            continue
        n += 1
        time.sleep(0.01)  # the BNO055 updates at 100 Hz
        if n % 25 == 0:
            hz = n / (time.time() - t0)
            sys_c, gyr_c, acc_c, mag_c = s.calibration_status()
            print(
                f"chip accel[m/s2]={np.around(a, 2)} |a|={np.linalg.norm(a):.2f}  "
                f"chip gyro[rad/s]={np.around(g, 3)}  rate={hz:.0f} Hz  errors={errors}  "
                f"calib sys/gyr/acc/mag={sys_c}/{gyr_c}/{acc_c}/{mag_c}"
            )
else:
    imu = make_imu(cfg, sampling_freq=50)
    while True:
        d = imu.get_data()
        print(f"gyro[rad/s]={np.around(d['gyro'], 3)}  accelero[m/s2]={np.around(d['accelero'], 2)}")
        time.sleep(0.1)
