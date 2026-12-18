"""
Feet contact switches.

Backends:
  - "hobot"  : RDK X5 (Hobot.GPIO, BOARD numbering). Defaults: left = pin 15, right = pin 13
               (same physical pins as BCM 22 / 27 used on the Raspberry Pi).
  - "blinka" : Raspberry Pi (original code, adafruit board/digitalio, BCM 22 / 27)
  - "none"   : no switches, always returns `fixed_value` (the policy expects contacts,
               so walking will be worse: use this only for tests)

Switches are wired between the GPIO and GND (pressed = LOW = contact).
"""

import time

LEFT_FOOT_PIN = 15  # physical pin (BOARD)
RIGHT_FOOT_PIN = 13


class FeetContacts:
    def __init__(self, backend="blinka", left_pin=LEFT_FOOT_PIN, right_pin=RIGHT_FOOT_PIN, active_low=True, fixed_value=(True, True)):
        self.backend = backend
        self.active_low = active_low
        self.fixed_value = [bool(v) for v in fixed_value]

        if backend == "hobot":
            import Hobot.GPIO as GPIO

            self.GPIO = GPIO
            GPIO.setwarnings(False)
            GPIO.setmode(GPIO.BOARD)
            self.pins = [left_pin, right_pin]
            for pin in self.pins:
                try:
                    GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
                except Exception:
                    # pull-ups may not be supported: use external 10k pull-ups to 3.3V
                    GPIO.setup(pin, GPIO.IN)
        elif backend == "blinka":
            import board
            import digitalio

            self.left_foot = digitalio.DigitalInOut(board.D22)
            self.left_foot.direction = digitalio.Direction.INPUT
            self.left_foot.pull = digitalio.Pull.UP

            self.right_foot = digitalio.DigitalInOut(board.D27)
            self.right_foot.direction = digitalio.Direction.INPUT
            self.right_foot.pull = digitalio.Pull.UP
        elif backend == "none":
            print(f"[FeetContacts] WARNING: no feet sensors, always returning {self.fixed_value}")
        else:
            raise ValueError(f"Unknown feet contacts backend: {backend}")

    def _contact(self, level):
        return (not level) if self.active_low else bool(level)

    def get(self):
        if self.backend == "hobot":
            return [self._contact(self.GPIO.input(p)) for p in self.pins]
        if self.backend == "blinka":
            return [self._contact(self.left_foot.value), self._contact(self.right_foot.value)]
        return list(self.fixed_value)

    def stop(self):
        if self.backend == "hobot":
            self.GPIO.cleanup(self.pins)
        elif self.backend == "blinka":
            self.left_foot.deinit()
            self.right_foot.deinit()


if __name__ == "__main__":
    import sys

    feet_contacts = FeetContacts(sys.argv[1] if len(sys.argv) > 1 else "hobot")
    try:
        while True:
            print("left, right =", feet_contacts.get())
            time.sleep(0.05)
    finally:
        feet_contacts.stop()
