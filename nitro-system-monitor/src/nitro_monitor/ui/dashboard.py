from __future__ import annotations

import time
from pathlib import Path

import psutil
import pyqtgraph as pg
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..models import HardwareSnapshot, PerformanceSnapshot
from ..system import format_bytes, format_datetime, format_percent
from .widgets import MetricCard


class DashboardWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)

        title = QLabel("Tableau de bord")
        title.setObjectName("pageTitle")
        subtitle = QLabel("Utilisation en direct du processeur, de la mémoire et du GPU")
        subtitle.setObjectName("subtitle")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        cards = QHBoxLayout()
        self.cpu_card = MetricCard("Processeur")
        self.gpu_card = MetricCard("Carte graphique")
        self.memory_card = MetricCard("Mémoire vive")
        self.storage_card = MetricCard("Stockage")
        for card in (self.cpu_card, self.gpu_card, self.memory_card, self.storage_card):
            cards.addWidget(card)
        layout.addLayout(cards)

        self.plot = pg.PlotWidget(background="#121c28")
        self.plot.showGrid(x=True, y=True, alpha=0.18)
        self.plot.setYRange(0, 100, padding=0)
        self.plot.setLabel("left", "Utilisation (%)")
        self.plot.setLabel("bottom", "Secondes")
        self.plot.addLegend()
        self.cpu_curve = self.plot.plot([], [], pen=pg.mkPen("#35c4f0", width=2), name="CPU")
        self.memory_curve = self.plot.plot([], [], pen=pg.mkPen("#a78bfa", width=2), name="Mémoire")
        self.gpu_curve = self.plot.plot([], [], pen=pg.mkPen("#fbbf24", width=2), name="GPU")
        layout.addWidget(self.plot, stretch=1)

        self.temperatures_label = QLabel("Températures : recherche des capteurs…")
        self.temperatures_label.setObjectName("subtitle")
        self.temperatures_label.setWordWrap(True)
        self.live_status = QLabel("En attente de la première mesure")
        self.live_status.setObjectName("subtitle")
        layout.addWidget(self.temperatures_label)
        layout.addWidget(self.live_status)

        self._hardware: HardwareSnapshot | None = None
        self._samples: list[tuple[float, float, float, float | None]] = []
        self._started = time.monotonic()
        self._update_storage_card()

    def _update_storage_card(self) -> None:
        disks = self._hardware.disks if self._hardware is not None else []
        unique_disks = list({(disk.mountpoint or disk.device): disk for disk in disks}.values())
        if unique_disks:
            total = sum(disk.total_bytes for disk in unique_disks)
            used = sum(disk.used_bytes for disk in unique_disks)
            percent = (used / total * 100) if total else 0.0
            self.storage_card.set_metric(
                format_percent(percent),
                f"{format_bytes(used)} utilisés / {format_bytes(total)} au total",
            )
            return
        try:
            usage = psutil.disk_usage(str(Path.home().anchor))
        except OSError:
            self.storage_card.set_metric("Non disponible", "Aucun volume accessible")
            return
        percent = usage.used / usage.total * 100 if usage.total else 0.0
        self.storage_card.set_metric(
            format_percent(percent),
            f"{format_bytes(usage.used)} utilisés / {format_bytes(usage.total)} sur {usage.device}",
        )

    def set_hardware(self, hardware: HardwareSnapshot) -> None:
        self._hardware = hardware
        cpu_detail = hardware.cpu.name
        if hardware.cpu.frequency_mhz is not None:
            cpu_detail += f" · {hardware.cpu.frequency_mhz:.0f} MHz"
        self.cpu_card.detail_label.setText(cpu_detail)
        if hardware.gpus:
            self.gpu_card.detail_label.setText(" · ".join(gpu.name for gpu in hardware.gpus))
        else:
            self.gpu_card.detail_label.setText("GPU non identifié ou capteur indisponible")
        if hardware.memory.total_bytes:
            self.memory_card.detail_label.setText(format_bytes(hardware.memory.total_bytes))
        self._update_storage_card()
        if hardware.temperatures:
            values = " · ".join(
                f"{temperature.name} : {temperature.value_celsius:.1f} °C"
                for temperature in hardware.temperatures[:4]
            )
            self.temperatures_label.setText(f"Températures : {values}")
        else:
            self.temperatures_label.setText(
                "Températures : capteurs non disponibles ou non accessibles dans cette session"
            )

    def update_live(self, performance: PerformanceSnapshot) -> None:
        cpu_detail = self._hardware.cpu.name if self._hardware is not None else "Mesure en direct"
        self.cpu_card.set_metric(format_percent(performance.cpu_percent), cpu_detail)
        gpu_detail = "Non disponible"
        if self._hardware is not None and self._hardware.gpus:
            gpu_detail = " · ".join(gpu.name for gpu in self._hardware.gpus)
        elif performance.gpu_percent is not None:
            gpu_detail = "Mesure GPUtil"
        self.gpu_card.set_metric(format_percent(performance.gpu_percent), gpu_detail)
        if self._hardware is not None and self._hardware.memory.total_bytes:
            memory_detail = format_bytes(self._hardware.memory.total_bytes)
        else:
            memory_detail = format_bytes(psutil.virtual_memory().total)
        self.memory_card.set_metric(format_percent(performance.memory_percent), memory_detail)

        elapsed = time.monotonic() - self._started
        self._samples.append(
            (elapsed, performance.cpu_percent, performance.memory_percent, performance.gpu_percent)
        )
        self._samples = self._samples[-60:]
        x_values = [sample[0] for sample in self._samples]
        self.cpu_curve.setData(x=x_values, y=[sample[1] for sample in self._samples])
        self.memory_curve.setData(x=x_values, y=[sample[2] for sample in self._samples])
        gpu_points = [(sample[0], sample[3]) for sample in self._samples if sample[3] is not None]
        self.gpu_curve.setData(
            x=[point[0] for point in gpu_points],
            y=[point[1] for point in gpu_points],
        )
        self.live_status.setText(f"Dernière mesure : {format_datetime(performance.generated_at)}")
