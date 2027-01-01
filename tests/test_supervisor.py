import json
import os
import sys
from pathlib import Path

import pytest

from zerg_governor.supervisor import SupervisorError, minimal_environment, run_command, write_report


def test_successful_command_and_report(tmp_path: Path):
    result, _ = run_command([sys.executable, "-c", "print('ok')"], max_wall_seconds=5)
    assert result.status == "SUCCEEDED"
    report = tmp_path / "run.json"
    write_report(report, result)
    assert json.loads(report.read_text())["status"] == "SUCCEEDED"


def test_preserves_child_failure_exit_code():
    result, _ = run_command([sys.executable, "-c", "raise SystemExit(7)"], max_wall_seconds=5)
    assert result.status == "FAILED"
    assert result.exit_code == 7


def test_wall_timeout_terminates_process_group():
    result, _ = run_command(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        max_wall_seconds=0.2,
        grace_seconds=0.1,
    )
    assert result.timed_out is True
    assert result.exit_code == 124
    if os.name == "nt":
        assert result.termination == "TASKKILL_TREE"
    else:
        assert result.termination in {"SIGTERM_PROCESS_GROUP", "SIGKILL_PROCESS_GROUP"}


def test_environment_allowlist_drops_secrets():
    env = minimal_environment({"PATH": "/bin", "OPENAI_API_KEY": "secret", "HOME": "/home/test"})
    assert env == {"PATH": "/bin", "HOME": "/home/test"}


def test_rejects_empty_command():
    with pytest.raises(SupervisorError, match="command"):
        run_command([], max_wall_seconds=1)


def test_rejects_unsupported_windows_hard_limits(monkeypatch):
    import zerg_governor.supervisor as supervisor
    monkeypatch.setattr(supervisor.os, "name", "nt")
    with pytest.raises(SupervisorError, match="Windows hard CPU/memory"):
        run_command([sys.executable, "-c", "pass"], max_wall_seconds=1, max_memory_mb=256)


def test_child_does_not_receive_api_key_environment():
    result, completed = run_command(
        [sys.executable, "-c", "import os; print(os.getenv('OPENAI_API_KEY', ''))"],
        max_wall_seconds=5,
        capture_output=True,
    )
    assert result.status == "SUCCEEDED"
    assert completed is not None
    assert completed.stdout.strip() == b""


@pytest.mark.skipif(os.name == "nt", reason="POSIX RLIMIT_CPU is not available on Windows")
def test_cpu_limit_is_applied_and_terminates_runaway_process():
    result, _ = run_command(
        [sys.executable, "-c", "while True: pass"],
        max_wall_seconds=5,
        max_cpu_seconds=1,
        grace_seconds=0.1,
    )
    assert "RLIMIT_CPU" in result.applied_limits
    assert result.exit_code != 0
    assert result.timed_out is False


def test_capture_output_records_stdout_and_stderr_sha256():
    import hashlib
    result, completed = run_command(
        [sys.executable, "-c", "import sys; print('stdout'); print('stderr', file=sys.stderr)"],
        max_wall_seconds=5,
        capture_output=True,
    )
    assert completed is not None
    assert result.stdout_sha256 == hashlib.sha256(completed.stdout).hexdigest()
    assert result.stderr_sha256 == hashlib.sha256(completed.stderr).hexdigest()



def test_capture_output_is_bounded_per_stream():
    result, completed = run_command(
        [
            sys.executable,
            "-c",
            "import sys; sys.stdout.write('x' * 200000); sys.stderr.write('y' * 200000)",
        ],
        max_wall_seconds=5,
        capture_output=True,
        max_output_bytes=128,
    )
    assert completed is not None
    assert len(completed.stdout) == 128
    assert len(completed.stderr) == 128
    assert result.stdout_truncated is True
    assert result.stderr_truncated is True


def test_rejects_invalid_output_capture_limit():
    with pytest.raises(SupervisorError, match="max output bytes"):
        run_command(
            [sys.executable, "-c", "pass"],
            max_wall_seconds=5,
            capture_output=True,
            max_output_bytes=0,
        )
