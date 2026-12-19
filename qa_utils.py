"""Illustrative QA threshold checks for display and testing only."""

from __future__ import annotations


def linac_demo_qa_status(
    output_cgy: float,
    flatness_percent: float,
    symmetry_percent: float,
    laser_shift_mm: float,
    field_mismatch_mm: float,
    door_interlock: bool,
    emergency_stop: bool,
    gantry_couch_motion: bool,
) -> dict[str, bool]:
    return {
        "Output": 98 <= output_cgy <= 102,
        "Flatness": flatness_percent <= 3,
        "Symmetry": symmetry_percent <= 2,
        "Laser Alignment": laser_shift_mm <= 1,
        "Light Field Match": field_mismatch_mm <= 2,
        "Door Interlock": door_interlock,
        "Emergency Stop": emergency_stop,
        "Gantry / Couch": gantry_couch_motion,
    }


def cobalt_demo_qa_status(
    measured_rate: float,
    expected_rate: float,
    timer_error_seconds: float,
    field_mismatch_mm: float,
    laser_shift_mm: float,
    drawer_movement: bool,
    door_interlock: bool,
    emergency_retract: bool,
    room_monitor: bool,
) -> dict[str, bool]:
    return {
        "Output": abs(measured_rate - expected_rate) <= 0.05 + 1e-9,
        "Timer": timer_error_seconds <= 1,
        "Light Field": field_mismatch_mm <= 2,
        "Laser": laser_shift_mm <= 1,
        "Drawer": drawer_movement,
        "Door": door_interlock,
        "Emergency": emergency_retract,
        "Monitor": room_monitor,
    }
