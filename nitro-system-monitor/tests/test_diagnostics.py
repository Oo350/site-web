from nitro_monitor.models import DriverSnapshot, WindowsEventSnapshot
from nitro_monitor.services.diagnostics import DiagnosticsService


def test_critical_driver_event_produces_a_review_signal() -> None:
    event = WindowsEventSnapshot(event_id=41, source="nvlddmkm", level="critical", message="erreur")
    risks = DiagnosticsService.detect_driver_risks([event], [])
    assert len(risks) == 1
    assert risks[0].driver_name == "Pilote NVIDIA graphique"
    assert risks[0].severity == "error"
    assert risks[0].event_ids == [41]


def test_stopped_automatic_driver_is_only_a_heuristic_signal() -> None:
    driver = DriverSnapshot(name="demo.sys", state="Stopped", start_mode="Auto")
    risks = DiagnosticsService.detect_driver_risks([], [driver])
    assert len(risks) == 1
    assert risks[0].severity == "warning"
    assert "automatique" in risks[0].reason


def test_process_collection_is_real_and_bounded() -> None:
    snapshot = DiagnosticsService().collect(hours=1, max_events=1, top_processes=3)
    assert len(snapshot.processes) <= 3
    assert len(snapshot.memory_processes) <= 3
    assert snapshot.error_count >= 0
