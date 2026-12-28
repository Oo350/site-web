from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(slots=True)
class Issue:
    source: str
    message: str
    severity: str = "warning"


@dataclass(slots=True)
class CPUSnapshot:
    name: str = "Non identifié"
    manufacturer: str = ""
    cores: int = 0
    logical_cores: int = 0
    usage_percent: float = 0.0
    frequency_mhz: float | None = None
    temperature_celsius: float | None = None


@dataclass(slots=True)
class GPUSnapshot:
    name: str = "Non identifié"
    vendor: str = ""
    usage_percent: float | None = None
    memory_used_mb: float | None = None
    memory_total_mb: float | None = None
    temperature_celsius: float | None = None
    driver_version: str = ""


@dataclass(slots=True)
class MemorySnapshot:
    total_bytes: int = 0
    used_bytes: int = 0
    available_bytes: int = 0
    percent: float = 0.0


@dataclass(slots=True)
class DiskSnapshot:
    device: str = ""
    mountpoint: str = ""
    filesystem: str = ""
    total_bytes: int = 0
    used_bytes: int = 0
    free_bytes: int = 0


@dataclass(slots=True)
class DiskDeviceSnapshot:
    model: str = ""
    interface_type: str = ""
    size_bytes: int | None = None
    serial_number: str = ""
    status: str = ""


@dataclass(slots=True)
class MotherboardSnapshot:
    manufacturer: str = ""
    product: str = ""
    version: str = ""
    serial_number: str = ""


@dataclass(slots=True)
class DriverSnapshot:
    name: str = ""
    provider: str = ""
    version: str = ""
    path: str = ""
    state: str = ""
    start_mode: str = ""


@dataclass(slots=True)
class TemperatureSnapshot:
    name: str = ""
    value_celsius: float = 0.0
    source: str = ""


@dataclass(slots=True)
class HardwareSnapshot:
    generated_at: datetime = field(default_factory=utcnow)
    cpu: CPUSnapshot = field(default_factory=CPUSnapshot)
    gpus: list[GPUSnapshot] = field(default_factory=list)
    memory: MemorySnapshot = field(default_factory=MemorySnapshot)
    disks: list[DiskSnapshot] = field(default_factory=list)
    physical_disks: list[DiskDeviceSnapshot] = field(default_factory=list)
    motherboard: MotherboardSnapshot | None = None
    drivers: list[DriverSnapshot] = field(default_factory=list)
    temperatures: list[TemperatureSnapshot] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


@dataclass(slots=True)
class ProcessSnapshot:
    pid: int = 0
    name: str = ""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_bytes: int = 0
    status: str = ""
    create_time: float | None = None


@dataclass(slots=True)
class WindowsEventSnapshot:
    event_id: int | None = None
    log_name: str = ""
    source: str = ""
    level: str = ""
    message: str = ""
    time_generated: datetime | None = None


@dataclass(slots=True)
class DriverRiskSnapshot:
    driver_name: str = ""
    severity: str = "warning"
    reason: str = ""
    event_ids: list[int] = field(default_factory=list)


@dataclass(slots=True)
class DiagnosticsSnapshot:
    generated_at: datetime = field(default_factory=utcnow)
    events: list[WindowsEventSnapshot] = field(default_factory=list)
    driver_risks: list[DriverRiskSnapshot] = field(default_factory=list)
    processes: list[ProcessSnapshot] = field(default_factory=list)
    memory_processes: list[ProcessSnapshot] = field(default_factory=list)
    error_count: int = 0
    warning_count: int = 0
    issues: list[Issue] = field(default_factory=list)


@dataclass(slots=True)
class BottleneckSnapshot:
    component: str = ""
    severity: str = "warning"
    message: str = ""
    value_percent: float | None = None


@dataclass(slots=True)
class OptimizationSnapshot:
    title: str = ""
    description: str = ""
    action: str = ""
    reversible: bool = True
    requires_admin: bool = False


@dataclass(slots=True)
class PerformanceSnapshot:
    generated_at: datetime = field(default_factory=utcnow)
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    gpu_percent: float | None = None
    disk_read_bytes_per_sec: float | None = None
    disk_write_bytes_per_sec: float | None = None
    bottlenecks: list[BottleneckSnapshot] = field(default_factory=list)
    recommendations: list[OptimizationSnapshot] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


@dataclass(slots=True)
class MonitorSnapshot:
    generated_at: datetime = field(default_factory=utcnow)
    hardware: HardwareSnapshot = field(default_factory=HardwareSnapshot)
    diagnostics: DiagnosticsSnapshot = field(default_factory=DiagnosticsSnapshot)
    performance: PerformanceSnapshot = field(default_factory=PerformanceSnapshot)
