"""
Driver for the DFRobot Gravity 10DOF IMU (SEN0696: BMI323 + BMM350 + BMP581),
used as a drop-in replacement of the BNO055 (raw_imu.py) on the RDK X5.

Protocol (I2C mode, from DFRobot_Multi_DOF_IMU, MIT license):
  - 16-bit register addresses, sent little-endian [low, high]
  - write the register address, wait a few ms for the on-board MCU, then read
  - 0x0010..0x0015 : accel X,Y,Z, gyro X,Y,Z (int16 little-endian)
  - 0x0005 sensor mode, 0x0006 accel range, 0x0007 gyro range

Output (same as raw_imu.Imu.get_data(), which is what the policy was trained with):
  {"gyro": [x, y, z] in rad/s, "accelero": [x, y, z] in m/s^2}
expressed in the ROBOT frame: x forward, y left, z up.
At rest and upright, accelero ~= [0, 0, +9.81].

The chip -> robot axes mapping depends on how the board is mounted. It is set in
duck_config.json ("imu" -> "axes") and can be found automatically with
scripts/rdk_calibrate_imu.py
"""

import time
from queue import Queue
from threading import Thread

import numpy as np

G = 9.80665

REG_PID = 0x0001
REG_SENSORS_MODE = 0x0005
REG_ACC_RANGE = 0x0006
REG_GYR_RANGE = 0x0007
REG_ACC_DATA_X = 0x0010

HIGH_PERFORMANCE_MODE = 0x03

ACCEL_RANGES = {2: 0, 4: 1, 8: 2, 16: 3}  # g -> register value
GYRO_RANGES = {125: 0, 250: 1, 500: 2, 1000: 3, 2000: 4}  # dps -> register value


def axes_to_matrix(axes):
    """
    axes = ["-y", "x", "z"] means: robot_x = -chip_y, robot_y = chip_x, robot_z = chip_z
    Returns M such that robot_vec = M @ chip_vec
    """
    M = np.zeros((3, 3))
    for row, spec in enumerate(axes):
        spec = spec.strip().lower()
        sign = -1.0 if spec.startswith("-") else 1.0
        col = "xyz".index(spec.lstrip("+-"))
        M[row, col] = sign
    if abs(abs(np.linalg.det(M)) - 1) > 1e-6:
        raise ValueError(f"Invalid IMU axes mapping {axes}: must be a permutation of x, y, z")
    if np.linalg.det(M) < 0:
        print(
            f"[IMU] WARNING: axes mapping {axes} is left-handed (mirror). "
            "Gyro signs will be wrong. Re-run scripts/rdk_calibrate_imu.py"
        )
    return M


class SEN0696:
    """Low level I2C access to the DFRobot SEN0696 (accel + gyro only)."""

    def __init__(self, bus=5, address=0x4A, read_delay_s=0.01, accel_range_g=8, gyro_range_dps=2000):
        import smbus2

        self._smbus2 = smbus2
        self.bus = smbus2.SMBus(bus)
        self.address = address
        self.read_delay_s = read_delay_s

        pid = self._read_u16(REG_PID)
        if pid is None:
            raise IOError(
                f"[IMU] No answer from SEN0696 at 0x{address:02X} on /dev/i2c-{bus}. "
                "Check wiring, the I2C/UART switch (must be I2C) and `i2cdetect -y -r {bus}`"
            )
        print(f"[IMU] SEN0696 found on /dev/i2c-{bus} @0x{address:02X} (PID=0x{pid:04X})")

        self._write_u16(REG_SENSORS_MODE, HIGH_PERFORMANCE_MODE)
        time.sleep(0.05)
        self._write_u16(REG_ACC_RANGE, ACCEL_RANGES[int(accel_range_g)])
        time.sleep(0.05)
        self._write_u16(REG_GYR_RANGE, GYRO_RANGES[int(gyro_range_dps)])
        time.sleep(0.05)
        self.accel_range_g = float(accel_range_g)
        self.gyro_range_dps = float(gyro_range_dps)

    def _write_u16(self, reg, value):
        msg = self._smbus2.i2c_msg.write(
            self.address, [reg & 0xFF, (reg >> 8) & 0xFF, value & 0xFF, (value >> 8) & 0xFF]
        )
        self.bus.i2c_rdwr(msg)

    def _read(self, reg, length):
        self.bus.i2c_rdwr(self._smbus2.i2c_msg.write(self.address, [reg & 0xFF, (reg >> 8) & 0xFF]))
        if self.read_delay_s > 0:
            time.sleep(self.read_delay_s)
        rd = self._smbus2.i2c_msg.read(self.address, length)
        self.bus.i2c_rdwr(rd)
        return bytes(rd)

    def _read_u16(self, reg):
        try:
            d = self._read(reg, 2)
            return d[0] | (d[1] << 8)
        except OSError:
            return None

    def read_raw(self):
        """Returns (accel_g[3], gyro_dps[3]) in the CHIP frame."""
        raw = np.frombuffer(self._read(REG_ACC_DATA_X, 12), dtype="<i2").astype(np.float64)
        accel_g = raw[0:3] * self.accel_range_g / 32768.0
        gyro_dps = raw[3:6] * self.gyro_range_dps / 32768.0
        return accel_g, gyro_dps


class DFRobotImu:
    """Same interface as raw_imu.Imu: background thread + get_data()."""

    def __init__(
        self,
        sampling_freq=50,
        i2c_bus=5,
        i2c_address=0x4A,
        axes=("x", "y", "z"),
        gyro_bias=(0.0, 0.0, 0.0),
        read_delay_s=0.01,
        accel_range_g=8,
        gyro_range_dps=2000,
        start_thread=True,
    ):
        self.sampling_freq = sampling_freq
        self.sensor = SEN0696(i2c_bus, i2c_address, read_delay_s, accel_range_g, gyro_range_dps)
        self.M = axes_to_matrix(axes)
        self.gyro_bias = np.array(gyro_bias, dtype=np.float64)  # rad/s, robot frame
        self.max_accel = accel_range_g * G * 0.999
        self.errors = 0

        self.last_imu_data = {"gyro": np.zeros(3), "accelero": np.array([0.0, 0.0, G])}
        self.imu_queue = Queue(maxsize=1)
        if start_thread:
            Thread(target=self.imu_worker, daemon=True).start()

    def read_robot_frame(self):
        """Blocking read. Returns (gyro rad/s, accelero m/s^2) in the robot frame."""
        accel_g, gyro_dps = self.sensor.read_raw()
        accelero = self.M @ (accel_g * G)
        gyro = self.M @ np.deg2rad(gyro_dps) - self.gyro_bias
        return gyro, accelero

    def imu_worker(self):
        while True:
            s = time.time()
            try:
                gyro, accelero = self.read_robot_frame()
            except Exception as e:
                self.errors += 1
                if self.errors % 50 == 1:
                    print("[IMU]:", e)
                time.sleep(0.005)
                continue

            data = {"gyro": gyro, "accelero": accelero}
            if self.imu_queue.full():
                try:
                    self.imu_queue.get_nowait()
                except Exception:
                    pass
            self.imu_queue.put(data)
            took = time.time() - s
            time.sleep(max(0, 1 / self.sampling_freq - took))

    def get_data(self):
        try:
            self.last_imu_data = self.imu_queue.get(False)  # non blocking
        except Exception:
            pass
        return self.last_imu_data


if __name__ == "__main__":
    imu = DFRobotImu(50)
    while True:
        data = imu.get_data()
        print("gyro", np.around(data["gyro"], 3), "accelero", np.around(data["accelero"], 3))
        time.sleep(1 / 25)
