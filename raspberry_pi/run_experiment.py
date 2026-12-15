"""Run one bounded experiment over USB and record commands plus sensor telemetry.

Requires vex_iq/brain_experiments.py, not the saved legacy Brain program.
No gamepad, GUI, server or ROS is required. Importing opens no hardware.
"""

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import secrets
import sys
import time

from experiment_protocol import PERIOD_MS, WATCHDOG_MS, command_packet, parse_state, validate_run_id

MAX_PERCENT = 30
MAX_PLAN_SECONDS = 15.0
BASELINE_SECONDS = 0.5
POST_SECONDS = 0.5
TELEMETRY_TIMEOUT_NS = 250_000_000


@dataclass(frozen=True)
class Plan:
    document: dict
    steps: tuple
    duration_s: float
    sha256: str

    def command_at(self, elapsed_s):
        remaining = elapsed_s - BASELINE_SECONDS
        if remaining < 0:
            return (0, 0, 0, 0)
        for duration, values in self.steps:
            if remaining < duration:
                return values
            remaining -= duration
        return (0, 0, 0, 0)

    @property
    def total_s(self):
        return BASELINE_SECONDS + self.duration_s + POST_SECONDS


def validate_plan(document: dict) -> Plan:
    if not isinstance(document, dict) or document.get("schema") != 2:
        raise ValueError("Expected an experiment plan with schema 2")
    steps = document.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 100:
        raise ValueError("Expected 1..100 experiment steps")
    validated = []
    for step in steps:
        if not isinstance(step, dict):
            raise ValueError("Invalid experiment step")
        duration = step.get("duration_s")
        values = step.get("motors_pct")
        if type(duration) not in (int, float) or not math.isfinite(duration) or not 0.05 <= duration <= 2:
            raise ValueError("Each step must last 0.05..2 seconds")
        if not isinstance(values, list) or len(values) != 4:
            raise ValueError("motors_pct must contain L/R/F/B")
        if any(type(value) is not int or abs(value) > MAX_PERCENT for value in values):
            raise ValueError("Initial experiments are limited to integer commands within +/-30 percent")
        validated.append((float(duration), tuple(values)))
    duration_s = sum(duration for duration, _ in validated)
    if duration_s > MAX_PLAN_SECONDS:
        raise ValueError("Experiment steps may total no more than 15 seconds")
    canonical = json.dumps(document, ensure_ascii=False, sort_keys=True, allow_nan=False).encode("utf-8")
    return Plan(document, tuple(validated), duration_s, hashlib.sha256(canonical).hexdigest())


