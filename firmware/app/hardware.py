# app/hardware.py -- Adham: the LED and the touch counter
# Selim's main.py calls poll_touch() every 100 ms (10 times a second).
from machine import Pin, TouchPad
import time

# ---- LED on GPIO 2 (the blue LED marked D2) ----
led = Pin(2, Pin.OUT)
led.off()


def led_on():
    led.on()


def led_off():
    led.off()


def led_state():
    """'on' or 'off', the strings the API sends."""
    return "on" if led.value() else "off"


# ---- Touch counter on GPIO 4 (pin D4, the jumper wire) ----
# The ESP32 measures the pin's capacitance. A finger adds capacitance,
# so the reading DROPS when the wire is touched.
pad = TouchPad(Pin(4))
THRESHOLD = 0.30       # touched = reading is more than 30% below the baseline
RELEASE = 0.15         # released = back within 15% of the baseline (hysteresis)


def measure_baseline(samples=20):
    """Average reading with nobody touching the wire, taken at start-up."""
    total = 0
    for _ in range(samples):
        total += pad.read()
        time.sleep_ms(10)
    return total // samples


baseline = measure_baseline()
touched = False        # is the wire being touched right now?
touches = 0            # how many touches since boot
print("touch baseline", baseline)


def poll_touch():
    """Read the pin once. Count a touch only on the change from
    'not touched' to 'touched', so holding the wire still counts exactly one.
    The release level is closer to the baseline than the touch level, so a
    reading that wobbles around one level can't count twice."""
    global touched, touches
    try:
        value = pad.read()
    except ValueError:  # rare read error: skip this sample
        return
    if not touched and value < baseline * (1 - THRESHOLD):
        touched = True
        touches += 1
        print("touch", touches, "value", value)
    elif touched and value > baseline * (1 - RELEASE):
        touched = False
