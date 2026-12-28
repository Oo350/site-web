from nitro_monitor.models import ProcessSnapshot
from nitro_monitor.services.performance import PerformanceService


def test_analyze_detects_all_saturated_components() -> None:
    result = PerformanceService.analyze(96.0, 96.0, 96.0)
    assert {item.component for item in result} == {"CPU", "Mémoire", "GPU"}
    assert all(item.severity == "critical" for item in result)


def test_analyze_accepts_normal_load() -> None:
    assert PerformanceService.analyze(20.0, 40.0, 30.0) == []


def test_recommendations_are_reversible_and_mention_greedy_process() -> None:
    process = ProcessSnapshot(pid=42, name="jeu_exemple", cpu_percent=75.0, memory_percent=25.0)
    recommendations = PerformanceService.recommend(90.0, 90.0, 95.0, [process])
    assert recommendations
    assert all(item.reversible for item in recommendations)
    assert any("jeu_exemple" in item.title for item in recommendations)


def test_live_sample_and_short_measurement_are_real() -> None:
    service = PerformanceService()
    live = service.sample()
    measured = service.measure(duration_seconds=0.05)
    assert live.cpu_percent >= 0
    assert 0 <= live.memory_percent <= 100
    assert measured.cpu_percent >= 0
    assert measured.generated_at.tzinfo is not None
