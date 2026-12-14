"""CPU detection and RandomX thread recommendation (stdlib only, cross-platform).

RandomX (the Monero proof of work) is bound by L3 cache: each mining thread
needs a 2 MiB scratchpad that lives in L3, so the useful thread count is
min(physical cores, L3 MiB / 2). Hyperthreads do not help.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
from dataclasses import dataclass, field, asdict

CACHE_PER_THREAD_MB = 2.0


@dataclass
class CpuInfo:
    model: str = "unknown"
    physical_cores: int = 0
    logical_cores: int = 0
    l3_bytes: int = 0
    numa_nodes: int = 0
    flags: list = field(default_factory=list)
    hugepages_total: int = 0
    hugepages_free: int = 0
    is_virtual: bool = False
    os_name: str = ""
    arch: str = ""
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["l3_mb"] = round(self.l3_bytes / (1024 * 1024), 1) if self.l3_bytes else 0
        return d


def _read(path: str, default: str = "") -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return default


def _cpuinfo_core_count(text: str) -> int:
    """The "cpu cores" field, or 0 when /proc/cpuinfo does not carry it.

    Containers and some virtual machines ship a cpuinfo without that line, so
    the field is looked up by name instead of by splitting the file.
    """
    for line in text.splitlines():
        if line.split(":", 1)[0].strip() == "cpu cores" and ":" in line:
            try:
                return int(line.split(":", 1)[1].strip())
            except ValueError:
                return 0
    return 0


def _detect_linux(info: CpuInfo) -> None:
    text = _read("/proc/cpuinfo")
    blocks = [b for b in text.split("\n\n") if b.strip()]
    flags = set()
    model = ""
    cores = set()
    phys_ids = set()
    for block in blocks:
        fields = {}
        for line in block.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fields[k.strip()] = v.strip()
        model = model or fields.get("model name", "")
        if fields.get("flags"):
            flags.update(fields["flags"].split())
        if fields.get("core id") is not None:
            cores.add((fields.get("physical id", "0"), fields["core id"]))
        if fields.get("physical id") is not None:
            phys_ids.add(fields["physical id"])
    info.model = model or info.model
    info.flags = sorted(f for f in ("aes", "avx2", "avx512f", "sha_ni", "vmx", "svm") if f in flags)
    info.is_virtual = "hypervisor" in flags
    info.logical_cores = os.cpu_count() or len(blocks) or 1
    info.physical_cores = len(cores) or _cpuinfo_core_count(text) or info.logical_cores

    # L3: sysfs reports one entry per cache instance; shared_cpu_list lets us dedupe.
    seen = {}
    base = "/sys/devices/system/cpu"
    try:
        for cpu in os.listdir(base):
            if not re.fullmatch(r"cpu\d+", cpu):
                continue
            idx = os.path.join(base, cpu, "cache", "index3")
            size = _read(os.path.join(idx, "size")).strip()
            shared = _read(os.path.join(idx, "shared_cpu_list")).strip()
            if size and shared and shared not in seen:
                seen[shared] = size
    except OSError:
        pass
    total = 0
    for size in seen.values():
        m = re.match(r"(\d+)([KMG]?)", size.upper())
        if not m:
            continue
        n = int(m.group(1))
        unit = m.group(2)
        total += n * {"": 1, "K": 1024, "M": 1024 ** 2, "G": 1024 ** 3}[unit]
    info.l3_bytes = total
    if not total:
        info.notes.append("l3_unknown")

    nodes = 0
    try:
        nodes = len([n for n in os.listdir("/sys/devices/system/node") if n.startswith("node")])
    except OSError:
        pass
    info.numa_nodes = nodes or 1

    meminfo = _read("/proc/meminfo")
    for line in meminfo.splitlines():
        if line.startswith("HugePages_Total:"):
            info.hugepages_total = int(line.split()[1])
        elif line.startswith("HugePages_Free:"):
            info.hugepages_free = int(line.split()[1])
    if info.hugepages_total == 0:
        info.notes.append("no_hugepages_configured")


def _run(cmd: list, timeout: int = 12) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=timeout,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return (out.stdout or b"").decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return ""


def _detect_windows(info: CpuInfo) -> None:
    info.logical_cores = os.cpu_count() or 1
    ps = shutil.which("powershell") or shutil.which("pwsh")
    data = None
    if ps:
        script = ("Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,"
                  "NumberOfLogicalProcessors,L3CacheSize,VirtualizationFirmwareEnabled | ConvertTo-Json -Compress")
        raw = _run([ps, "-NoProfile", "-NonInteractive", "-Command", script])
        try:
            parsed = json.loads(raw.strip() or "null")
            data = parsed if isinstance(parsed, list) else [parsed]
        except (ValueError, TypeError):
            data = None
    if data is None:
        raw = _run(["wmic", "cpu", "get", "Name,NumberOfCores,NumberOfLogicalProcessors,L3CacheSize", "/format:list"])
        rows = []
        cur = {}
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                if cur:
                    rows.append(cur)
                    cur = {}
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                cur[k] = v
        if cur:
            rows.append(cur)
        data = [{"Name": r.get("Name", ""),
                 "NumberOfCores": int(r.get("NumberOfCores") or 0),
                 "NumberOfLogicalProcessors": int(r.get("NumberOfLogicalProcessors") or 0),
                 "L3CacheSize": int(r.get("L3CacheSize") or 0)} for r in rows]
    phys = 0
    l3 = 0
    model = ""
    for row in data or []:
        phys += int(row.get("NumberOfCores") or 0)
        l3 += int(row.get("L3CacheSize") or 0) * 1024
        model = model or (row.get("Name") or "")
    info.model = (model or "").strip() or info.model
    info.physical_cores = phys or info.logical_cores
    info.l3_bytes = l3
    info.numa_nodes = 1
    if not l3:
        info.notes.append("l3_unknown")


def _detect_macos(info: CpuInfo) -> None:
    def sysctl(key: str) -> str:
        return _run(["sysctl", "-n", key]).strip()

    info.model = sysctl("machdep.cpu.brand_string") or platform.processor() or "Apple Silicon"
    info.logical_cores = int(re.sub(r"\D", "", sysctl("hw.logicalcpu") or "0") or (os.cpu_count() or 1))
    info.physical_cores = int(re.sub(r"\D", "", sysctl("hw.physicalcpu") or "0") or info.logical_cores)
    l3 = re.sub(r"\D", "", sysctl("hw.l3cachesize") or "0")
    info.l3_bytes = int(l3) if l3 else 0
    if not info.l3_bytes:
        # Apple Silicon has no shared L3 exposed; the cluster L2 is the real limit.
        perf_l2 = re.sub(r"\D", "", sysctl("hw.perflevel0.l2cachesize") or "0")
        perf_cores = re.sub(r"\D", "", sysctl("hw.perflevel0.physicalcpu") or "0")
        if perf_l2 and perf_cores and int(perf_cores) > 0:
            info.l3_bytes = int(perf_l2)
            info.notes.append("apple_cluster_l2")
        else:
            info.notes.append("l3_unknown")
    info.numa_nodes = 1


def detect() -> CpuInfo:
    info = CpuInfo(os_name=platform.system(), arch=platform.machine())
    system = platform.system()
    if system == "Linux":
        _detect_linux(info)
    elif system == "Windows":
        _detect_windows(info)
    elif system == "Darwin":
        _detect_macos(info)
    else:
        info.logical_cores = os.cpu_count() or 1
        info.physical_cores = info.logical_cores
        info.notes.append("l3_unknown")
    if not info.physical_cores:
        info.physical_cores = info.logical_cores or 1
    if not info.logical_cores:
        info.logical_cores = info.physical_cores
    return info


def recommend_threads(cpu: CpuInfo, cache_per_thread_mb: float = CACHE_PER_THREAD_MB) -> dict:
    """Threads = min(physical cores, L3 MiB / 2 MiB), never below 1."""
    phys = max(1, cpu.physical_cores or cpu.logical_cores or 1)
    l3_mb = cpu.l3_bytes / (1024 * 1024) if cpu.l3_bytes else 0.0
    if l3_mb > 0:
        by_cache = max(1, int(l3_mb // cache_per_thread_mb))
        threads = max(1, min(phys, by_cache))
        bound = "cache" if by_cache < phys else "cores"
    else:
        by_cache = 0
        threads = max(1, min(phys, 16))
        bound = "cores_unknown_cache"
    # Heat and responsiveness: on a machine with 4 or more cores, leave one for
    # the system instead of pinning every core at 100%.
    reserved = 0
    if phys >= 4 and threads == phys:
        reserved = 1
        threads = phys - 1
    return {
        "threads": threads,
        "cache_mb": round(l3_mb, 1),
        "cache_per_thread_mb": cache_per_thread_mb,
        "cache_limit": by_cache,
        "physical_cores": phys,
        "logical_cores": cpu.logical_cores,
        "bound_by": bound,
        "reserved_cores": reserved,
        "text": {
            "en": _explain_en(threads, phys, l3_mb, by_cache, bound, reserved),
            "ar": _explain_ar(threads, phys, l3_mb, by_cache, bound, reserved),
        },
    }


def _explain_en(threads, phys, l3_mb, by_cache, bound, reserved=0) -> str:
    if bound == "cache":
        return ("%d physical cores, %.1f MiB L3. RandomX needs a 2 MiB scratchpad per thread in L3, "
                "so L3 allows %d threads; using %d." % (phys, l3_mb, by_cache, threads))
    if bound == "cores":
        extra = " One core is left free for the system and to keep temperatures down." if reserved else ""
        return ("%d physical cores, %.1f MiB L3 (room for %d threads). Cores are the limit here, "
                "so using %d.%s" % (phys, l3_mb, by_cache, threads, extra))
    return ("L3 cache size could not be read. Using %d threads (one per physical core, up to 16); "
            "check the hashrate at a lower count if it looks low." % threads)


def _explain_ar(threads, phys, l3_mb, by_cache, bound, reserved=0) -> str:
    if bound == "cache":
        return ("%d أنوية فيزيائية و%.1f ميجا كاش L3. خوارزمية RandomX محتاجة 2 ميجا كاش لكل ثريد، "
                "فالكاش يسمح بـ %d ثريد؛ هنستخدم %d." % (phys, l3_mb, by_cache, threads))
    if bound == "cores":
        extra = " سايبين نواة فاضية للنظام وللحرارة." if reserved else ""
        return ("%d أنوية فيزيائية و%.1f ميجا كاش L3 (تكفي %d ثريد). الأنوية هي الحد هنا، "
                "فالاستخدام %d ثريد.%s" % (phys, l3_mb, by_cache, threads, extra))
    return ("مقدرتش أقرأ حجم كاش L3. هنستخدم %d ثريد (ثريد لكل نواة فيزيائية بحد أقصى 16)؛ "
            "لو الهاشريت واطي جرّب تقلله." % threads)


if __name__ == "__main__":
    c = detect()
    print(json.dumps(c.to_dict(), ensure_ascii=False, indent=2))
    print(json.dumps(recommend_threads(c), ensure_ascii=False, indent=2))
