"""Lightweight, reliable runner for the SiteLedger Data Engineering Pipeline.

Wraps `python -m data_platform.pipeline` without duplicating ETL business logic.

Features:
- Atomic lock file (`O_CREAT | O_EXCL`) preventing concurrent runs against the same warehouse.
- Stale lock recovery when an interrupted process leaves a lock older than `--stale-lock-seconds`.
- Configurable per-attempt timeout (`--timeout-seconds`).
- Safe transient-only retry (`--max-retries`, `--retry-delay-seconds`):
  * Exit code 0 -> success (no retry)
  * Exit code 1 -> permanent Data Quality failure (NEVER retried)
  * Exit code 2 -> invalid CLI / configuration error (NEVER retried)
  * Exit code 3 or subprocess timeout -> eligible transient failure (retried up to --max-retries)
- Structured JSON logs capturing duration, exit codes, and attempt metadata.
- Propagates failures via non-zero exit codes.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Iterator

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_LOCK_PATH = REPO_ROOT / "data_platform" / "warehouse" / ".pipeline.lock"

EXIT_OK = 0
EXIT_DQ_FAILED = 1
EXIT_BAD_ARGS = 2
EXIT_TRANSIENT = 3
EXIT_LOCKED = 4
EXIT_TIMEOUT = 124

NON_RETRYABLE_EXIT_CODES = {EXIT_OK, EXIT_DQ_FAILED, EXIT_BAD_ARGS}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log(event: str, **fields: Any) -> None:
    payload = {"ts": _utc_now(), "logger": "data_platform.runner", "event": event, **fields}
    print(json.dumps(payload), flush=True)


class LockAcquisitionError(RuntimeError):
    """Raised when another active pipeline run holds the warehouse lock."""


@contextmanager
def pipeline_lock(
    lock_path: pathlib.Path = DEFAULT_LOCK_PATH,
    *,
    stale_lock_seconds: float = 3600.0,
    company: str = "ELFARIDA-DEMO",
) -> Iterator[None]:
    """Acquires an atomic filesystem lock with stale-lock recovery."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    meta = json.dumps({"pid": os.getpid(), "started_at": _utc_now(), "company": company})

    def _try_create() -> bool:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            return False
        try:
            os.write(fd, meta.encode("utf-8"))
        finally:
            os.close(fd)
        return True

    if not _try_create():
        # Evaluate whether existing lock is stale
        try:
            age_seconds = time.time() - lock_path.stat().st_mtime
        except FileNotFoundError:
            age_seconds = stale_lock_seconds + 1

        if age_seconds > stale_lock_seconds:
            _log(
                "stale_lock_recovered",
                lock_path=str(lock_path.name),
                age_seconds=round(age_seconds, 2),
                stale_threshold_seconds=stale_lock_seconds,
            )
            try:
                lock_path.unlink()
            except FileNotFoundError:
                pass
            if not _try_create():
                raise LockAcquisitionError("Concurrent pipeline run acquired lock during recovery.")
        else:
            raise LockAcquisitionError(
                f"Pipeline lock is actively held (age={round(age_seconds, 1)}s < {stale_lock_seconds}s)."
            )

    try:
        yield
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def build_pipeline_command(
    *,
    python_exe: str | None = None,
    mode: str = "full",
    company: str = "ELFARIDA-DEMO",
    skip_extract: bool = False,
    bronze_only: bool = False,
) -> list[str]:
    cmd = [
        python_exe or sys.executable,
        "-m",
        "data_platform.pipeline",
        "--mode",
        mode,
        "--company",
        company,
    ]
    if skip_extract:
        cmd.append("--skip-extract")
    if bronze_only:
        cmd.append("--bronze-only")
    return cmd


def _default_executor(cmd: list[str], timeout_seconds: float) -> int:
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    repo_str = str(REPO_ROOT)
    env["PYTHONPATH"] = f"{repo_str}{os.pathsep}{existing_pp}" if existing_pp else repo_str
    res = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        timeout=timeout_seconds,
        check=False,
    )
    return res.returncode


