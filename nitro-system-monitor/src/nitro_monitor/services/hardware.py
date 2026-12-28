from __future__ import annotations

import importlib
import platform
from typing import Any

import psutil

from ..models import (
    CPUSnapshot,
    DiskDeviceSnapshot,
    DiskSnapshot,
    DriverSnapshot,
    GPUSnapshot,
    HardwareSnapshot,
    Issue,
    MemorySnapshot,
    MotherboardSnapshot,
    TemperatureSnapshot,
    utcnow,
)
from ..system import is_windows


def _text(value: Any) -> str:
    return "" if value is None else str(value)


class HardwareService:
    """Collecte le matériel sans masquer les capacités indisponibles."""

    def __init__(self, wmi_connection: Any | None = None, gputil: Any | None = None) -> None:
        self._wmi_connection = wmi_connection
        self._gputil = gputil
        self._wmi_namespaces: dict[str, Any] = {}
        self._issues: list[Issue] = []
        self._wmi_failure_reported = False
        self._gputil_failure_reported = False

    def _record_issue(self, source: str, message: str, severity: str = "warning") -> None:
        issue = Issue(source=source, message=message, severity=severity)
        if issue not in self._issues:
            self._issues.append(issue)

    def _can_use_wmi(self) -> bool:
        return self._wmi_connection is not None or is_windows()

    def _get_wmi(self, namespace: str = "root/cimv2") -> Any:
        if self._wmi_connection is not None:
            return self._wmi_connection
        if not is_windows():
            raise RuntimeError("WMI n'est disponible que sous Windows")
        if namespace in self._wmi_namespaces:
            return self._wmi_namespaces[namespace]
        try:
            module = importlib.import_module("wmi")
            connection = module.WMI(namespace=namespace)
        except Exception as exc:
            if not self._wmi_failure_reported:
                self._record_issue("WMI", f"Connexion WMI indisponible : {exc}")
                self._wmi_failure_reported = True
            raise
        self._wmi_namespaces[namespace] = connection
        return connection

    def _get_gputil(self) -> Any | None:
        if self._gputil is not None:
            return self._gputil
        if not is_windows():
            return None
        try:
            return importlib.import_module("GPUtil")
        except Exception as exc:
            if not self._gputil_failure_reported:
                self._record_issue("GPUtil", f"Informations GPU supplémentaires indisponibles : {exc}")
                self._gputil_failure_reported = True
            return None

    def _collect_cpu(self) -> CPUSnapshot:
        cpu = CPUSnapshot(
            name=platform.processor() or platform.machine() or "Non identifié",
            cores=psutil.cpu_count(logical=False) or 0,
            logical_cores=psutil.cpu_count(logical=True) or 0,
        )
        try:
            cpu.usage_percent = float(psutil.cpu_percent(interval=None))
        except Exception as exc:
            self._record_issue("CPU", f"Utilisation CPU indisponible : {exc}")
        try:
            frequency = psutil.cpu_freq()
            if frequency is not None:
                cpu.frequency_mhz = float(frequency.current)
        except Exception as exc:
            self._record_issue("CPU", f"Fréquence CPU indisponible : {exc}")

        if self._can_use_wmi():
            try:
                processors = self._get_wmi().Win32_Processor()
                if processors:
                    item = processors[0]
                    cpu.name = _text(getattr(item, "Name", None)) or cpu.name
                    cpu.manufacturer = _text(getattr(item, "Manufacturer", None))
                    cores = int(getattr(item, "NumberOfCores", 0) or 0)
                    logical = int(getattr(item, "NumberOfLogicalProcessors", 0) or 0)
                    if cores > 0:
                        cpu.cores = cores
                    if logical > 0:
                        cpu.logical_cores = logical
                    if cpu.frequency_mhz is None:
                        maximum = int(getattr(item, "MaxClockSpeed", 0) or 0)
                        if maximum > 0:
                            cpu.frequency_mhz = float(maximum)
            except Exception as exc:
                self._record_issue("CPU/WMI", f"Identification WMI du processeur impossible : {exc}")
        return cpu

    def _collect_memory(self) -> MemorySnapshot:
        try:
            memory = psutil.virtual_memory()
            return MemorySnapshot(
                total_bytes=int(memory.total),
                used_bytes=int(memory.used),
                available_bytes=int(memory.available),
                percent=float(memory.percent),
            )
        except Exception as exc:
            self._record_issue("Mémoire", f"Mesure de la mémoire impossible : {exc}")
            return MemorySnapshot()

    def _collect_gpus(self) -> list[GPUSnapshot]:
        gpus: list[GPUSnapshot] = []
        if self._can_use_wmi():
            try:
                controllers = self._get_wmi().Win32_VideoController()
                for item in controllers:
                    adapter_ram = getattr(item, "AdapterRAM", None)
                    total_mb = float(adapter_ram) / (1024**2) if adapter_ram else None
                    gpus.append(
                        GPUSnapshot(
                            name=_text(getattr(item, "Name", None)) or "GPU non identifié",
                            vendor=_text(getattr(item, "VideoProcessor", None)),
                            memory_total_mb=total_mb,
                            driver_version=_text(getattr(item, "DriverVersion", None)),
                        )
                    )
            except Exception as exc:
                self._record_issue("GPU/WMI", f"Identification WMI des cartes graphiques impossible : {exc}")

        gputil = self._get_gputil()
        if gputil is not None:
            try:
                devices = list(gputil.getGPUs())
            except Exception as exc:
                self._record_issue("GPU/GPUtil", f"Mesure GPUtil impossible : {exc}")
                devices = []
            for index, device in enumerate(devices):
                if index < len(gpus):
                    gpu = gpus[index]
                else:
                    gpu = GPUSnapshot(name=_text(getattr(device, "name", None)) or "GPU non identifié")
                    gpus.append(gpu)
                if not gpu.name or gpu.name == "Non identifié":
                    gpu.name = _text(getattr(device, "name", None)) or gpu.name
                load = getattr(device, "load", None)
                if load is not None:
                    gpu.usage_percent = max(0.0, min(100.0, float(load) * 100.0))
                memory_used = getattr(device, "memoryUsed", None)
                memory_total = getattr(device, "memoryTotal", None)
                if memory_used is not None:
                    gpu.memory_used_mb = float(memory_used)
                if memory_total is not None:
                    gpu.memory_total_mb = float(memory_total)
                temperature = getattr(device, "temperature", None)
                if temperature is not None and float(temperature) > 0:
                    gpu.temperature_celsius = float(temperature)
        return gpus

    def _collect_disks(self) -> tuple[list[DiskSnapshot], list[DiskDeviceSnapshot]]:
        disks: list[DiskSnapshot] = []
        for partition in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(partition.mountpoint)
            except (OSError, PermissionError) as exc:
                self._record_issue("Disques", f"Accès impossible à {partition.mountpoint} : {exc}")
                continue
            disks.append(
                DiskSnapshot(
                    device=partition.device,
                    mountpoint=partition.mountpoint,
                    filesystem=partition.fstype,
                    total_bytes=int(usage.total),
                    used_bytes=int(usage.used),
                    free_bytes=int(usage.free),
                )
            )
        if not disks:
            self._record_issue("Disques", "Aucun volume accessible n'a été détecté")

        physical_disks: list[DiskDeviceSnapshot] = []
        if self._can_use_wmi():
            try:
                drives = self._get_wmi().Win32_DiskDrive()
                for drive in drives:
                    size = getattr(drive, "Size", None)
                    physical_disks.append(
                        DiskDeviceSnapshot(
                            model=_text(getattr(drive, "Model", None)),
                            interface_type=_text(getattr(drive, "InterfaceType", None)),
                            size_bytes=int(size) if size is not None else None,
                            serial_number=_text(getattr(drive, "SerialNumber", None)),
                            status=_text(getattr(drive, "Status", None)),
                        )
                    )
            except Exception as exc:
                self._record_issue("Disques/WMI", f"Modèles de disques physiques indisponibles : {exc}")
        return disks, physical_disks

    def _collect_motherboard(self) -> MotherboardSnapshot | None:
        if not self._can_use_wmi():
            return None
        try:
            boards = self._get_wmi().Win32_BaseBoard()
            if not boards:
                return None
            board = boards[0]
            return MotherboardSnapshot(
                manufacturer=_text(getattr(board, "Manufacturer", None)),
                product=_text(getattr(board, "Product", None)),
                version=_text(getattr(board, "Version", None)),
                serial_number=_text(getattr(board, "SerialNumber", None)),
            )
        except Exception as exc:
            self._record_issue("Carte mère/WMI", f"Identification de la carte mère impossible : {exc}")
            return None

    def _collect_drivers(self) -> list[DriverSnapshot]:
        if not self._can_use_wmi():
            return []
        drivers: dict[str, DriverSnapshot] = {}
        try:
            system_drivers = self._get_wmi().Win32_SystemDriver()
            for item in system_drivers:
                name = _text(getattr(item, "Name", None))
                if not name:
                    continue
                drivers[name] = DriverSnapshot(
                    name=name,
                    path=_text(getattr(item, "PathName", None)),
                    state=_text(getattr(item, "State", None)),
                    start_mode=_text(getattr(item, "StartMode", None)),
                )
        except Exception as exc:
            self._record_issue("Pilotes/WMI", f"Pilotes système indisponibles : {exc}")
        try:
            signed_drivers = self._get_wmi().Win32_PnPSignedDriver()
            for item in signed_drivers:
                name = _text(getattr(item, "DeviceName", None))
                if not name:
                    continue
                driver = drivers.get(name)
                if driver is None:
                    driver = DriverSnapshot(name=name)
                    drivers[name] = driver
                driver.provider = _text(getattr(item, "DriverProvider", None)) or driver.provider
                driver.version = _text(getattr(item, "DriverVersion", None)) or driver.version
                driver.path = _text(getattr(item, "InfName", None)) or driver.path
        except Exception as exc:
            self._record_issue("Pilotes/WMI", f"Pilotes signés indisponibles : {exc}")
        return list(drivers.values())

    def _collect_temperatures(self, cpu: CPUSnapshot, gpus: list[GPUSnapshot]) -> list[TemperatureSnapshot]:
        temperatures: list[TemperatureSnapshot] = []
        sensor_reader = getattr(psutil, "sensors_temperatures", None)
        if sensor_reader is not None:
            try:
                groups = sensor_reader()
                for group, entries in groups.items():
                    for entry in entries:
                        current = getattr(entry, "current", None)
                        if current is None:
                            continue
                        label = _text(getattr(entry, "label", None))
                        name = f"{group} {label}".strip()
                        temperature = TemperatureSnapshot(
                            name=name,
                            value_celsius=float(current),
                            source="psutil",
                        )
                        temperatures.append(temperature)
                        lowered = name.lower()
                        if cpu.temperature_celsius is None and any(
                            token in lowered for token in ("cpu", "package", "core", "k10temp", "coretemp")
                        ):
                            cpu.temperature_celsius = temperature.value_celsius
            except Exception as exc:
                self._record_issue("Températures", f"Capteurs psutil indisponibles : {exc}")

        if self._can_use_wmi():
            try:
                zones = self._get_wmi(namespace="root/wmi").MSAcpi_ThermalZoneTemperature()
                for zone in zones:
                    raw_value = getattr(zone, "CurrentTemperature", None)
                    if raw_value is None:
                        continue
                    value = float(raw_value) / 10.0 - 273.15
                    if value < -50 or value > 200:
                        continue
                    name = _text(getattr(zone, "Name", None)) or _text(getattr(zone, "InstanceName", None))
                    temperature = TemperatureSnapshot(
                        name=name or "Zone thermique",
                        value_celsius=value,
                        source="WMI root/wmi",
                    )
                    temperatures.append(temperature)
                    if cpu.temperature_celsius is None:
                        cpu.temperature_celsius = value
            except Exception as exc:
                self._record_issue("Températures/WMI", f"Zones thermiques WMI indisponibles : {exc}")

        for gpu in gpus:
            if gpu.temperature_celsius is not None:
                temperatures.append(
                    TemperatureSnapshot(
                        name=f"{gpu.name} GPU",
                        value_celsius=gpu.temperature_celsius,
                        source="GPUtil",
                    )
                )
        return temperatures

    def collect(self) -> HardwareSnapshot:
        self._issues = []
        self._wmi_failure_reported = False
        self._gputil_failure_reported = False
        cpu = self._collect_cpu()
        memory = self._collect_memory()
        gpus = self._collect_gpus()
        disks, physical_disks = self._collect_disks()
        motherboard = self._collect_motherboard()
        drivers = self._collect_drivers()
        temperatures = self._collect_temperatures(cpu, gpus)
        return HardwareSnapshot(
            generated_at=utcnow(),
            cpu=cpu,
            gpus=gpus,
            memory=memory,
            disks=disks,
            physical_disks=physical_disks,
            motherboard=motherboard,
            drivers=drivers,
            temperatures=temperatures,
            issues=list(self._issues),
        )
