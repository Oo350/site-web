from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QTabWidget

from ..models import MonitorSnapshot, PerformanceSnapshot, utcnow
from ..services.diagnostics import DiagnosticsService
from ..services.hardware import HardwareService
from ..services.performance import PerformanceService
from ..services.reporting import ReportingService
from ..system import is_admin
from .dashboard import DashboardWidget
from .diagnostics_view import DiagnosticsWidget
from .hardware_view import HardwareWidget
from .performance_view import PerformanceWidget


class ReportWorker(QThread):
    snapshot_ready = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        hardware_service: HardwareService,
        diagnostics_service: DiagnosticsService,
        performance_service: PerformanceService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._hardware_service = hardware_service
        self._diagnostics_service = diagnostics_service
        self._performance_service = performance_service

    def run(self) -> None:
        try:
            if self.isInterruptionRequested():
                return
            hardware = self._hardware_service.collect()
            if self.isInterruptionRequested():
                return
            diagnostics = self._diagnostics_service.collect(hardware=hardware)
            if self.isInterruptionRequested():
                return
            performance = self._performance_service.sample(processes=diagnostics.processes)
            snapshot = MonitorSnapshot(
                generated_at=utcnow(),
                hardware=hardware,
                diagnostics=diagnostics,
                performance=performance,
            )
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        if not self.isInterruptionRequested():
            self.snapshot_ready.emit(snapshot)


class MeasurementWorker(QThread):
    measurement_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, performance_service: PerformanceService, processes=None, parent=None) -> None:
        super().__init__(parent)
        self._performance_service = performance_service
        self._processes = processes

    def run(self) -> None:
        try:
            snapshot = self._performance_service.measure(3.0, processes=self._processes)
        except Exception as exc:
            if not self.isInterruptionRequested():
                self.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        if not self.isInterruptionRequested():
            self.measurement_ready.emit(snapshot)


