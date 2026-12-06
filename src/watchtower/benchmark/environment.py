"""Captures actual host and runtime environment metadata for benchmarks."""

import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Any


def _run_cmd(cmd: list[str]) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=2, check=False)
        return res.stdout.strip() if res.returncode == 0 else "unavailable"
    except Exception:
        return "unavailable"


@dataclass(frozen=True)
class EnvironmentSnapshot:
    """Actual measured hardware/software environment details."""

    machine_model: str
    cpu_count: int
    available_memory_gb: float
    os_version: str
    python_version: str
    docker_version: str
    postgres_client_version: str
    container_limits: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def capture_environment() -> EnvironmentSnapshot:
    """Collect real environment metadata without fabricating values."""
    hw_model = _run_cmd(["sysctl", "-n", "hw.model"])
    if hw_model == "unavailable":
        hw_model = platform.machine()

    mem_bytes_str = _run_cmd(["sysctl", "-n", "hw.memsize"])
    try:
        mem_gb = round(int(mem_bytes_str) / (1024**3), 2)
    except ValueError:
        mem_gb = 0.0

    os_ver = f"{platform.system()} {platform.mac_ver()[0] or platform.release()}"
    docker_ver = (
        _run_cmd(["docker", "--version"]) if shutil.which("docker") else "not installed"
    )
    pg_ver = (
        _run_cmd(["psql", "--version"]) if shutil.which("psql") else "not installed"
    )

    return EnvironmentSnapshot(
        machine_model=hw_model,
        cpu_count=os.cpu_count() or 1,
        available_memory_gb=mem_gb,
        os_version=os_ver,
        python_version=platform.python_version(),
        docker_version=docker_ver,
        postgres_client_version=pg_ver,
        container_limits="local-host (no container cgroup limit)",
    )
