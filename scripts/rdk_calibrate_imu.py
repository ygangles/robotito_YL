"""
Guided calibration of the BNO055 IMU (DFRobot SEN0253), no motors move.

Finds automatically how the IMU board is mounted (chip axes -> robot axes) and the gyro bias,
and saves them into ~/duck_config.json ("imu" -> "axes", "gyro_bias").

Robot frame expected by the walking policy (same as the original BNO055 setup):
  x = forward, y = left, z = up
  upright & still   -> accelero ~= [0, 0, +9.8]
  nose tilted DOWN  -> accelero x becomes NEGATIVE
  turning LEFT (counter-clockwise seen from above) -> gyro z POSITIVE

  python scripts/rdk_calibrate_imu.py [--duck_config_path ~/duck_config.json]
"""

import argparse
import json
import os
import time

import numpy as np

from mini_bdx_runtime.bno055_imu import BNO055, axes_to_matrix
from mini_bdx_runtime.duck_config import DuckConfig

parser = argparse.ArgumentParser()
parser.add_argument("--duck_config_path", default=os.path.expanduser("~/duck_config.json"))
args = parser.parse_args()

cfg = DuckConfig(config_json_path=args.duck_config_path, ignore_default=True)
s = BNO055(cfg.imu_i2c_bus, cfg.imu_i2c_address, cfg.imu_mode)


def mean_reading(seconds=2.0):
    a_list, g_list = [], []
    t0 = time.time()
    while time.time() - t0 < seconds:
        a, g = s.read_raw()  # m/s^2, rad/s (chip frame)
        a_list.append(a)
        g_list.append(g)
        time.sleep(0.01)  # the BNO055 updates at 100 Hz
    return np.mean(a_list, axis=0), np.mean(g_list, axis=0), np.std(a_list, axis=0)


def dominant(v):
    i = int(np.argmax(np.abs(v)))
    return i, (1 if v[i] > 0 else -1)


def spec(i, sign):
    return ("-" if sign < 0 else "") + "xyz"[i]


print("\n=== 1/3: put the robot UPRIGHT (standing or held vertical) and DO NOT move it ===")
input("Press Enter when ready...")
a_up, g_still, a_std = mean_reading(3.0)
print(f"chip accel = {np.around(a_up, 2)} m/s2, noise = {np.around(a_std, 3)}")
if a_std.max() > 0.5:
    print("WARNING: the robot was moving, results may be wrong")
z_i, z_s = dominant(a_up)  # +g appears on the axis pointing UP

print("\n=== 2/3: tilt the robot NOSE DOWN (forward) about 45 degrees and hold it still ===")
input("Press Enter when ready...")
a_fw, _, _ = mean_reading(2.0)
delta = a_fw - a_up
delta[z_i] = 0
x_i, x_s = dominant(delta)
x_s = -x_s  # nose down -> accel along robot +x becomes negative
if x_i == z_i:
    raise SystemExit("Could not find the forward axis, please retry tilting more")

ex = np.zeros(3); ex[x_i] = x_s
ez = np.zeros(3); ez[z_i] = z_s
ey = np.cross(ez, ex)  # right-handed: y = z x x
y_i, y_s = dominant(ey)

axes = [spec(x_i, x_s), spec(y_i, y_s), spec(z_i, z_s)]
M = axes_to_matrix(axes)
gyro_bias = M @ g_still
print(f"\nIMU axes mapping (robot x, y, z) = {axes}")
print(f"gyro bias [rad/s] = {np.around(gyro_bias, 4)}")

print("\n=== 3/3 (check): put it upright again, then ROTATE it to the LEFT (counter-clockwise seen from above) ===")
input("Press Enter, then rotate during 3 seconds...")
gz = []
t0 = time.time()
while time.time() - t0 < 3:
    _, g = s.read_raw()
    gz.append((M @ g - gyro_bias)[2])
    time.sleep(0.01)
gz = np.array(gz)
peak = gz[np.argmax(np.abs(gz))]
print(f"peak gyro z = {peak:+.2f} rad/s  ->", "OK" if peak > 0.3 else "UNEXPECTED (did you rotate left?)")

with open(args.duck_config_path, "r") as f:
    data = json.load(f)
data.setdefault("imu", {})
data["imu"]["type"] = "bno055_smbus"
# remove keys left over from the old SEN0696 config
for k in ("read_delay_s", "accel_range_g", "gyro_range_dps"):
    data["imu"].pop(k, None)
data["imu"]["i2c_address"] = hex(cfg.imu_i2c_address)
data["imu"].setdefault("mode", cfg.imu_mode)
data["imu"]["axes"] = axes
data["imu"]["gyro_bias"] = [round(float(v), 5) for v in gyro_bias]
with open(args.duck_config_path, "w") as f:
    json.dump(data, f, indent=4)
print(f"\nSaved to {args.duck_config_path}. Check with: python scripts/rdk_check_imu.py")