class MainWindow(QMainWindow):
    def __init__(
        self,
        hardware_service: HardwareService | None = None,
        diagnostics_service: DiagnosticsService | None = None,
        performance_service: PerformanceService | None = None,
        reporting_service: ReportingService | None = None,
    ) -> None:
        super().__init__()
        self._hardware_service = hardware_service if hardware_service is not None else HardwareService()
        self._diagnostics_service = diagnostics_service if diagnostics_service is not None else DiagnosticsService()
        self._performance_service = performance_service if performance_service is not None else PerformanceService()
        self._reporting_service = reporting_service if reporting_service is not None else ReportingService()
        self._snapshot: MonitorSnapshot | None = None
        self._report_worker: ReportWorker | None = None
        self._measurement_worker: MeasurementWorker | None = None
        self._build_interface()
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(1000)
        self._live_timer.timeout.connect(self._on_live_tick)
        self._live_timer.start()
        QTimer.singleShot(0, self.refresh_all)

    def _build_interface(self) -> None:
        self.setWindowTitle("NITRO SYSTEM MONITOR")
        self.resize(1280, 820)
        self.dashboard_view = DashboardWidget()
        self.hardware_view = HardwareWidget()
        self.diagnostics_view = DiagnosticsWidget()
        self.performance_view = PerformanceWidget()
        tabs = QTabWidget()
        tabs.addTab(self.dashboard_view, "Tableau de bord")
        tabs.addTab(self.hardware_view, "Matériel")
        tabs.addTab(self.diagnostics_view, "Diagnostic Windows")
        tabs.addTab(self.performance_view, "Performances")
        self.setCentralWidget(tabs)
        self.hardware_view.refresh_requested.connect(self.refresh_all)
        self.diagnostics_view.refresh_requested.connect(self.refresh_all)
        self.performance_view.measure_requested.connect(self.measure_performance)
        self.hardware_view.set_administrator(is_admin())
        self._create_menu()
        self.statusBar().showMessage("NITRO SYSTEM MONITOR prêt")

    def _create_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&Fichier")
        file_menu.addAction("Actualiser le rapport", self.refresh_all)
        file_menu.addSeparator()
        file_menu.addAction("Exporter le rapport HTML…", lambda: self.export_report("html"))
        file_menu.addAction("Exporter le rapport JSON…", lambda: self.export_report("json"))
        file_menu.addSeparator()
        file_menu.addAction("Quitter", self.close)
        help_menu = self.menuBar().addMenu("&Aide")
        help_menu.addAction("À propos", self.show_about)

    def refresh_all(self) -> None:
        if self._report_worker is not None and self._report_worker.isRunning():
            return
        if self._measurement_worker is not None and self._measurement_worker.isRunning():
            return
        self.hardware_view.set_loading(True)
        self.diagnostics_view.set_loading(True)
        self.statusBar().showMessage("Collecte complète du système en cours…")
        worker = ReportWorker(
            self._hardware_service,
            self._diagnostics_service,
            self._performance_service,
            self,
        )
        self._report_worker = worker
        worker.snapshot_ready.connect(self._on_snapshot_ready)
        worker.failed.connect(self._on_report_error)
        worker.finished.connect(self._on_report_finished)
        worker.start()

    def _on_snapshot_ready(self, snapshot: MonitorSnapshot) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._report_worker:
            return
        self._snapshot = snapshot
        self.dashboard_view.set_hardware(snapshot.hardware)
        self.dashboard_view.update_live(snapshot.performance)
        self.hardware_view.update_hardware(snapshot.hardware)
        self.diagnostics_view.update_diagnostics(snapshot.diagnostics)
        self.performance_view.update_performance(snapshot.performance)
        self.statusBar().showMessage(f"Rapport actualisé à {snapshot.generated_at:%H:%M:%S}")

    def _on_report_error(self, message: str) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._report_worker:
            return
        self.statusBar().showMessage("Échec de la collecte complète")
        QMessageBox.critical(self, "Erreur de collecte", message)

    def _on_report_finished(self) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._report_worker:
            sender.deleteLater()
            return
        worker = self._report_worker
        self._report_worker = None
        if worker is not None:
            worker.deleteLater()
        self.hardware_view.set_loading(False)
        self.diagnostics_view.set_loading(False)

    def measure_performance(self) -> None:
        if self._measurement_worker is not None and self._measurement_worker.isRunning():
            return
        if self._report_worker is not None and self._report_worker.isRunning():
            return
        processes = self._snapshot.diagnostics.processes if self._snapshot is not None else None
        worker = MeasurementWorker(self._performance_service, processes=processes, parent=self)
        self._measurement_worker = worker
        self.performance_view.set_measuring(True)
        worker.measurement_ready.connect(self._on_measurement_ready)
        worker.failed.connect(self._on_measurement_error)
        worker.finished.connect(self._on_measurement_finished)
        worker.start()

    def _on_measurement_ready(self, snapshot: PerformanceSnapshot) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._measurement_worker:
            return
        if self._snapshot is not None:
            self._snapshot.performance = snapshot
        self.performance_view.update_performance(snapshot)
        self.dashboard_view.update_live(snapshot)
        self.statusBar().showMessage("Mesure CPU de 3 secondes terminée")

    def _on_measurement_error(self, message: str) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._measurement_worker:
            return
        self.statusBar().showMessage("Échec de la mesure de performance")
        QMessageBox.critical(self, "Erreur de mesure", message)

    def _on_measurement_finished(self) -> None:
        sender = self.sender()
        if sender is not None and sender is not self._measurement_worker:
            sender.deleteLater()
            return
        worker = self._measurement_worker
        self._measurement_worker = None
        if worker is not None:
            worker.deleteLater()
        self.performance_view.set_measuring(False)

    def _on_live_tick(self) -> None:
        if self._report_worker is not None and self._report_worker.isRunning():
            return
        if self._measurement_worker is not None and self._measurement_worker.isRunning():
            return
        processes = self._snapshot.diagnostics.processes if self._snapshot is not None else None
        try:
            performance = self._performance_service.sample(processes=processes)
        except Exception as exc:
            self.statusBar().showMessage(f"Mesure en direct impossible : {exc}")
            return
        if self._snapshot is not None:
            self._snapshot.performance = performance
        self.dashboard_view.update_live(performance)
        self.performance_view.update_live(performance)

    def export_report(self, report_format: str) -> None:
        if self._snapshot is None:
            QMessageBox.information(self, "Rapport indisponible", "Attendez la fin de la première collecte.")
            return
        if report_format not in {"html", "json"}:
            raise ValueError(f"Format de rapport inconnu : {report_format}")
        if report_format == "html":
            default_name = "nitro-rapport.html"
            file_filter = "Fichier HTML (*.html)"
        else:
            default_name = "nitro-rapport.json"
            file_filter = "Fichier JSON (*.json)"
        path, _ = QFileDialog.getSaveFileName(self, "Exporter le rapport", default_name, file_filter)
        if not path:
            return
        destination = Path(path)
        if not destination.suffix:
            destination = destination.with_suffix("." + report_format)
        try:
            if report_format == "html":
                self._reporting_service.export_html(self._snapshot, destination, administrator=is_admin())
            else:
                self._reporting_service.export_json(self._snapshot, destination, administrator=is_admin())
        except Exception as exc:
            QMessageBox.critical(self, "Erreur d'export", str(exc))
            self.statusBar().showMessage("Échec de l'export")
            return
        self.statusBar().showMessage(f"Rapport exporté : {destination}")

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "À propos de NITRO SYSTEM MONITOR",
            "NITRO SYSTEM MONITOR 1.0\n\n"
            "Diagnostic local du matériel, de Windows et des performances.\n"
            "Les analyses de pilotes sont des heuristiques à vérifier. "
            "Les optimisations sont proposées sans modification automatique.",
        )

    def closeEvent(self, event) -> None:
        self._live_timer.stop()
        for worker in (self._report_worker, self._measurement_worker):
            if worker is not None and worker.isRunning():
                worker.requestInterruption()
                if not worker.wait(5000):
                    QMessageBox.information(
                        self,
                        "Collecte en cours",
                        "Une collecte est encore en cours. Patientez quelques secondes puis fermez à nouveau la fenêtre.",
                    )
                    event.ignore()
                    return
        event.accept()
