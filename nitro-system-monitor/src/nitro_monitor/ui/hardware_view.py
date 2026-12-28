from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import HardwareSnapshot
from ..system import format_bytes, format_datetime, format_percent
from .widgets import fill_table, make_table


class HardwareWidget(QWidget):
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        header = QHBoxLayout()
        title = QLabel("Analyse matérielle")
        title.setObjectName("pageTitle")
        self.refresh_button = QPushButton("Actualiser le matériel")
        self.refresh_button.clicked.connect(self.refresh_requested.emit)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.refresh_button)
        layout.addLayout(header)
        self.admin_label = QLabel("")
        self.admin_label.setObjectName("subtitle")
        layout.addWidget(self.admin_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        scroll.setWidget(content)
        layout.addWidget(scroll, stretch=1)

        cpu_group = QGroupBox("Processeur")
        cpu_form = QFormLayout(cpu_group)
        self.cpu_name = QLabel("—")
        self.cpu_name.setWordWrap(True)
        self.cpu_details = QLabel("—")
        self.cpu_details.setWordWrap(True)
        cpu_form.addRow("Identification", self.cpu_name)
        cpu_form.addRow("Mesures", self.cpu_details)
        content_layout.addWidget(cpu_group)

        memory_group = QGroupBox("Mémoire vive")
        memory_form = QFormLayout(memory_group)
        self.memory_details = QLabel("—")
        self.memory_details.setWordWrap(True)
        memory_form.addRow("Capacité et utilisation", self.memory_details)
        content_layout.addWidget(memory_group)

        motherboard_group = QGroupBox("Carte mère")
        motherboard_form = QFormLayout(motherboard_group)
        self.motherboard_details = QLabel("—")
        self.motherboard_details.setWordWrap(True)
        motherboard_form.addRow("Identification", self.motherboard_details)
        content_layout.addWidget(motherboard_group)

        self.gpu_table = make_table(["Nom", "Utilisation", "Mémoire", "Température", "Pilote"])
        content_layout.addWidget(QLabel("Cartes graphiques"))
        content_layout.addWidget(self.gpu_table)
        self.disk_table = make_table(["Périphérique", "Montage", "Fichiers", "Total", "Utilisé", "Libre"])
        content_layout.addWidget(QLabel("Volumes logiques"))
        content_layout.addWidget(self.disk_table)
        self.physical_disk_table = make_table(["Modèle", "Interface", "Taille", "Numéro de série", "État"])
        content_layout.addWidget(QLabel("Disques physiques"))
        content_layout.addWidget(self.physical_disk_table)
        self.temperature_table = make_table(["Capteur", "Valeur", "Source"])
        content_layout.addWidget(QLabel("Températures"))
        content_layout.addWidget(self.temperature_table)
        self.driver_table = make_table(["Nom", "Fournisseur", "Version", "État", "Démarrage", "Chemin"])
        content_layout.addWidget(QLabel("Pilotes installés ou détectés"))
        content_layout.addWidget(self.driver_table)

        self.issues_label = QLabel("")
        self.issues_label.setObjectName("warning")
        self.issues_label.setWordWrap(True)
        content_layout.addWidget(self.issues_label)
        self.generated_label = QLabel("")
        self.generated_label.setObjectName("subtitle")
        content_layout.addWidget(self.generated_label)

    def set_administrator(self, administrator: bool) -> None:
        if administrator:
            self.admin_label.setText("Session administrateur : toutes les sources WMI sont tentées.")
        else:
            self.admin_label.setText(
                "Session standard : l'application ne demande pas les droits administrateur ; certaines informations peuvent être limitées."
            )

    def set_loading(self, loading: bool) -> None:
        self.refresh_button.setDisabled(loading)
        if loading:
            self.generated_label.setText("Collecte matérielle en cours…")

    def update_hardware(self, snapshot: HardwareSnapshot) -> None:
        cpu = snapshot.cpu
        self.cpu_name.setText(cpu.name)
        frequency = f"{cpu.frequency_mhz:.0f} MHz" if cpu.frequency_mhz is not None else "non disponible"
        temperature = f"{cpu.temperature_celsius:.1f} °C" if cpu.temperature_celsius is not None else "capteur non disponible"
        self.cpu_details.setText(
            f"{cpu.cores} cœur(s), {cpu.logical_cores} thread(s) · {format_percent(cpu.usage_percent)} · {frequency} · {temperature}"
        )
        memory = snapshot.memory
        self.memory_details.setText(
            f"Total {format_bytes(memory.total_bytes)} · utilisée {format_bytes(memory.used_bytes)} · "
            f"disponible {format_bytes(memory.available_bytes)} · {format_percent(memory.percent)}"
        )
        if snapshot.motherboard:
            board = snapshot.motherboard
            self.motherboard_details.setText(
                f"{board.manufacturer} {board.product} · version {board.version or 'non disponible'} · "
                f"série {board.serial_number or 'non disponible'}"
            )
        else:
            self.motherboard_details.setText("Non identifiée par WMI dans cette session")

        fill_table(
            self.gpu_table,
            [
                [
                    gpu.name,
                    format_percent(gpu.usage_percent),
                    f"{gpu.memory_used_mb:.0f} / {gpu.memory_total_mb:.0f} Mo"
                    if gpu.memory_used_mb is not None and gpu.memory_total_mb is not None
                    else "Non disponible",
                    f"{gpu.temperature_celsius:.1f} °C" if gpu.temperature_celsius is not None else "Non disponible",
                    gpu.driver_version or "Non disponible",
                ]
                for gpu in snapshot.gpus
            ],
        )
        fill_table(
            self.disk_table,
            [
                [disk.device, disk.mountpoint, disk.filesystem, format_bytes(disk.total_bytes), format_bytes(disk.used_bytes), format_bytes(disk.free_bytes)]
                for disk in snapshot.disks
            ],
        )
        fill_table(
            self.physical_disk_table,
            [
                [disk.model, disk.interface_type, format_bytes(disk.size_bytes), disk.serial_number, disk.status]
                for disk in snapshot.physical_disks
            ],
        )
        fill_table(
            self.temperature_table,
            [[temperature.name, f"{temperature.value_celsius:.1f} °C", temperature.source] for temperature in snapshot.temperatures],
        )
        fill_table(
            self.driver_table,
            [
                [driver.name, driver.provider, driver.version, driver.state, driver.start_mode, driver.path]
                for driver in snapshot.drivers
            ],
        )
        if snapshot.issues:
            self.issues_label.setText(
                "\n".join(f"[{issue.severity}] {issue.source} : {issue.message}" for issue in snapshot.issues)
            )
        else:
            self.issues_label.setText("Aucun avertissement de collecte matérielle")
        self.generated_label.setText(f"Collecte du {format_datetime(snapshot.generated_at)}")
        self.set_loading(False)
