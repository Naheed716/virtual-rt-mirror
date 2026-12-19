"""Educational radiotherapy calculations.

These functions are intentionally simple and are for demonstration only.
They must not be used for clinical dose or monitor-unit calculations.
"""

from __future__ import annotations

import math


def example_pdd(depth_cm: float) -> float:
    """Return a bounded educational PDD curve for a depth in centimetres."""
    if not math.isfinite(depth_cm) or depth_cm < 0:
        raise ValueError("Depth must be finite and nonnegative")
    if depth_cm <= 1.5:
        pdd = 100.0
    elif depth_cm <= 5.0:
        pdd = 100.0 - (depth_cm - 1.5) * 4.0
    elif depth_cm <= 10.0:
        pdd = 86.0 - (depth_cm - 5.0) * 3.0
    else:
        pdd = 71.0 - (depth_cm - 10.0) * 2.0
    return max(pdd, 20.0)


def calculate_educational_mu(
    prescribed_cgy: float,
    depth_cm: float,
    dose_per_mu_cgy: float,
) -> tuple[float, float]:
    """Calculate a simple educational MU value and the corresponding PDD."""
    if not math.isfinite(prescribed_cgy) or prescribed_cgy <= 0:
        raise ValueError("Prescribed dose must be positive")
    if not math.isfinite(dose_per_mu_cgy) or dose_per_mu_cgy <= 0:
        raise ValueError("Dose per MU must be positive")

    pdd = example_pdd(depth_cm)
    mu = prescribed_cgy / ((pdd / 100.0) * dose_per_mu_cgy)
    return mu, pdd


def cobalt_decay(initial_dose_rate: float, elapsed_years: float, half_life_years: float = 5.27) -> float:
    """Calculate the remaining Cobalt-60 dose rate."""
    if initial_dose_rate < 0:
        raise ValueError("Initial dose rate cannot be negative")
    if elapsed_years < 0:
        raise ValueError("Elapsed time cannot be negative")
    if half_life_years <= 0:
        raise ValueError("Half-life must be positive")

    if not all(math.isfinite(value) for value in (initial_dose_rate, elapsed_years, half_life_years)):
        raise ValueError("Decay inputs must be finite")

    return initial_dose_rate * (0.5 ** (elapsed_years / half_life_years))
