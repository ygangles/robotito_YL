"""
Builds the platform specific devices (IMU, gamepad, feet contacts) from duck_config.json,
so the same scripts run on the Raspberry Pi (original) and on the RDK X5.
Imports are lazy: on the RDK X5 the adafruit/blinka libraries are not needed.
"""

from mini_bdx_runtime.duck_config import DuckConfig


def make_imu(duck_config: DuckConfig, sampling_freq=50, pitch_bias=0):
    if duck_config.imu_type == "dfrobot_sen0696":
        from mini_bdx_runtime.dfrobot_imu import DFRobotImu

        return DFRobotImu(
            sampling_freq=sampling_freq,
            i2c_bus=duck_config.imu_i2c_bus,
            i2c_address=duck_config.imu_i2c_address,
            axes=duck_config.imu_axes,
            gyro_bias=duck_config.imu_gyro_bias,
            read_delay_s=duck_config.imu_read_delay_s,
            accel_range_g=duck_config.imu_accel_range_g,
            gyro_range_dps=duck_config.imu_gyro_range_dps,
        )
    if duck_config.imu_type == "bno055":
        from mini_bdx_runtime.raw_imu import Imu

        return Imu(
            sampling_freq=sampling_freq,
            user_pitch_bias=pitch_bias,
            upside_down=duck_config.imu_upside_down,
        )
    raise ValueError(f"Unknown imu type: {duck_config.imu_type}")


def make_controller(duck_config: DuckConfig, command_freq=20, only_head_control=False):
    if duck_config.gamepad_type == "ps4":
        from mini_bdx_runtime.ps4_controller import PS4Controller

        return PS4Controller(
            command_freq,
            only_head_control=only_head_control,
            deadzone=duck_config.gamepad_deadzone,
            button_map=duck_config.gamepad_button_map,
            axis_map=duck_config.gamepad_axis_map,
        )
    if duck_config.gamepad_type == "xbox":
        from mini_bdx_runtime.xbox_controller import XBoxController

        return XBoxController(command_freq, only_head_control=only_head_control)
    raise ValueError(f"Unknown gamepad type: {duck_config.gamepad_type}")


def make_feet_contacts(duck_config: DuckConfig):
    from mini_bdx_runtime.feet_contacts import FeetContacts

    return FeetContacts(
        backend=duck_config.feet_backend,
        left_pin=duck_config.feet_left_pin,
        right_pin=duck_config.feet_right_pin,
        active_low=duck_config.feet_active_low,
        fixed_value=duck_config.feet_fixed_value,
    )
