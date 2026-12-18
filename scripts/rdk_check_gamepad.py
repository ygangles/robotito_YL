"""
Step 1 test: PS4 controller (no motors move).

  python scripts/rdk_check_gamepad.py          -> raw view: which index each button/axis has
  python scripts/rdk_check_gamepad.py --mapped -> what the robot will receive (walk commands, buttons)

If a button/axis index differs from the defaults in ps4_controller.py, put the right
index in ~/duck_config.json -> "gamepad" -> "button_map" / "axis_map".
"""

import argparse
import os
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--mapped", action="store_true")
args = parser.parse_args()

if args.mapped:
    from mini_bdx_runtime.duck_config import DuckConfig
    from mini_bdx_runtime.hardware import make_controller

    ctrl = make_controller(DuckConfig(ignore_default=True), 20)
    print("Move the sticks / press buttons. Ctrl+C to quit.")
    while True:
        cmds, b, lt, rt = ctrl.get_last_command()
        pressed = [n for n in ["A", "B", "X", "Y", "LB", "RB", "dpad_up", "dpad_down"] if getattr(b, n).is_pressed]
        print(
            f"vx={cmds[0]:+.3f} vy={cmds[1]:+.3f} yaw={cmds[2]:+.3f} head={np.around(cmds[3:], 2)} "
            f"L2={lt:.2f} R2={rt:.2f} buttons={pressed}          ",
            end="\r",
        )
        time.sleep(0.05)

import pygame

pygame.init()
pygame.joystick.init()
print("Waiting for a controller (USB or Bluetooth)...")
while pygame.joystick.get_count() == 0:
    time.sleep(0.5)
    pygame.joystick.quit()
    pygame.joystick.init()

js = pygame.joystick.Joystick(0)
js.init()
print(f"Found: '{js.get_name()}' axes={js.get_numaxes()} buttons={js.get_numbuttons()} hats={js.get_numhats()}")
print("Press each button and move each stick/trigger. Ctrl+C to quit.\n")
print("Expected (hid-playstation): buttons cross=0 circle=1 triangle=2 square=3 L1=4 R1=5 L2=6 R2=7")
print("                            share=8 options=9 PS=10 L3=11 R3=12")
print("                            axes left_x=0 left_y=1 L2=2 right_x=3 right_y=4 R2=5, d-pad = hat 0\n")

while True:
    for e in pygame.event.get():
        if e.type == pygame.JOYBUTTONDOWN:
            print(f"BUTTON {e.button} pressed")
        elif e.type == pygame.JOYHATMOTION:
            print(f"HAT {e.hat} -> {e.value}")
        elif e.type == pygame.JOYAXISMOTION and abs(e.value) > 0.5:
            print(f"AXIS {e.axis} -> {e.value:+.2f}")
        elif e.type == pygame.JOYDEVICEREMOVED:
            print("Controller disconnected")
    time.sleep(0.01)
