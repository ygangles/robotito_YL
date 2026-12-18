"""
PS4 (DualShock 4) gamepad for the Open Duck Mini, same interface as XBoxController.

Default mapping = Linux kernel driver hid-playstation (kernel >= 5.12), as seen by pygame/SDL2,
over USB or Bluetooth. Check yours with: python scripts/rdk_check_gamepad.py

Robot controls (equivalent of the Xbox controls of the original runtime):
  Left stick       : walk forward/backward + strafe left/right
  Right stick (X)  : turn (yaw)
  Cross   (X)      : pause / unpause            (Xbox A)
  Circle  (O)      : random sound               (Xbox B)
  Square  ([])     : projector on/off           (Xbox X)
  Triangle(/\\)    : toggle head-control mode   (Xbox Y)
  L1               : sprint (faster gait)       (Xbox LB)
  R1               : (free)                     (Xbox RB)
  L2 / R2          : antennas
  D-pad up/down    : gait frequency offset +/-

Safety: if the controller disconnects, walking commands go to zero and it reconnects automatically.
"""

import os

# pygame needs these to work headless (SSH, no screen) on the RDK X5
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import time
from queue import Queue
from threading import Lock, Thread

import numpy as np
import pygame

from mini_bdx_runtime.buttons import Buttons

X_RANGE = [-0.15, 0.15]
Y_RANGE = [-0.2, 0.2]
YAW_RANGE = [-1.0, 1.0]

# rads
NECK_PITCH_RANGE = [-0.34, 1.1]
HEAD_PITCH_RANGE = [-0.78, 0.3]
HEAD_YAW_RANGE = [-0.5, 0.5]
HEAD_ROLL_RANGE = [-0.5, 0.5]

DEFAULT_BUTTON_MAP = {
    "cross": 0,
    "circle": 1,
    "triangle": 2,
    "square": 3,
    "l1": 4,
    "r1": 5,
    "l2": 6,
    "r2": 7,
    "share": 8,
    "options": 9,
    "ps": 10,
    "l3": 11,
    "r3": 12,
}

DEFAULT_AXIS_MAP = {
    "left_x": 0,
    "left_y": 1,
    "l2": 2,
    "right_x": 3,
    "right_y": 4,
    "r2": 5,
}


def _scale(v, rng):
    return v * abs(rng[1]) if v >= 0 else v * abs(rng[0])


