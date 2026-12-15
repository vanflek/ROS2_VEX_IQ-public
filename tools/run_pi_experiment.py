"""Upload a bounded trial to Raspberry Pi, run it over SSH and retrieve its log.

Uses existing OpenSSH authentication. Never stores passwords, changes keys,
installs packages or starts a persistent remote service.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import secrets
import shlex
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "raspberry_pi"))
from run_experiment import validate_plan

SSH_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
               "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=2"]


def remote_path(value):
    path = PurePosixPath(value)
    if not path.is_absolute() or ".." in path.parts or not re.fullmatch(r"/[A-Za-z0-9_./-]+", value):
        raise ValueError("Use an absolute remote path without spaces or '..'")
    return str(path)


def execute(plan_path, host, user, remote_root, remote_python, port, output_root, *, dry_run=False):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", host):
        raise ValueError("Invalid host name or IPv4 address")
    if not re.fullmatch(r"[a-z_][a-z0-9_-]*", user):
        raise ValueError("Invalid Linux username")
    remote_root, remote_python, port = map(remote_path, (remote_root, remote_python, port))
    if not remote_root.startswith("/home/" + user + "/"):
        raise ValueError("Remote experiment directory must be inside the selected user's home")
    if not port.startswith("/dev/"):
        raise ValueError("Expected a serial device under /dev/")
    plan = validate_plan(json.loads(Path(plan_path).read_text(encoding="utf-8")))
    job_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + secrets.token_hex(4)
    remote_job = remote_root + "/" + job_id
    destination = user + "@" + host
    command = [remote_python, "-u", remote_job + "/run_experiment.py", remote_job + "/plan.json",
               "--port", port, "--log", remote_job + "/run.jsonl"]
    if dry_run:
        return {"hardware_opened": False, "ssh_started": False, "plan_sha256": plan.sha256,
                "total_s": plan.total_s, "destination": destination, "remote_command": command}

    local_job = Path(output_root) / job_id
    local_job.mkdir(parents=True, exist_ok=False)
    upload = local_job / "upload"
    upload.mkdir()
    for name in ("run_experiment.py", "experiment_protocol.py"):
        shutil.copyfile(ROOT / "raspberry_pi" / name, upload / name)
    (upload / "plan.json").write_text(json.dumps(plan.document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    request = {"job_id": job_id, "destination": destination, "remote_job": remote_job,
               "remote_command": command, "plan_sha256": plan.sha256,
               "upload_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                 for path in sorted(upload.iterdir())}}
    (local_job / "request.json").write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")

    def call(arguments, timeout):
        return subprocess.run(arguments, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, check=False)

    def require(result, action):
        if result.returncode:
            raise RuntimeError(action + ": " + result.stderr.strip())

    created = call(["ssh", *SSH_OPTIONS, destination, shlex.join(["mkdir", "-p", "--", remote_job])], 15)
    require(created, "Cannot create remote job directory; check SSH authentication")
    transferred = call(["scp", "-q", *SSH_OPTIONS, *[str(path.resolve()) for path in sorted(upload.iterdir())],
                        destination + ":" + remote_job + "/"], 30)
    require(transferred, "Cannot upload experiment")
    result = None
    failure = None
    collected = None
    try:
        # The plan itself lasts at most 16 seconds, plus handshake/stop deadlines.
        result = call(["ssh", *SSH_OPTIONS, destination, shlex.join(command)], 30)
        (local_job / "stdout.txt").write_text(result.stdout, encoding="utf-8")
        (local_job / "stderr.txt").write_text(result.stderr, encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired, KeyboardInterrupt) as error:
        failure = error
    finally:
        try:
            collected = call(["scp", "-q", *SSH_OPTIONS, destination + ":" + remote_job + "/run.jsonl",
                              str((local_job / "run.jsonl").resolve())], 30)
        except (OSError, subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            failure = failure or error
        log_validated = False
        validation_error = None
        if collected is not None and collected.returncode == 0:
            try:
                events = [json.loads(line) for line in (local_job / "run.jsonl").read_text(encoding="utf-8").splitlines()]
                first, last = events[0], events[-1]
                log_validated = (first.get("event") == "start" and first.get("source") == "hardware"
                                 and first.get("plan_sha256") == plan.sha256
                                 and last.get("event") == "finish" and last.get("error") is None
                                 and last.get("brain_stop_reported") is True)
                if not log_validated:
                    validation_error = "Journal has no matching completed trial with STOPPED report"
            except (OSError, ValueError, IndexError) as error:
                validation_error = str(error)
        summary = {"job_id": job_id, "local_directory": str(local_job.resolve()),
                   "remote_log": remote_job + "/run.jsonl",
                   "remote_exit_code": None if result is None else result.returncode,
                   "log_collected": collected is not None and collected.returncode == 0,
                   "log_validated": log_validated, "validation_error": validation_error,
                   "transfer_error": None if collected is None else collected.stderr.strip(),
                   "error": None if failure is None else str(failure)}
        (local_job / "collection.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if failure is not None:
        raise RuntimeError("Remote trial interrupted; inspect " + str(local_job / "collection.json")) from failure
    if result.returncode or not summary["log_collected"] or not summary["log_validated"]:
        raise RuntimeError("Trial or log collection failed; inspect " + str(local_job))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--host", required=True)
    parser.add_argument("--user", required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--remote-python", required=True)
    parser.add_argument("--port", default="/dev/ttyACM1")
    parser.add_argument("--output-root", type=Path, default=ROOT / "logs/remote_experiments")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        result = execute(args.plan, args.host, args.user, args.remote_root, args.remote_python,
                         args.port, args.output_root, dry_run=args.dry_run)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