def run(plan: Plan, transport, log_path: Path, *, run_id=None,
        clock=time.monotonic_ns, sleep=time.sleep):
    """Send at 50 Hz, independently drain telemetry, stop and return a summary.

    transport is a nonblocking pyserial-compatible object. On failure a STOP2 is
    attempted; if delivery fails the Brain's independent watchdog must stop it.
    """
    run_id = validate_run_id(run_id or secrets.token_hex(4))
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("x", encoding="utf-8", newline="\n") as log:
        def record(event, **data):
            log.write(json.dumps({"event": event, "pi_ns": clock(), **data},
                                 ensure_ascii=False, allow_nan=False) + "\n")
            log.flush()

        ready = False
        last_state = None
        last_rx_ns = None
        first_state = None
        sample_count = 0
        missing_samples = 0
        commands_sent = 0
        sent = {}
        buffer = bytearray()
        record("start", source="hardware", run_id=run_id, plan=plan.document,
               plan_sha256=plan.sha256, utc=datetime.now(timezone.utc).isoformat(),
               wheel_order=["L", "R", "F", "B"], period_ms=PERIOD_MS,
               watchdog_ms=WATCHDOG_MS, baseline_s=BASELINE_SECONDS, post_s=POST_SECONDS)

        def write(packet, *, seq=None, values=None):
            started = clock()
            written = transport.write(packet)
            if written != len(packet):
                raise OSError("Incomplete USB command write")
            ended = clock()
            record("tx", write_start_ns=started, write_end_ns=ended,
                   packet=packet.decode("ascii").rstrip("\n"),
                   command_seq=seq, motors_pct=values)
            return ended

        def receive():
            nonlocal ready, last_state, last_rx_ns, first_state, sample_count, missing_samples
            count = min(4096, transport.in_waiting)
            if not count:
                return
            chunk = transport.read(count)
            received = clock()
            buffer.extend(chunk)
            if len(buffer) > 8192:
                raise RuntimeError("USB input overflow")
            while b"\n" in buffer:
                raw, _, rest = buffer.partition(b"\n")
                buffer[:] = rest
                if len(raw) > 1024:
                    raise RuntimeError("USB line exceeds protocol limit")
                try:
                    line = raw.decode("ascii").strip()
                except UnicodeDecodeError:
                    record("rx_invalid", received_ns=received, hex=raw.hex())
                    if ready:
                        raise RuntimeError("Non-ASCII data in experiment stream")
                    continue
                record("rx", received_ns=received, packet=line)
                if line.startswith("FAULT2,"):
                    raise RuntimeError("Brain reported a hardware/sensor fault")
                if line.startswith("READY2," + run_id + ","):
                    if line != "READY2,{},{},{}".format(run_id, PERIOD_MS, WATCHDOG_MS):
                        raise RuntimeError("Unexpected Brain protocol timing")
                    ready = True
                elif line.startswith("S2,"):
                    state = parse_state(line)
                    if state.run_id != run_id:
                        if ready:
                            raise RuntimeError("Brain session changed during experiment")
                        continue
                    if last_state is not None:
                        if state.sample_seq <= last_state.sample_seq:
                            raise RuntimeError("Brain telemetry counter restarted or repeated")
                        if state.sample_start_ms < last_state.sample_end_ms:
                            raise RuntimeError("Brain clock restarted or wrapped")
                        missing_samples += state.sample_seq - last_state.sample_seq - 1
                    if state.command_seq >= 0 and state.command_seq not in sent:
                        raise RuntimeError("Brain echoed an unknown command")
                    last_state, last_rx_ns = state, received
                    first_state = first_state or state
                    sample_count += 1
                    record("state", received_ns=received, **asdict(state))

        error = None
        stop_reported = False
        try:
            write(("HELLO2," + run_id + "\n").encode("ascii"))
            deadline = clock() + 6_000_000_000
            while not ready or last_state is None:
                receive()
                if clock() >= deadline:
                    raise TimeoutError("No READY2 plus sensor frame; check the new Brain program and User Port")
                sleep(0.001)
            if last_state.status != "IDLE" or last_state.command_seq != -1:
                raise RuntimeError("Brain did not start the session stopped and idle")
            started = clock()
            next_tx = started
            finish = started + round(plan.total_s * 1_000_000_000)
            seq = 0
            while True:
                receive()
                now = clock()
                if now >= finish:
                    break
                if last_state.status in {"FAULT", "TIMEOUT", "STOPPED"}:
                    raise RuntimeError("Brain entered " + last_state.status)
                if now - last_rx_ns > TELEMETRY_TIMEOUT_NS:
                    raise TimeoutError("Sensor telemetry is stale")
                if sent:
                    acknowledged = sent.get(last_state.command_seq, next(iter(sent.values())))
                    if now - acknowledged > 200_000_000:
                        raise TimeoutError("Brain is not acknowledging recent commands")
                if now - next_tx > 100_000_000:
                    raise TimeoutError("Local command loop stalled")
                if now >= next_tx:
                    values = plan.command_at((now - started) / 1_000_000_000)
                    sent[seq] = write(command_packet(run_id, seq, values), seq=seq, values=values)
                    commands_sent += 1
                    seq = (seq + 1) & 65535
                    next_tx += PERIOD_MS * 1_000_000
                sleep(0.001)
        except BaseException as caught:
            error = caught
        finally:
            try:
                stop_sent = write(("STOP2," + run_id + "\n").encode("ascii"))
                deadline = clock() + 500_000_000
                while clock() < deadline:
                    receive()
                    if last_rx_ns is not None and last_rx_ns >= stop_sent and last_state.status == "STOPPED":
                        stop_reported = True
                        break
                    sleep(0.001)
            except BaseException as stop_error:
                record("stop_error", message=str(stop_error))
                error = error or stop_error
            summary = {
                "run_id": run_id, "log": str(log_path), "source": "hardware",
                "commands_sent": commands_sent, "samples_received": sample_count,
                "missing_samples": missing_samples, "brain_stop_reported": stop_reported,
                "error": None if error is None else type(error).__name__ + ": " + str(error),
                "first_state": None if first_state is None else asdict(first_state),
                "last_state": None if last_state is None else asdict(last_state),
            }
            record("finish", **summary)
        if error is not None:
            raise error
        if not stop_reported:
            raise TimeoutError("No STOPPED report; check watchdog operation before another trial")
        return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--port", default="/dev/ttyACM1", help="VEX Robotics User Port")
    parser.add_argument("--log", type=Path, help="New JSONL file; existing files are never overwritten")
    parser.add_argument("--dry-run", action="store_true", help="Validate plan without opening USB")
    args = parser.parse_args()
    try:
        plan = validate_plan(json.loads(args.plan.read_text(encoding="utf-8")))
        if args.dry_run:
            print(json.dumps({"plan": plan.document, "sha256": plan.sha256,
                              "total_s": plan.total_s, "hardware_opened": False}, ensure_ascii=False))
            return 0
        import serial
        run_id = secrets.token_hex(4)
        name = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + run_id + ".jsonl"
        log_path = args.log or Path("logs/experiments") / name
        with serial.Serial(args.port, 115200, timeout=0, write_timeout=0.05, exclusive=True) as port:
            result = run(plan, port, log_path, run_id=run_id)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except KeyboardInterrupt:
        print("Experiment interrupted; STOP2 attempted. Inspect the log.", file=sys.stderr)
        return 130
    except (OSError, RuntimeError, ValueError, ImportError) as error:
        print("Experiment failed: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