def run_with_safeguards(
    *,
    mode: str = "full",
    company: str = "ELFARIDA-DEMO",
    skip_extract: bool = False,
    bronze_only: bool = False,
    lock_path: pathlib.Path = DEFAULT_LOCK_PATH,
    stale_lock_seconds: float = 3600.0,
    timeout_seconds: float = 300.0,
    max_retries: int = 1,
    retry_delay_seconds: float = 2.0,
    python_exe: str | None = None,
    executor: Callable[[list[str], float], int] | None = None,
) -> dict[str, Any]:
    """Executes the pipeline CLI under lock, timeout, and transient-only retry guards."""
    if mode != "full":
        _log("invalid_mode", mode=mode)
        return {"ok": False, "exit_code": EXIT_BAD_ARGS, "attempts": 0, "duration_seconds": 0.0}
    if skip_extract and bronze_only:
        _log("invalid_args", reason="--skip-extract and --bronze-only are mutually exclusive")
        return {"ok": False, "exit_code": EXIT_BAD_ARGS, "attempts": 0, "duration_seconds": 0.0}

    cmd = build_pipeline_command(
        python_exe=python_exe,
        mode=mode,
        company=company,
        skip_extract=skip_extract,
        bronze_only=bronze_only,
    )
    run_fn = executor or _default_executor
    overall_start = time.monotonic()

    try:
        with pipeline_lock(lock_path, stale_lock_seconds=stale_lock_seconds, company=company):
            last_code = EXIT_TRANSIENT
            attempts = 0
            for attempt in range(1, max_retries + 2):
                attempts = attempt
                t0 = time.monotonic()
                timed_out = False
                try:
                    last_code = run_fn(cmd, timeout_seconds)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    last_code = EXIT_TIMEOUT
                dt = round(time.monotonic() - t0, 3)

                _log(
                    "pipeline_attempt_finished",
                    attempt=attempt,
                    exit_code=last_code,
                    timed_out=timed_out,
                    duration_seconds=dt,
                    company=company,
                    mode=mode,
                    skip_extract=skip_extract,
                    bronze_only=bronze_only,
                )

                if last_code == EXIT_OK:
                    return {
                        "ok": True,
                        "exit_code": EXIT_OK,
                        "attempts": attempts,
                        "duration_seconds": round(time.monotonic() - overall_start, 3),
                        "command": cmd,
                    }

                # Never retry permanent DQ failures (1) or invalid arguments (2)
                if last_code in NON_RETRYABLE_EXIT_CODES:
                    _log("no_retry_permanent_failure", exit_code=last_code)
                    break

                # Eligible transient failure (e.g., exit code 3 or timeout)
                if attempt <= max_retries and (last_code == EXIT_TRANSIENT or last_code == EXIT_TIMEOUT):
                    _log("retrying_transient_failure", next_attempt=attempt + 1, delay_seconds=retry_delay_seconds)
                    if retry_delay_seconds > 0:
                        time.sleep(retry_delay_seconds)
                    continue
                break

            return {
                "ok": False,
                "exit_code": last_code,
                "attempts": attempts,
                "duration_seconds": round(time.monotonic() - overall_start, 3),
                "command": cmd,
            }
    except LockAcquisitionError as exc:
        _log("lock_busy", reason=str(exc))
        return {
            "ok": False,
            "exit_code": EXIT_LOCKED,
            "attempts": 0,
            "duration_seconds": round(time.monotonic() - overall_start, 3),
            "error": str(exc),
        }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="SiteLedger Pipeline Runner with Lock, Timeout & Retry")
    parser.add_argument("--mode", default="full", choices=["full", "incremental"])
    parser.add_argument("--company", default="ELFARIDA-DEMO")
    parser.add_argument("--skip-extract", action="store_true")
    parser.add_argument("--bronze-only", action="store_true")
    parser.add_argument("--timeout-seconds", type=float, default=300.0)
    parser.add_argument("--max-retries", type=int, default=1)
    parser.add_argument("--retry-delay-seconds", type=float, default=2.0)
    parser.add_argument("--stale-lock-seconds", type=float, default=3600.0)
    args = parser.parse_args(argv)

    result = run_with_safeguards(
        mode=args.mode,
        company=args.company,
        skip_extract=args.skip_extract,
        bronze_only=args.bronze_only,
        timeout_seconds=args.timeout_seconds,
        max_retries=args.max_retries,
        retry_delay_seconds=args.retry_delay_seconds,
        stale_lock_seconds=args.stale_lock_seconds,
    )
    if not result["ok"]:
        raise SystemExit(result["exit_code"])


if __name__ == "__main__":
    main()
