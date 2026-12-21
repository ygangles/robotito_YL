import json
from typing import Optional
import os

HOME_DIR = os.path.expanduser("~")


class DuckConfig:

    def __init__(
        self,
        config_json_path: Optional[str] = f"{HOME_DIR}/duck_config.json",
        ignore_default: bool = False,
    ):
        """
        Looks for duck_config.json in the home directory by default.
        If not found, uses default values.
        """
        self.default = False
        try:
            self.json_config = (
                json.load(open(config_json_path, "r")) if config_json_path else {}
            )
        except FileNotFoundError:
            print(
                f"Warning : didn't find the config json file at {config_json_path}, using default values"
            )
            self.json_config = {}
            self.default = True

        if config_json_path is None:
            print("Warning : didn't provide a config json path, using default values")
            self.default = True

        if self.default and not ignore_default:
            print("")
            print("")
            print("")
            print("")
            print("======")
            print(
                "WARNING : Running with default values probably won't work well. Please make a duck_config.json file and set the parameters."
            )
            res = input("Do you still want to run ? (y/N)")
            if res.lower() != "y":
                print("Exiting...")
                exit(1)

        self.start_paused = self.json_config.get("start_paused", False)
        self.imu_upside_down = self.json_config.get("imu_upside_down", False)
        self.phase_frequency_factor_offset = self.json_config.get(
            "phase_frequency_factor_offset", 0.0
        )

        expression_features = self.json_config.get("expression_features", {})

        self.eyes = expression_features.get("eyes", False)
        self.projector = expression_features.get("projector", False)
        self.antennas = expression_features.get("antennas", False)
        self.speaker = expression_features.get("speaker", False)
        self.microphone = expression_features.get("microphone", False)
        self.camera = expression_features.get("camera", False)

        # default joints offsets are 0.0
        self.joints_offset = self.json_config.get(
            "joints_offsets",
            {
                "left_hip_yaw": 0.0,
                "left_hip_roll": 0.0,
                "left_hip_pitch": 0.0,
                "left_knee": 0.0,
                "left_ankle": 0.0,
                "neck_pitch": 0.0,
                "head_pitch": 0.0,
                "head_yaw": 0.0,
                "head_roll": 0.00,
                "right_hip_yaw": 0.0,
                "right_hip_roll": 0.0,
                "right_hip_pitch": 0.0,
                "right_knee": 0.0,
                "right_ankle": 0.0,
            },
        )

        # ------------------------------------------------------------------
        # Platform specific hardware (added for the RDK X5 port).
        # Without a "platform" key the original Raspberry Pi hardware is used
        # (BNO055 IMU with adafruit/blinka, Xbox controller, blinka feet contacts).
        # ------------------------------------------------------------------
        self.config_json_path = config_json_path
        self.platform = self.json_config.get("platform", "rpi")
        rdk = self.platform == "rdk_x5"

        self.serial_port = self.json_config.get("serial_port", "/dev/ttyACM0")

        imu = self.json_config.get("imu", {})
        # "bno055_smbus": BNO055 (DFRobot SEN0253) read with smbus2 (RDK X5)
        # "bno055": original adafruit/blinka driver (Raspberry Pi)
        self.imu_type = imu.get("type", "bno055_smbus" if rdk else "bno055")
        if self.imu_type in ("dfrobot_sen0696", "sen0696"):
            # Old configs written before switching to the SEN0253 (BNO055)
            print(
                f'WARNING: imu type "{self.imu_type}" is obsolete, using "bno055_smbus" '
                f"(DFRobot SEN0253). Update \"imu\" -> \"type\" in {config_json_path}"
            )
            self.imu_type = "bno055_smbus"
        self.imu_i2c_bus = int(imu.get("i2c_bus", 5))
        self.imu_i2c_address = int(str(imu.get("i2c_address", "0x28")), 0)
        self.imu_mode = imu.get("mode", "NDOF")
        self.imu_axes = imu.get("axes", ["x", "y", "z"])
        self.imu_gyro_bias = imu.get("gyro_bias", [0.0, 0.0, 0.0])

        gamepad = self.json_config.get("gamepad", {})
        self.gamepad_type = gamepad.get("type", "ps4" if rdk else "xbox")
        self.gamepad_deadzone = float(gamepad.get("deadzone", 0.08))
        self.gamepad_button_map = gamepad.get("button_map", {})
        self.gamepad_axis_map = gamepad.get("axis_map", {})

        feet = self.json_config.get("feet_contacts", {})
        self.feet_backend = feet.get("backend", "hobot" if rdk else "blinka")
        self.feet_left_pin = int(feet.get("left_pin", 15))
        self.feet_right_pin = int(feet.get("right_pin", 13))
        self.feet_active_low = bool(feet.get("active_low", True))
        self.feet_fixed_value = feet.get("fixed_value", [True, True])
