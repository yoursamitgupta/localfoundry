"""Cross-platform hardware & runtime profiler for Linux NUCs and macOS."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class HardwareProfile:
    hostname: str
    os_name: str
    arch: str
    cpu_model: str
    physical_cores: int
    logical_cores: int
    isa_flags: list[str]
    total_ram_gb: float
    available_ram_gb: float
    accelerator: str          # "apple_metal" | "nvidia_cuda" | "intel_igpu" | "amd_gpu" | "cpu_only"
    accelerator_detail: str
    disk_free_gb: float
    runtimes: dict[str, bool] = field(default_factory=dict)
    sibling_oss: dict[str, str] = field(default_factory=dict)
    tier: str = "edge_cpu"    # "edge_cpu" | "mid_cpu" | "unified_gpu" | "discrete_gpu"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _run_cmd(args: list[str], timeout: float = 4.0) -> str:
    try:
        proc = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        return proc.stdout.strip() if proc.returncode == 0 else ""
    except Exception:  # noqa: BLE001
        return ""


def _detect_macos_hw() -> tuple[str, int, int, list[str], float, float, str, str]:
    cpu = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor() or "Apple Silicon"
    phys = int(_run_cmd(["sysctl", "-n", "hw.physicalcpu"]) or os.cpu_count() or 1)
    logical = int(_run_cmd(["sysctl", "-n", "hw.logicalcpu"]) or os.cpu_count() or 1)
    mem_bytes = int(_run_cmd(["sysctl", "-n", "hw.memsize"]) or 0)
    total_gb = round(mem_bytes / (1024**3), 1)
    # Approximate available memory conservatively on macOS unified memory (~75% usable for Metal)
    avail_gb = round(total_gb * 0.75, 1)

    arch = platform.machine().lower()
    if arch in {"arm64", "aarch64"}:
        isa = ["NEON", "AMX", "Metal"]
        accel = "apple_metal"
        detail = f"{cpu} Unified Memory ({total_gb} GB)"
    else:
        feat = _run_cmd(["sysctl", "-n", "machdep.cpu.features", "machdep.cpu.leaf7_features"]).upper()
        isa = [f for f in ("AVX2", "AVX512", "FMA", "SSE4_2") if f in feat]
        accel = "cpu_only"
        detail = "x86_64 CPU"
    return cpu, phys, logical, isa, total_gb, avail_gb, accel, detail


def _detect_linux_hw() -> tuple[str, int, int, list[str], float, float, str, str]:
    cpu_model = platform.processor() or "Linux CPU"
    isa: list[str] = []
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        text = cpuinfo.read_text(encoding="utf-8", errors="ignore")
        for line in text.splitlines():
            if line.lower().startswith("model name") and ":" in line:
                cpu_model = line.split(":", 1)[1].strip()
                break
        for line in text.splitlines():
            if line.lower().startswith("flags") and ":" in line:
                flags_set = set(line.split(":", 1)[1].lower().split())
                for flag, label in [
                    ("avx512f", "AVX-512"),
                    ("avx2", "AVX2"),
                    ("fma", "FMA"),
                    ("f16c", "F16C"),
                    ("vnni", "VNNI"),
                    ("avx_vnni", "AVX-VNNI"),
                ]:
                    if flag in flags_set:
                        isa.append(label)
                break

    logical = os.cpu_count() or 1
    nproc_phys = _run_cmd(["bash", "-c", "lscpu -p=CORE | grep -v '^#' | sort -u | wc -l"])
    phys = int(nproc_phys) if nproc_phys.isdigit() and int(nproc_phys) > 0 else max(1, logical // 2)

    total_gb = 0.0
    avail_gb = 0.0
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        for line in meminfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("MemTotal:"):
                total_gb = round(int(line.split()[1]) / (1024**2), 1)
            elif line.startswith("MemAvailable:"):
                avail_gb = round(int(line.split()[1]) / (1024**2), 1)

    accel = "cpu_only"
    detail = "CPU only"
    if shutil.which("nvidia-smi"):
        nv = _run_cmd(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])
        if nv:
            accel = "nvidia_cuda"
            detail = nv.splitlines()[0]
    else:
        lspci = _run_cmd(["lspci"]).lower()
        if "intel" in lspci and ("graphics" in lspci or "iris" in lspci or "uhd" in lspci or "arc" in lspci):
            accel = "intel_igpu"
            detail = "Intel Integrated Graphics (Vulkan / OpenVINO capable)"
        elif "amd" in lspci and "radeon" in lspci:
            accel = "amd_gpu"
            detail = "AMD GPU (Vulkan / ROCm capable)"

    return cpu_model, phys, logical, isa, total_gb, avail_gb, accel, detail


def _classify_tier(accel: str, total_ram_gb: float, phys_cores: int) -> str:
    if accel == "nvidia_cuda":
        return "discrete_gpu"
    if accel == "apple_metal" and total_ram_gb >= 16:
        return "unified_gpu"
    if total_ram_gb >= 16 and phys_cores >= 4:
        return "mid_cpu"
    return "edge_cpu"


def detect_sibling_oss(workspace_dir: Path) -> dict[str, str]:
    """Locate Amit's sibling OSS repos so edge-llm-forge can integrate & send feedback."""
    candidates = {
        "context-slim": workspace_dir / "context-slim" / "bin" / "context-slim.js",
        "tokenmeter": workspace_dir / "tokenmeter" / "bin" / "tokenmeter.js",
        "llm-smart-route": workspace_dir / "llm-smart-route" / "package.json",
        "ai-eval-gate": workspace_dir / "ai-eval-gate" / "src" / "ai_eval_gate" / "cli.py",
        "local-content-engine": workspace_dir / "local-content-engine" / "pyproject.toml",
    }
    found: dict[str, str] = {}
    for name, marker in candidates.items():
        if marker.is_file():
            found[name] = str(marker.parent if name in {"llm-smart-route", "local-content-engine"} else marker)
    return found


def probe_system(workspace_dir: Path | None = None) -> HardwareProfile:
    """Inspect current machine hardware, installed runtimes, and sibling OSS tools."""
    sys_name = platform.system()
    if sys_name == "Darwin":
        cpu, phys, logical, isa, total_gb, avail_gb, accel, detail = _detect_macos_hw()
    else:
        cpu, phys, logical, isa, total_gb, avail_gb, accel, detail = _detect_linux_hw()

    disk_stat = shutil.disk_usage(Path.home())
    disk_free_gb = round(disk_stat.free / (1024**3), 1)

    runtimes = {
        tool: bool(shutil.which(tool))
        for tool in ("ollama", "llama-server", "python3", "node", "docker", "tailscale")
    }

    ws = workspace_dir or Path.cwd().parent
    siblings = detect_sibling_oss(ws)

    return HardwareProfile(
        hostname=platform.node(),
        os_name=f"{sys_name} {platform.release()}",
        arch=platform.machine(),
        cpu_model=cpu,
        physical_cores=phys,
        logical_cores=logical,
        isa_flags=isa,
        total_ram_gb=total_gb,
        available_ram_gb=avail_gb,
        accelerator=accel,
        accelerator_detail=detail,
        disk_free_gb=disk_free_gb,
        runtimes=runtimes,
        sibling_oss=siblings,
        tier=_classify_tier(accel, total_gb, phys),
    )
