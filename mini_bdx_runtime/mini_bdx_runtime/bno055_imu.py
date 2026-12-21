"""
BNO055 IMU on the RDK X5 (DFRobot Gravity 10DOF SEN0253: BNO055 + BMP280), read over I2C with smbus2.

It is the same chip as the original Open Duck Mini (Adafruit BNO055), so the data matches what the
walking policy was trained with. The original code (raw_imu.py) depends on adafruit blinka, which
does not support the RDK X5, so this is a small direct driver.

Output (same as raw_imu.Imu.get_data()):
  {"gyro": [x, y, z] in rad/s, "accelero": [x, y, z] in m/s^2}
in the ROBOT frame: x forward, y left, z up. Upright and still: accelero ~= [0, 0, +9.81].

The chip -> robot axes mapping depends on how the board is mounted. It is set in duck_config.json
("imu" -> "axes") and found automatically by scripts/rdk_calibrate_imu.py
"""

import time
from queue import Queue
from threading import Thread

import numpy as np

# BNO055 registers (page 0)
REG_CHIP_ID = 0x00  # 0xA0
REG_PAGE_ID = 0x07
REG_ACC_DATA = 0x08  # 6 bytes acc, 6 mag, 6 gyr
REG_CALIB_STAT = 0x35
REG_SYS_STATUS = 0x39
REG_SYS_ERR = 0x3A
REG_UNIT_SEL = 0x3B
REG_OPR_MODE = 0x3D
REG_PWR_MODE = 0x3E
REG_SYS_TRIGGER = 0x3F

CHIP_ID = 0xA0
MODES = {"CONFIG": 0x00, "ACCGYRO": 0x05, "IMUPLUS": 0x08, "NDOF": 0x0C}

ACC_LSB_PER_MPS2 = 100.0  # UNIT_SEL acc = m/s^2
GYR_LSB_PER_DPS = 16.0  # UNIT_SEL gyr = dps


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


class BNO055:
    """Low level BNO055 access over /dev/i2c-<bus>."""

    def __init__(self, bus=5, address=0x28, mode="NDOF"):
        import smbus2

        self.bus = smbus2.SMBus(bus)
        self.address = address
        self.bus_num = bus

        chip_id = self._read_byte_retry(REG_CHIP_ID)
        if chip_id != CHIP_ID:
            # the BNO055 can take ~850 ms to boot after power on
            time.sleep(1.0)
            chip_id = self._read_byte_retry(REG_CHIP_ID)
        if chip_id != CHIP_ID:
            raise IOError(
                f"[IMU] No BNO055 at 0x{address:02X} on /dev/i2c-{bus} (chip id={chip_id}). "
                f"Check wiring and `sudo i2cdetect -y -r {bus}` (should show 28 or 29)"
            )

        self._write(REG_OPR_MODE, MODES["CONFIG"])
        time.sleep(0.025)
        self._write(REG_PAGE_ID, 0)
        self._write(REG_PWR_MODE, 0x00)  # normal
        self._write(REG_UNIT_SEL, 0x00)  # acc m/s^2, gyro dps, Windows orientation
        self._write(REG_SYS_TRIGGER, 0x00)  # internal oscillator
        time.sleep(0.01)
        self.set_mode(mode)
        print(f"[IMU] BNO055 found on /dev/i2c-{bus} @0x{address:02X}, mode {mode}")

    def _write(self, reg, value):
        for _ in range(3):
            try:
                self.bus.write_byte_data(self.address, reg, value)
                return
            except OSError:
                time.sleep(0.01)
        self.bus.write_byte_data(self.address, reg, value)

    def _read_byte_retry(self, reg):
        for _ in range(5):
            try:
                return self.bus.read_byte_data(self.address, reg)
            except OSError:
                time.sleep(0.05)
        return None

    def set_mode(self, mode):
        if mode not in MODES:
            raise ValueError(f"Unknown BNO055 mode {mode}, use one of {list(MODES)}")
        self._write(REG_OPR_MODE, MODES[mode])
        time.sleep(0.03)

    def read_raw(self):
        """Returns (accel m/s^2 [3], gyro rad/s [3]) in the CHIP frame (one I2C transaction)."""
        d = bytes(self.bus.read_i2c_block_data(self.address, REG_ACC_DATA, 18))
        v = np.frombuffer(d, dtype="<i2").astype(np.float64)
        accel = v[0:3] / ACC_LSB_PER_MPS2
        gyro = np.deg2rad(v[6:9] / GYR_LSB_PER_DPS)
        return accel, gyro

    def calibration_status(self):
        """(sys, gyro, accel, mag), each 0 (not calibrated) .. 3 (fully calibrated)"""
        c = self.bus.read_byte_data(self.address, REG_CALIB_STAT)
        return (c >> 6) & 3, (c >> 4) & 3, (c >> 2) & 3, c & 3

    def system_status(self):
        return self.bus.read_byte_data(self.address, REG_SYS_STATUS), self.bus.read_byte_data(self.address, REG_SYS_ERR)


class BNO055Imu:
    """Same interface as raw_imu.Imu: background thread + get_data()."""

    def __init__(
        self,
        sampling_freq=50,
        i2c_bus=5,
        i2c_address=0x28,
        mode="NDOF",
        axes=("x", "y", "z"),
        gyro_bias=(0.0, 0.0, 0.0),
        start_thread=True,
    ):
        self.sampling_freq = sampling_freq
        self.sensor = BNO055(i2c_bus, i2c_address, mode)
        self.M = axes_to_matrix(axes)
        self.gyro_bias = np.array(gyro_bias, dtype=np.float64)  # rad/s, robot frame
        self.errors = 0

        self.last_imu_data = {"gyro": np.zeros(3), "accelero": np.array([0.0, 0.0, 9.81])}
        self.imu_queue = Queue(maxsize=1)
        if start_thread:
            Thread(target=self.imu_worker, daemon=True).start()

    def read_robot_frame(self):
        """Blocking read. Returns (gyro rad/s, accelero m/s^2) in the robot frame."""
        accel, gyro = self.sensor.read_raw()
        return self.M @ gyro - self.gyro_bias, self.M @ accel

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
    imu = BNO055Imu(50)
    while True:
        data = imu.get_data()
        print("gyro", np.around(data["gyro"], 3), "accelero", np.around(data["accelero"], 3))
        time.sleep(1 / 25)
