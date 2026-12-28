from __future__ import annotations

import importlib
import time
from typing import Any

import psutil

from ..models import (
    BottleneckSnapshot,
    Issue,
    OptimizationSnapshot,
    PerformanceSnapshot,
    ProcessSnapshot,
    utcnow,
)
from ..system import is_windows


class PerformanceService:
    """Mesures temps réel et analyse par seuils explicite."""

    def __init__(self, gputil: Any | None = None) -> None:
        self._gputil = gputil
        self._last_disk_sample: tuple[float, int, int] | None = None
        self._issues: list[Issue] = []
        self._gputil_failure_reported = False
        self._gputil_unavailable = False

    def _record_issue(self, source: str, message: str, severity: str = "warning") -> None:
        issue = Issue(source=source, message=message, severity=severity)
        if issue not in self._issues:
            self._issues.append(issue)

    def _get_gputil(self) -> Any | None:
        if self._gputil is not None:
            return self._gputil
        if not is_windows() or self._gputil_unavailable:
            return None
        try:
            return importlib.import_module("GPUtil")
        except Exception as exc:
            self._gputil_unavailable = True
            if not self._gputil_failure_reported:
                self._record_issue("GPU", f"Utilisation GPU indisponible : {exc}")
                self._gputil_failure_reported = True
            return None

    def _gpu_percent(self) -> float | None:
        gputil = self._get_gputil()
        if gputil is None:
            return None
        try:
            devices = list(gputil.getGPUs())
        except Exception as exc:
            self._record_issue("GPU", f"Mesure GPUtil impossible : {exc}")
            return None
        if not devices:
            return None
        values = [float(device.load) * 100.0 for device in devices if getattr(device, "load", None) is not None]
        return max(values) if values else None

    def _disk_rates(self) -> tuple[float | None, float | None]:
        counters = psutil.disk_io_counters()
        if counters is None:
            return None, None
        now = time.monotonic()
        current = (now, int(counters.read_bytes), int(counters.write_bytes))
        previous = self._last_disk_sample
        self._last_disk_sample = current
        if previous is None or now <= previous[0]:
            return None, None
        elapsed = now - previous[0]
        read_rate = max(0.0, (current[1] - previous[1]) / elapsed)
        write_rate = max(0.0, (current[2] - previous[2]) / elapsed)
        return read_rate, write_rate

    @staticmethod
    def analyze(
        cpu_percent: float,
        memory_percent: float,
        gpu_percent: float | None = None,
    ) -> list[BottleneckSnapshot]:
        bottlenecks: list[BottleneckSnapshot] = []
        if cpu_percent >= 85:
            severity = "critical" if cpu_percent >= 95 else "warning"
            bottlenecks.append(
                BottleneckSnapshot(
                    component="CPU",
                    severity=severity,
                    message=f"Le processeur est sollicité à {cpu_percent:.1f} %",
                    value_percent=cpu_percent,
                )
            )
        if memory_percent >= 85:
            severity = "critical" if memory_percent >= 95 else "warning"
            bottlenecks.append(
                BottleneckSnapshot(
                    component="Mémoire",
                    severity=severity,
                    message=f"La mémoire vive est utilisée à {memory_percent:.1f} %",
                    value_percent=memory_percent,
                )
            )
        if gpu_percent is not None and gpu_percent >= 90:
            severity = "critical" if gpu_percent >= 95 else "warning"
            bottlenecks.append(
                BottleneckSnapshot(
                    component="GPU",
                    severity=severity,
                    message=f"La carte graphique est sollicitée à {gpu_percent:.1f} %",
                    value_percent=gpu_percent,
                )
            )
        return bottlenecks

    @staticmethod
    def recommend(
        cpu_percent: float,
        memory_percent: float,
        gpu_percent: float | None = None,
        processes: list[ProcessSnapshot] | None = None,
    ) -> list[OptimizationSnapshot]:
        recommendations: list[OptimizationSnapshot] = []
        if cpu_percent >= 85:
            recommendations.append(
                OptimizationSnapshot(
                    title="Réduire la charge du processeur",
                    description="Une saturation CPU persistante peut ralentir l'ensemble du système.",
                    action="Ouvrir l'onglet Diagnostic, identifier les processus gourmands et fermer manuellement ceux qui ne sont pas nécessaires.",
                )
            )
            recommendations.append(
                OptimizationSnapshot(
                    title="Vérifier le plan d'alimentation",
                    description="Un plan à performances maximales peut augmenter la consommation et la chaleur.",
                    action="Choisir le plan Équilibré dans les options Windows, ou utiliser powercfg /setactive BALANCED si cette action est autorisée.",
                    requires_admin=True,
                )
            )
        if memory_percent >= 85:
            recommendations.append(
                OptimizationSnapshot(
                    title="Libérer de la mémoire vive",
                    description="Une mémoire presque pleine peut provoquer des ralentissements et des swaps.",
                    action="Fermer les applications inutiles et vérifier les applications de démarrage dans le Gestionnaire des tâches Windows.",
                )
            )
        if gpu_percent is not None and gpu_percent >= 90:
            recommendations.append(
                OptimizationSnapshot(
                    title="Réduire la charge graphique",
                    description="Le GPU est fortement sollicité.",
                    action="Réduire la charge des applications graphiques ou fermer le jeu/application en cours si cela est possible.",
                )
            )
        if processes:
            greedy = [
                process
                for process in processes
                if process.cpu_percent >= 50 or process.memory_percent >= 20
            ][:3]
            for process in greedy:
                recommendations.append(
                    OptimizationSnapshot(
                        title=f"Examiner {process.name} (PID {process.pid})",
                        description=(
                            f"Processus à {process.cpu_percent:.1f} % CPU et "
                            f"{process.memory_percent:.1f} % de mémoire."
                        ),
                        action="Vérifier son utilité puis le fermer manuellement si nécessaire ; aucune action n'est exécutée automatiquement.",
                    )
                )
        if not recommendations:
            recommendations.append(
                OptimizationSnapshot(
                    title="Poursuivre la surveillance préventive",
                    description="Aucune saturation critique n'a été détectée avec les seuils actuels.",
                    action="Conserver la surveillance et revérifier après l'ouverture de nouvelles applications.",
                )
            )
        return recommendations

    def _make_snapshot(
        self, cpu_percent: float, processes: list[ProcessSnapshot] | None = None
    ) -> PerformanceSnapshot:
        memory = psutil.virtual_memory()
        gpu_percent = self._gpu_percent()
        read_rate, write_rate = self._disk_rates()
        memory_percent = float(memory.percent)
        return PerformanceSnapshot(
            generated_at=utcnow(),
            cpu_percent=float(cpu_percent),
            memory_percent=memory_percent,
            gpu_percent=gpu_percent,
            disk_read_bytes_per_sec=read_rate,
            disk_write_bytes_per_sec=write_rate,
            bottlenecks=self.analyze(float(cpu_percent), memory_percent, gpu_percent),
            recommendations=self.recommend(float(cpu_percent), memory_percent, gpu_percent, processes),
            issues=list(self._issues),
        )

    def sample(self, processes: list[ProcessSnapshot] | None = None) -> PerformanceSnapshot:
        cpu_percent = psutil.cpu_percent(interval=None)
        return self._make_snapshot(cpu_percent, processes)

    def measure(self, duration_seconds: float = 3.0, processes: list[ProcessSnapshot] | None = None) -> PerformanceSnapshot:
        if duration_seconds <= 0 or duration_seconds > 60:
            raise ValueError("La durée de mesure doit être comprise entre 0 et 60 secondes")
        cpu_percent = psutil.cpu_percent(interval=duration_seconds)
        return self._make_snapshot(cpu_percent, processes)
