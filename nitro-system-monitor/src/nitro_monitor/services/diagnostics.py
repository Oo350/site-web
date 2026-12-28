from __future__ import annotations

import importlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from typing import Any

import psutil

from ..models import (
    DiagnosticsSnapshot,
    DriverRiskSnapshot,
    DriverSnapshot,
    HardwareSnapshot,
    Issue,
    ProcessSnapshot,
    WindowsEventSnapshot,
    utcnow,
)
from ..system import is_windows


_EVENT_LEVELS = {
    1: "critical",
    2: "error",
    3: "warning",
    4: "information",
    5: "verbose",
}

_KNOWN_DRIVER_SOURCES = {
    "nvlddmkm": "Pilote NVIDIA graphique",
    "amdkmdag": "Pilote AMD graphique",
    "igdkmdg": "Pilote Intel graphique",
    "storahci": "Pilote stockage AHCI",
    "iastor": "Pilote stockage Intel",
    "usbhub": "Pilote USB",
    "kbdhid": "Pilote clavier HID",
    "mouhid": "Pilote souris HID",
}


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def _parse_wmi_time(value: Any) -> datetime | None:
    raw = _text(value)
    try:
        return datetime.strptime(raw[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


class DiagnosticsService:
    """Lecture des événements et des processus, sans modification système."""

    def __init__(self, wmi_connection: Any | None = None) -> None:
        self._wmi_connection = wmi_connection
        self._issues: list[Issue] = []
        self._primed = False

    def _record_issue(self, source: str, message: str, severity: str = "warning") -> None:
        issue = Issue(source=source, message=message, severity=severity)
        if issue not in self._issues:
            self._issues.append(issue)

    def _can_use_wmi(self) -> bool:
        return self._wmi_connection is not None or is_windows()

    def _get_wmi(self) -> Any:
        if self._wmi_connection is not None:
            return self._wmi_connection
        if not is_windows():
            raise RuntimeError("WMI n'est disponible que sous Windows")
        module = importlib.import_module("wmi")
        return module.WMI()

    def _event_from_wmi(self, item: Any) -> WindowsEventSnapshot:
        raw_id = getattr(item, "EventCode", None)
        try:
            event_id = int(raw_id) if raw_id is not None else None
        except (TypeError, ValueError):
            event_id = None
        raw_type = getattr(item, "EventType", None)
        try:
            level = _EVENT_LEVELS.get(int(raw_type), "information")
        except (TypeError, ValueError):
            level = "information"
        message = _text(getattr(item, "Message", None))
        if len(message) > 4000:
            message = message[:4000] + "…"
        return WindowsEventSnapshot(
            event_id=event_id,
            log_name=_text(getattr(item, "Logfile", None)),
            source=_text(getattr(item, "SourceName", None)),
            level=level,
            message=message,
            time_generated=_parse_wmi_time(getattr(item, "TimeGenerated", None)),
        )

    def _collect_events_wmi(self, hours: int, max_events: int) -> list[WindowsEventSnapshot]:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        timestamp = cutoff.strftime("%Y%m%d%H%M%S") + ".000000+000"
        query = (
            "SELECT Logfile,SourceName,EventCode,EventType,TimeGenerated,Message "
            "FROM Win32_NTLogEvent "
            "WHERE (Logfile='System' OR Logfile='Application') "
            f"AND EventType IN (1,2,3) AND TimeGenerated > '{timestamp}'"
        )
        items = list(self._get_wmi().query(query))
        minimum = datetime.min.replace(tzinfo=timezone.utc)
        items.sort(
            key=lambda item: _parse_wmi_time(getattr(item, "TimeGenerated", None)) or minimum,
            reverse=True,
        )
        return [self._event_from_wmi(item) for item in items[:max_events]]

    def _collect_events_powershell(self, hours: int, max_events: int) -> list[WindowsEventSnapshot]:
        script = f"""
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$start = (Get-Date).AddHours(-{int(hours)})
$events = @()
$events += Get-WinEvent -FilterHashtable @{{LogName='System'; StartTime=$start}} -MaxEvents {int(max_events)} -ErrorAction SilentlyContinue
$events += Get-WinEvent -FilterHashtable @{{LogName='Application'; StartTime=$start}} -MaxEvents {int(max_events)} -ErrorAction SilentlyContinue
$events | Sort-Object TimeGenerated -Descending | Select-Object -First {int(max_events)} | ForEach-Object {{
    [PSCustomObject]@{{
        LogName = $_.LogName
        Source = $_.ProviderName
        Id = $_.Id
        Level = $_.LevelDisplayName
        Message = $_.Message
        TimeGenerated = $_.TimeGenerated.ToString('o')
    }}
}} | ConvertTo-Json -Compress
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            timeout=45,
            check=False,
        )
        if result.returncode != 0:
            error = result.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(error or f"PowerShell a retourné le code {result.returncode}")
        output = result.stdout.decode("utf-8", errors="replace").strip()
        if not output:
            return []
        payload = json.loads(output)
        if isinstance(payload, dict):
            payload = [payload]
        events: list[WindowsEventSnapshot] = []
        for item in payload:
            raw_level = _text(item.get("Level")).lower()
            if "crit" in raw_level:
                level = "critical"
            elif "error" in raw_level or "erreur" in raw_level:
                level = "error"
            elif "warn" in raw_level or "avert" in raw_level:
                level = "warning"
            else:
                level = "information"
            raw_time = item.get("TimeGenerated")
            try:
                time_generated = datetime.fromisoformat(_text(raw_time))
            except ValueError:
                time_generated = None
            message = _text(item.get("Message"))
            if len(message) > 4000:
                message = message[:4000] + "…"
            raw_id = item.get("Id")
            try:
                event_id = int(raw_id) if raw_id is not None else None
            except (TypeError, ValueError):
                event_id = None
            events.append(
                WindowsEventSnapshot(
                    event_id=event_id,
                    log_name=_text(item.get("LogName")),
                    source=_text(item.get("Source")),
                    level=level,
                    message=message,
                    time_generated=time_generated,
                )
            )
        return events

    def _collect_events(self, hours: int, max_events: int) -> list[WindowsEventSnapshot]:
        if not self._can_use_wmi():
            return []
        try:
            return self._collect_events_wmi(hours, max_events)
        except Exception as exc:
            self._record_issue("Journaux/WMI", f"Lecture WMI des journaux impossible : {exc}")
            if not is_windows():
                return []
            try:
                events = self._collect_events_powershell(hours, max_events)
                self._record_issue(
                    "Journaux",
                    "Lecture des journaux effectuée avec PowerShell en repli de WMI",
                    severity="info",
                )
                return events
            except Exception as fallback_exc:
                self._record_issue("Journaux/PowerShell", f"Lecture PowerShell impossible : {fallback_exc}")
                return []

    def _prime_processes(self) -> None:
        if self._primed:
            return
        for process in psutil.process_iter(["pid"]):
            try:
                process.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        self._primed = True

    def _process_from_psutil(self, process: psutil.Process) -> ProcessSnapshot | None:
        try:
            with process.oneshot():
                info = process.info
                memory_info = info.get("memory_info")
                return ProcessSnapshot(
                    pid=int(info.get("pid") or process.pid),
                    name=_text(info.get("name")) or "Processus sans nom",
                    cpu_percent=float(info.get("cpu_percent") or 0.0),
                    memory_percent=float(info.get("memory_percent") or 0.0),
                    memory_bytes=int(memory_info.rss) if memory_info is not None else 0,
                    status=_text(info.get("status")),
                    create_time=float(info["create_time"]) if info.get("create_time") is not None else None,
                )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            return None
        except Exception as exc:
            self._record_issue("Processus", f"Lecture d'un processus impossible : {exc}")
            return None

    def _collect_processes(self, limit: int) -> tuple[list[ProcessSnapshot], list[ProcessSnapshot]]:
        self._prime_processes()
        processes: list[ProcessSnapshot] = []
        attributes = [
            "pid",
            "name",
            "cpu_percent",
            "memory_percent",
            "memory_info",
            "status",
            "create_time",
        ]
        for process in psutil.process_iter(attrs=attributes):
            snapshot = self._process_from_psutil(process)
            if snapshot is not None:
                processes.append(snapshot)
        by_cpu = sorted(processes, key=lambda item: (item.cpu_percent, item.memory_percent), reverse=True)
        by_memory = sorted(processes, key=lambda item: (item.memory_percent, item.cpu_percent), reverse=True)
        return by_cpu[:limit], by_memory[:limit]

    @staticmethod
    def detect_driver_risks(
        events: list[WindowsEventSnapshot], drivers: list[DriverSnapshot]
    ) -> list[DriverRiskSnapshot]:
        """Signale des indices à vérifier, sans affirmer une causalité driver/événement."""
        risks: dict[str, DriverRiskSnapshot] = {}

        def add_risk(name: str, severity: str, reason: str, event_id: int | None = None) -> None:
            risk = risks.get(name)
            if risk is None:
                risk = DriverRiskSnapshot(driver_name=name, severity=severity, reason=reason)
                risks[name] = risk
            elif severity == "error":
                risk.severity = "error"
            if event_id is not None and event_id not in risk.event_ids:
                risk.event_ids.append(event_id)
            if reason not in risk.reason:
                risk.reason = f"{risk.reason} | {reason}" if risk.reason else reason

        for event in events:
            if event.level not in {"critical", "error"}:
                continue
            source = event.source.lower()
            matched_name = ""
            for token, label in _KNOWN_DRIVER_SOURCES.items():
                if token in source:
                    matched_name = label
                    break
            if not matched_name:
                for driver in drivers:
                    token = driver.name.lower().removesuffix(".sys")
                    if len(token) >= 5 and token in source:
                        matched_name = driver.name
                        break
            if matched_name:
                reason = f"Événement {event.level} dans {event.source or 'source inconnue'}"
                if event.event_id is not None:
                    reason += f" (ID {event.event_id})"
                add_risk(matched_name, "error" if event.level == "critical" else "warning", reason, event.event_id)

        for driver in drivers:
            start_mode = driver.start_mode.lower()
            state = driver.state.lower()
            if start_mode in {"auto", "boot", "system"} and state == "stopped":
                add_risk(
                    driver.name,
                    "warning",
                    "Pilote configuré en démarrage automatique mais actuellement arrêté",
                )
        return list(risks.values())

    def collect(
        self,
        hardware: HardwareSnapshot | None = None,
        hours: int = 24,
        max_events: int = 200,
        top_processes: int = 15,
    ) -> DiagnosticsSnapshot:
        if hours <= 0 or max_events <= 0 or top_processes <= 0:
            raise ValueError("Les durées et nombres d'éléments doivent être positifs")
        self._issues = []
        events = self._collect_events(hours, max_events)
        processes, memory_processes = self._collect_processes(top_processes)
        drivers = hardware.drivers if hardware is not None else []
        risks = self.detect_driver_risks(events, drivers)
        return DiagnosticsSnapshot(
            generated_at=utcnow(),
            events=events,
            driver_risks=risks,
            processes=processes,
            memory_processes=memory_processes,
            error_count=sum(event.level in {"critical", "error"} for event in events),
            warning_count=sum(event.level == "warning" for event in events),
            issues=list(self._issues),
        )
