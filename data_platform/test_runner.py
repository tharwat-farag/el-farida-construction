"""Phase C automated tests for runner locking, stale-lock recovery, retry, timeout & args."""

from __future__ import annotations

import os
import pathlib
import subprocess
import time

from data_platform.runner import (
    EXIT_BAD_ARGS,
    EXIT_DQ_FAILED,
    EXIT_LOCKED,
    EXIT_OK,
    EXIT_TIMEOUT,
    EXIT_TRANSIENT,
    pipeline_lock,
    run_with_safeguards,
)


def test_01_runner_successful_execution(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    calls: list[list[str]] = []

    def ok_exec(cmd: list[str], timeout: float) -> int:
        calls.append(cmd)
        return EXIT_OK

    res = run_with_safeguards(lock_path=lock, executor=ok_exec, retry_delay_seconds=0)
    assert res["ok"] is True
    assert res["exit_code"] == EXIT_OK
    assert res["attempts"] == 1
    assert len(calls) == 1
    assert not lock.exists()


def test_02_runner_propagates_failed_exit_code(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    res = run_with_safeguards(
        lock_path=lock,
        executor=lambda cmd, t: EXIT_DQ_FAILED,
        max_retries=2,
        retry_delay_seconds=0,
    )
    assert res["ok"] is False
    assert res["exit_code"] == EXIT_DQ_FAILED
    assert not lock.exists()


def test_03_lock_prevents_concurrent_runs(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    with pipeline_lock(lock, stale_lock_seconds=60.0):
        res = run_with_safeguards(
            lock_path=lock,
            stale_lock_seconds=60.0,
            executor=lambda cmd, t: EXIT_OK,
        )
        assert res["ok"] is False
        assert res["exit_code"] == EXIT_LOCKED
        assert res["attempts"] == 0
    assert not lock.exists()


def test_04_stale_lock_recovery(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    lock.write_text('{"pid": 999999}', encoding="utf-8")
    old_ts = time.time() - 7200
    os.utime(lock, (old_ts, old_ts))

    res = run_with_safeguards(
        lock_path=lock,
        stale_lock_seconds=60.0,
        executor=lambda cmd, t: EXIT_OK,
        retry_delay_seconds=0,
    )
    assert res["ok"] is True
    assert res["attempts"] == 1
    assert not lock.exists()


def test_05_retry_occurs_for_eligible_transient_failure(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    seq = iter([EXIT_TRANSIENT, EXIT_OK])
    res = run_with_safeguards(
        lock_path=lock,
        max_retries=2,
        retry_delay_seconds=0,
        executor=lambda cmd, t: next(seq),
    )
    assert res["ok"] is True
    assert res["attempts"] == 2
    assert res["exit_code"] == EXIT_OK


def test_06_permanent_dq_failure_is_not_retried(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    attempts = 0

    def fail_dq(cmd: list[str], t: float) -> int:
        nonlocal attempts
        attempts += 1
        return EXIT_DQ_FAILED

    res = run_with_safeguards(
        lock_path=lock,
        max_retries=3,
        retry_delay_seconds=0,
        executor=fail_dq,
    )
    assert res["ok"] is False
    assert res["exit_code"] == EXIT_DQ_FAILED
    assert attempts == 1


def test_07_timeout_handling(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"

    def slow_exec(cmd: list[str], t: float) -> int:
        raise subprocess.TimeoutExpired(cmd, t)

    res = run_with_safeguards(
        lock_path=lock,
        timeout_seconds=1.0,
        max_retries=1,
        retry_delay_seconds=0,
        executor=slow_exec,
    )
    assert res["ok"] is False
    assert res["exit_code"] == EXIT_TIMEOUT
    assert res["attempts"] == 2
    assert not lock.exists()


def test_08_company_argument_propagation(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    captured: list[str] = []

    def capture(cmd: list[str], t: float) -> int:
        captured.extend(cmd)
        return EXIT_OK

    res = run_with_safeguards(
        company="CUSTOM-CO",
        lock_path=lock,
        executor=capture,
        retry_delay_seconds=0,
    )
    assert res["ok"] is True
    assert "--company" in captured
    assert captured[captured.index("--company") + 1] == "CUSTOM-CO"


def test_09_skip_extract_argument_propagation(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    captured: list[str] = []

    def capture(cmd: list[str], t: float) -> int:
        captured.extend(cmd)
        return EXIT_OK

    res = run_with_safeguards(
        skip_extract=True,
        lock_path=lock,
        executor=capture,
        retry_delay_seconds=0,
    )
    assert res["ok"] is True
    assert "--skip-extract" in captured


def test_10_ci_tests_and_bad_args_need_no_credentials(tmp_path: pathlib.Path) -> None:
    lock = tmp_path / ".pipeline.lock"
    res = run_with_safeguards(
        mode="incremental",
        lock_path=lock,
        executor=lambda cmd, t: EXIT_OK,
    )
    assert res["ok"] is False
    assert res["exit_code"] == EXIT_BAD_ARGS
    assert res["attempts"] == 0