class PS4Controller:
    def __init__(self, command_freq, only_head_control=False, deadzone=0.08, button_map=None, axis_map=None):
        self.command_freq = command_freq
        self.head_control_mode = only_head_control
        self.only_head_control = only_head_control
        self.deadzone = deadzone
        self.bmap = dict(DEFAULT_BUTTON_MAP, **(button_map or {}))
        self.amap = dict(DEFAULT_AXIS_MAP, **(axis_map or {}))

        self.last_commands = [0.0] * 7
        self.last_left_trigger = 0.0
        self.last_right_trigger = 0.0
        self.cmd_queue = Queue(maxsize=1)
        self.lock = Lock()
        self.p1 = None
        self.connected = False

        self.buttons = Buttons()
        self._ready = False
        Thread(target=self.commands_worker, daemon=True).start()

        print("[PS4] Waiting for the controller (USB cable or Bluetooth)...")
        while not self._ready:
            time.sleep(0.05)

    # ---------- pygame side (only touched from the worker thread) ----------

    def _try_connect(self):
        pygame.joystick.quit()
        pygame.joystick.init()
        if pygame.joystick.get_count() == 0:
            return False
        self.p1 = pygame.joystick.Joystick(0)
        self.p1.init()
        self.connected = True
        print(
            f"[PS4] Connected: '{self.p1.get_name()}' "
            f"({self.p1.get_numaxes()} axes, {self.p1.get_numbuttons()} buttons, {self.p1.get_numhats()} hats)"
        )
        return True

    def _axis(self, name):
        idx = self.amap[name]
        if idx is None or idx >= self.p1.get_numaxes():
            return 0.0
        return self.p1.get_axis(idx)

    def _button(self, name):
        idx = self.bmap[name]
        if idx is None or idx >= self.p1.get_numbuttons():
            return False
        return bool(self.p1.get_button(idx))

    def _stick(self, name):
        v = -1 * self._axis(name)
        if abs(v) < self.deadzone:
            return 0.0
        # rescale so the output starts at 0 right after the deadzone
        return float(np.sign(v) * (abs(v) - self.deadzone) / (1 - self.deadzone))

    def _trigger(self, name):
        # triggers rest at -1 and go to +1 when fully pressed
        t = float(np.around((self._axis(name) + 1) / 2, 3))
        return 0.0 if t < 0.1 else t

    def commands_worker(self):
        pygame.init()
        last_try = 0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.JOYDEVICEREMOVED:
                    print("[PS4] Controller DISCONNECTED -> commands set to zero")
                    self.connected = False
                    self.p1 = None
                elif event.type == pygame.JOYDEVICEADDED and not self.connected:
                    self._try_connect()

            if not self.connected:
                if time.time() - last_try > 1.0:
                    last_try = time.time()
                    self._try_connect()
                if not self.connected:
                    self._put(self._zero_commands())
                    self._ready = True
                    time.sleep(1 / self.command_freq)
                    continue

            try:
                self._put(self.get_commands())
            except pygame.error as e:
                print("[PS4]", e)
                self.connected = False
            self._ready = True
            time.sleep(1 / self.command_freq)

    def _put(self, item):
        if self.cmd_queue.full():
            try:
                self.cmd_queue.get_nowait()
            except Exception:
                pass
        self.cmd_queue.put(item)

    def _zero_commands(self):
        cmds = list(self.last_commands)
        cmds[0] = cmds[1] = cmds[2] = 0.0
        return (np.around(cmds, 3), False, False, False, False, False, False, 0.0, 0.0, 0)

    def get_commands(self):
        last_commands = list(self.last_commands)

        l_x = self._stick("left_x")
        l_y = self._stick("left_y")
        r_x = self._stick("right_x")

        left_trigger = self._trigger("l2")
        right_trigger = self._trigger("r2")

        if not self.head_control_mode:
            last_commands[0] = _scale(l_y, X_RANGE)  # forward/backward
            last_commands[1] = _scale(l_x, Y_RANGE)  # strafe
            last_commands[2] = _scale(r_x, YAW_RANGE)  # turn
        else:
            last_commands[0] = 0.0
            last_commands[1] = 0.0
            last_commands[2] = 0.0
            last_commands[3] = 0.0  # neck pitch 0 for now
            # same (inverted) sign convention as the original xbox_controller.py
            last_commands[4] = l_y * abs(HEAD_PITCH_RANGE[0]) if l_y >= 0 else l_y * abs(HEAD_PITCH_RANGE[1])
            last_commands[5] = l_x * abs(HEAD_YAW_RANGE[0]) if l_x >= 0 else l_x * abs(HEAD_YAW_RANGE[1])
            last_commands[6] = r_x * abs(HEAD_ROLL_RANGE[0]) if r_x >= 0 else r_x * abs(HEAD_ROLL_RANGE[1])

        A = self._button("cross")
        B = self._button("circle")
        X = self._button("square")
        Y = self._button("triangle")
        LB = self._button("l1")
        RB = self._button("r1")

        if Y and not self._prev_Y and not self.only_head_control:
            self.head_control_mode = not self.head_control_mode
            print("[PS4] Head control mode:", self.head_control_mode)
        self._prev_Y = Y

        up_down = self.p1.get_hat(0)[1] if self.p1.get_numhats() > 0 else 0

        return (np.around(last_commands, 3), A, B, X, Y, LB, RB, left_trigger, right_trigger, up_down)

    _prev_Y = False
    _last_buttons = (False, False, False, False, False, False, 0)

    # ---------- main loop side ----------

    def get_last_command(self):
        A, B, X, Y, LB, RB, up_down = self._last_buttons
        try:
            (
                self.last_commands,
                A,
                B,
                X,
                Y,
                LB,
                RB,
                self.last_left_trigger,
                self.last_right_trigger,
                up_down,
            ) = self.cmd_queue.get(False)  # non blocking
            self._last_buttons = (A, B, X, Y, LB, RB, up_down)
        except Exception:
            # no new data: keep the last known state
            pass

        self.buttons.update(A, B, X, Y, LB, RB, up_down == 1, up_down == -1)

        return (
            self.last_commands,
            self.buttons,
            self.last_left_trigger,
            self.last_right_trigger,
        )


if __name__ == "__main__":
    controller = PS4Controller(20)
    while True:
        cmds, buttons, lt, rt = controller.get_last_command()
        print(cmds, "A(cross)", buttons.A.is_pressed, "L2", lt, "R2", rt)
        time.sleep(0.05)
