"""Supervise a child process with an external wall-clock kill boundary.

POSIX execution can additionally apply per-process CPU and address-space
limits with setrlimit. Windows currently supports wall-clock process-tree
termination only; requests for hard CPU or memory ceilings are rejected.
This module does not enforce network egress, provider token accounting, or
filesystem isolation.
"""
from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence


class SupervisorError(ValueError):
    """Raised when a requested enforcement boundary cannot be applied."""


@dataclass
class RunResult:
    status: str
    exit_code: int | None
    timed_out: bool
    duration_seconds: float
    pid: int | None
    executable: str
    argv_sha256: str
    enforcement_backend: str
    applied_limits: list[str]
    unavailable_limits: list[str]
    termination: str
    stdout_sha256: str | None
    stderr_sha256: str | None


def minimal_environment(source: dict[str, str] | None = None) -> dict[str, str]:
    source = os.environ if source is None else source
    allowed = {
        "PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR",
        "HOME", "USERPROFILE", "PATHEXT", "COMSPEC", "LANG", "LC_ALL",
    }
    return {key: value for key, value in source.items() if key.upper() in allowed}


def _posix_limit_preexec(cpu_seconds: int | None, memory_mb: int | None):
    def apply() -> None:
        import resource
        if cpu_seconds is not None:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
        if memory_mb is not None:
            memory_bytes = memory_mb * 1024 * 1024
            if hasattr(resource, "RLIMIT_AS"):
                resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
            else:
                os._exit(125)
    return apply


def _terminate_process_tree(process: subprocess.Popen, grace_seconds: float) -> str:
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=max(2.0, grace_seconds + 1.0),
            )
            process.wait(timeout=max(1.0, grace_seconds + 1.0))
            return "TASKKILL_TREE"
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
            process.wait()
            return "PROCESS_ONLY_FALLBACK"
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return "ALREADY_EXITED"
    try:
        process.wait(timeout=grace_seconds)
        return "SIGTERM_PROCESS_GROUP"
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()
        return "SIGKILL_PROCESS_GROUP"


def run_command(
    argv: Sequence[str],
    *,
    max_wall_seconds: float,
    max_cpu_seconds: int | None = None,
    max_memory_mb: int | None = None,
    grace_seconds: float = 1.0,
    cwd: str | Path | None = None,
    inherit_environment: bool = False,
    capture_output: bool = False,
) -> tuple[RunResult, subprocess.CompletedProcess | None]:
    if not argv or not argv[0]:
        raise SupervisorError("a non-empty command is required")
    if max_wall_seconds <= 0 or grace_seconds < 0:
        raise SupervisorError("wall limit must be positive and grace period non-negative")
    if max_cpu_seconds is not None and max_cpu_seconds < 1:
        raise SupervisorError("CPU limit must be at least one second")
    if max_memory_mb is not None and max_memory_mb < 16:
        raise SupervisorError("memory limit must be at least 16 MiB")
    if os.name == "nt" and (max_cpu_seconds is not None or max_memory_mb is not None):
        raise SupervisorError(
            "Windows hard CPU/memory Job Object enforcement is not implemented; request wall-clock only or use a supported Linux supervisor"
        )

    command = [str(part) for part in argv]
    argv_digest = hashlib.sha256(json.dumps(command, separators=(",", ":")).encode()).hexdigest()
    env = dict(os.environ) if inherit_environment else minimal_environment()
    applied = ["WALL_CLOCK_PROCESS_TREE"]
    unavailable: list[str] = []
    if os.name == "nt":
        backend = "windows_taskkill_process_tree"
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        preexec_fn = None
    else:
        backend = "posix_process_group_setrlimit"
        creationflags = 0
        preexec_fn = _posix_limit_preexec(max_cpu_seconds, max_memory_mb)
        if max_cpu_seconds is not None:
            applied.append("RLIMIT_CPU")
        else:
            unavailable.append("CPU_LIMIT_NOT_REQUESTED")
        if max_memory_mb is not None:
            applied.append("RLIMIT_AS")
        else:
            unavailable.append("MEMORY_LIMIT_NOT_REQUESTED")

    start = time.monotonic()
    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd is not None else None,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE if capture_output else None,
            stderr=subprocess.PIPE if capture_output else None,
            start_new_session=(os.name != "nt"),
            creationflags=creationflags,
            preexec_fn=preexec_fn,
        )
    except OSError as exc:
        raise SupervisorError(f"cannot start command: {exc}") from exc

    timed_out = False
    termination = "NORMAL_EXIT"
    completed: subprocess.CompletedProcess | None = None
    try:
        if capture_output:
            try:
                stdout, stderr = process.communicate(timeout=max_wall_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                termination = _terminate_process_tree(process, grace_seconds)
                stdout, stderr = process.communicate()
            completed = subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
        else:
            try:
                process.wait(timeout=max_wall_seconds)
            except subprocess.TimeoutExpired:
                timed_out = True
                termination = _terminate_process_tree(process, grace_seconds)
    except KeyboardInterrupt:
        termination = _terminate_process_tree(process, grace_seconds)
        raise

    duration = time.monotonic() - start
    exit_code = 124 if timed_out else process.returncode
    stdout_sha256 = hashlib.sha256(completed.stdout or b"").hexdigest() if completed is not None else None
    stderr_sha256 = hashlib.sha256(completed.stderr or b"").hexdigest() if completed is not None else None
    result = RunResult(
        status="TIMED_OUT" if timed_out else ("SUCCEEDED" if exit_code == 0 else "FAILED"),
        exit_code=exit_code,
        timed_out=timed_out,
        duration_seconds=round(duration, 6),
        pid=process.pid,
        executable=Path(command[0]).name,
        argv_sha256=argv_digest,
        enforcement_backend=backend,
        applied_limits=applied,
        unavailable_limits=unavailable,
        termination=termination,
        stdout_sha256=stdout_sha256,
        stderr_sha256=stderr_sha256,
    )
    return result, completed


def write_report(path: str | Path, result: RunResult) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(asdict(result), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, target)
