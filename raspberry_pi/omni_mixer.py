"""Commands for four omni wheels at the centres of the chassis sides.

The wheel order is (left, right, front, back), matching M,L,R,F,B on the Pi.
This uses the motor directions already established in Robot_Control.py:
left/right positive drives old-forward; front/back positive drives old-right.
Positive turn adds to left/front and subtracts from right/back.

At forward_angle_deg=45, new-forward is halfway between old-forward and
old-right. Use -45 to choose the other front corner, or 0 for the old frame.
This is a fixed direction relative to the chassis, without a gyro correction.
"""

import math
from typing import Sequence


def mix_omni(
    forward: float,
    right: float,
    turn: float,
    forward_angle_deg: float = 45.0,
    max_pct: float = 100.0,
    cubic: float = 0.0,
) -> tuple[float, float, float, float]:
    """Map joystick inputs (-1..1) to (L, R, F, B) in signed percent.

    Scale all four values together when a combined command exceeds max_pct.
    Keep the results as floats until after any acceleration limiting.

    cubic blends linear (0) and cubic (1) joystick response. Shape translation
    magnitude before mixing, preserving stick direction. Beyond unit stick
    magnitude, retain the existing saturation behaviour. Shape turn separately.
    This curve changes sensitivity; use ramp_wheels to limit changes over time.
    """
    if not all(math.isfinite(v) and -1.0 <= v <= 1.0
               for v in (forward, right, turn)):
        raise ValueError("forward, right and turn must be finite and in -1..1")
    if not math.isfinite(forward_angle_deg):
        raise ValueError("forward_angle_deg must be finite")
    if not math.isfinite(max_pct) or not 0.0 <= max_pct <= 100.0:
        raise ValueError("max_pct must be finite and in 0..100")
    if not math.isfinite(cubic) or not 0.0 <= cubic <= 1.0:
        raise ValueError("cubic must be finite and in 0..1")

    strength = min(1.0, math.hypot(forward, right))
    translation_gain = (1.0 - cubic) + cubic * strength ** 2
    forward *= translation_gain
    right *= translation_gain
    turn = (1.0 - cubic) * turn + cubic * turn ** 3

    angle = math.radians(forward_angle_deg)
    old_forward = forward * math.cos(angle) - right * math.sin(angle)
    old_right = forward * math.sin(angle) + right * math.cos(angle)

    wheels = (
        old_forward + turn,
        old_forward - turn,
        old_right + turn,
        old_right - turn,
    )
    scale = max(1.0, *(abs(value) for value in wheels))
    return tuple(value * max_pct / scale for value in wheels)


def ramp_wheels(
    current: Sequence[float],
    target: Sequence[float],
    dt: float,
    rate_pct_per_s: float = 50.0,
) -> tuple[float, float, float, float]:
    """Move towards target using elapsed seconds and percentage points/second.

    Call repeatedly, retaining the returned floats as current. One shared
    interpolation factor coordinates the four motors during each update.
    50 percentage points/second takes one second to go from 0 to 50 percent.
    This limits motor speed commands; it does not measure chassis acceleration.
    """
    if len(current) != 4 or len(target) != 4:
        raise ValueError("current and target must contain (L, R, F, B)")
    if not all(math.isfinite(v) and -100.0 <= v <= 100.0
               for v in (*current, *target)):
        raise ValueError("wheel commands must be finite and in -100..100")
    if not math.isfinite(dt) or dt < 0.0:
        raise ValueError("dt must be finite and nonnegative")
    if not math.isfinite(rate_pct_per_s) or rate_pct_per_s <= 0.0:
        raise ValueError("rate_pct_per_s must be finite and positive")

    differences = tuple(goal - value for value, goal in zip(current, target))
    largest_change = max(abs(value) for value in differences)
    if largest_change == 0.0:
        return tuple(target)

    fraction = min(1.0, rate_pct_per_s * dt / largest_change)
    return tuple(value + fraction * difference
                 for value, difference in zip(current, differences))
