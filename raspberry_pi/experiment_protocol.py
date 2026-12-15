"""Experiment protocol 2: side-mounted omni wheels, always in L/R/F/B order."""

from dataclasses import dataclass
import math
import re

PERIOD_MS = 20
WATCHDOG_MS = 150
STATUSES = {"IDLE", "ACTIVE", "TIMEOUT", "STOPPED", "FAULT"}


def validate_run_id(value: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{8}", value):
        raise ValueError("run_id must be eight lowercase hexadecimal characters")
    return value


def command_packet(run_id: str, seq: int, motors_pct) -> bytes:
    validate_run_id(run_id)
    if type(seq) is not int or not 0 <= seq <= 65535:
        raise ValueError("Invalid command sequence")
    values = tuple(motors_pct)
    if len(values) != 4 or any(type(v) is not int or not -100 <= v <= 100 for v in values):
        raise ValueError("Expected four integer percentages in L/R/F/B order")
    return ("C2,{},{},{},{},{},{}\n".format(run_id, seq, *values)).encode("ascii")


@dataclass(frozen=True)
class State:
    run_id: str
    sample_seq: int
    command_seq: int
    command_rx_ms: int
    command_apply_ms: int
    sample_start_ms: int
    sample_end_ms: int
    position_deg: tuple[float, float, float, float]
    velocity_rpm: tuple[float, float, float, float]
    gyro_rotation_deg: float
    gyro_z_dps: float
    status: str


def parse_state(line: str) -> State:
    fields = line.strip().split(",")
    if len(fields) != 19 or fields[0] != "S2":
        raise ValueError("Expected an S2 packet with 19 fields")
    run_id = validate_run_id(fields[1])
    sample, command, received, applied, start, end = map(int, fields[2:8])
    values = tuple(float(value) for value in fields[8:18])
    status = fields[18]
    if sample < 0 or not -1 <= command <= 65535 or start < 0 or end < start:
        raise ValueError("Invalid telemetry counters or sample interval")
    if command == -1:
        if (received, applied) != (-1, -1):
            raise ValueError("No command should have no command timestamps")
    elif not 0 <= received <= applied <= start:
        raise ValueError("Invalid command timestamps")
    if not all(math.isfinite(value) for value in values) or status not in STATUSES:
        raise ValueError("Invalid sensor value or controller status")
    return State(run_id, sample, command, received, applied, start, end,
                 values[:4], values[4:8], values[8], values[9], status)
