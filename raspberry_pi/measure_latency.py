"""Measure PING/PONG USB round-trip times with the separate Brain test program.

The normal brain_usb_drive.py handles motor commands only and does not answer
these packets. Use this diagnostic with the PING/PONG Brain program.
"""

import argparse
import statistics
import time

import serial


DEFAULT_PORT = "/dev/ttyACM1"
BAUDRATE = 115200
DEFAULT_COUNT = 1000


def measure(port: str, count: int) -> tuple[list[float], int]:
    times_ms = []
    lost = 0

    with serial.Serial(port, BAUDRATE, timeout=1) as vex:
        time.sleep(0.3)
        vex.reset_input_buffer()
        for seq in range(count):
            expected = f"PONG,{seq}"
            started = time.perf_counter()
            vex.write(f"PING,{seq}\n".encode("ascii"))
            vex.flush()
            reply = vex.readline().decode("ascii", errors="replace").strip()
            elapsed_ms = (time.perf_counter() - started) * 1000

            if reply == expected:
                times_ms.append(elapsed_ms)
            else:
                lost += 1
                print(f"{seq}: expected {expected!r}, received {reply!r}")
            time.sleep(0.02)

    return times_ms, lost


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=DEFAULT_PORT)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("--count must be positive")

    times_ms, lost = measure(args.port, args.count)
    print(f"Answers: {len(times_ms)}/{args.count}; lost: {lost}")
    if not times_ms:
        return 1

    ordered = sorted(times_ms)
    p95 = ordered[int(0.95 * (len(ordered) - 1))]
    print(
        f"RTT: min {min(times_ms):.1f} ms; "
        f"median {statistics.median(times_ms):.1f} ms; "
        f"p95 {p95:.1f} ms; max {max(times_ms):.1f} ms"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
