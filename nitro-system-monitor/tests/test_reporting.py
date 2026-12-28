import json

from nitro_monitor.models import (
    BottleneckSnapshot,
    CPUSnapshot,
    DiagnosticsSnapshot,
    HardwareSnapshot,
    MemorySnapshot,
    MonitorSnapshot,
    OptimizationSnapshot,
    PerformanceSnapshot,
    WindowsEventSnapshot,
)
from nitro_monitor.services.reporting import ReportingService


def make_snapshot() -> MonitorSnapshot:
    return MonitorSnapshot(
        hardware=HardwareSnapshot(
            cpu=CPUSnapshot(name="<CPU & test>", cores=4, logical_cores=8),
            memory=MemorySnapshot(total_bytes=8 * 1024**3, used_bytes=2 * 1024**3, available_bytes=6 * 1024**3, percent=25.0),
        ),
        diagnostics=DiagnosticsSnapshot(
            events=[WindowsEventSnapshot(event_id=7, log_name="System", source="Test", level="error", message="<script>alert(1)</script>")],
            error_count=1,
        ),
        performance=PerformanceSnapshot(
            cpu_percent=91.2,
            memory_percent=25.0,
            bottlenecks=[BottleneckSnapshot(component="CPU", severity="warning", message="charge")],
            recommendations=[OptimizationSnapshot(title="Action", description="Description", action="Action manuelle")],
        ),
    )


def test_json_export_contains_serializable_snapshot(tmp_path) -> None:
    destination = ReportingService().export_json(make_snapshot(), tmp_path / "report.json", administrator=False)
    data = json.loads(destination.read_text(encoding="utf-8"))
    assert data["hardware"]["cpu"]["name"] == "<CPU & test>"
    assert data["hardware"]["cpu"]["logical_cores"] == 8
    assert data["context"]["administrator"] is False
    assert data["generated_at"].endswith("+00:00")


def test_html_export_escapes_event_content(tmp_path) -> None:
    destination = ReportingService().export_html(make_snapshot(), tmp_path / "report.html")
    content = destination.read_text(encoding="utf-8")
    assert "NITRO SYSTEM MONITOR" in content
    assert "<script>alert(1)</script>" not in content
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert "&lt;CPU &amp; test&gt;" in content
