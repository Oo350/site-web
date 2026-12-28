from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..models import PerformanceSnapshot
from ..system import format_bytes, format_datetime, format_percent
from .widgets import MetricCard, fill_table, make_table


class PerformanceWidget(QWidget):
    measure_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        header = QHBoxLayout()
        title = QLabel("Performances et optimisations")
        title.setObjectName("pageTitle")
        self.measure_button = QPushButton("Mesurer le CPU pendant 3 s")
        self.measure_button.clicked.connect(self.measure_requested.emit)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.measure_button)
        layout.addLayout(header)

        cards = QHBoxLayout()
        self.cpu_card = MetricCard("CPU")
        self.memory_card = MetricCard("Mémoire")
        self.gpu_card = MetricCard("GPU")
        self.disk_card = MetricCard("Disque")
        for card in (self.cpu_card, self.memory_card, self.gpu_card, self.disk_card):
            cards.addWidget(card)
        layout.addLayout(cards)

        note = QLabel(
            "Seuils de détection : CPU ≥ 85 %, mémoire ≥ 85 %, GPU ≥ 90 %. "
            "Les recommandations sont des propositions manuelles réversibles ; rien n'est modifié automatiquement."
        )
        note.setObjectName("subtitle")
        note.setWordWrap(True)
        layout.addWidget(note)

        self.bottleneck_table = make_table(["Composant", "Gravité", "Message", "Valeur"])
        layout.addWidget(QLabel("Goulots d'étranglement détectés"))
        layout.addWidget(self.bottleneck_table)
        self.recommendation_table = make_table(["Titre", "Description", "Action proposée", "Réversible", "Admin requis"])
        layout.addWidget(QLabel("Optimisations proposées"))
        layout.addWidget(self.recommendation_table, stretch=1)

        self.issues_label = QLabel("")
        self.issues_label.setObjectName("warning")
        self.issues_label.setWordWrap(True)
        layout.addWidget(self.issues_label)
        self.generated_label = QLabel("")
        self.generated_label.setObjectName("subtitle")
        layout.addWidget(self.generated_label)

    def set_measuring(self, measuring: bool) -> None:
        self.measure_button.setDisabled(measuring)
        if measuring:
            self.generated_label.setText("Mesure du processeur en cours pendant 3 secondes…")

    def update_live(self, snapshot: PerformanceSnapshot) -> None:
        self.cpu_card.set_metric(format_percent(snapshot.cpu_percent), "Mesure en direct")
        self.memory_card.set_metric(format_percent(snapshot.memory_percent), "Mémoire vive")
        self.gpu_card.set_metric(format_percent(snapshot.gpu_percent), "GPUtil si disponible")
        read_rate = format_bytes(snapshot.disk_read_bytes_per_sec)
        write_rate = format_bytes(snapshot.disk_write_bytes_per_sec)
        read_text = f"{read_rate}/s" if snapshot.disk_read_bytes_per_sec is not None else read_rate
        write_text = f"{write_rate}/s" if snapshot.disk_write_bytes_per_sec is not None else write_rate
        self.disk_card.set_metric(read_text, f"Écriture : {write_text}")
        self.generated_label.setText(f"Dernière mesure : {format_datetime(snapshot.generated_at)}")

    def update_performance(self, snapshot: PerformanceSnapshot) -> None:
        self.update_live(snapshot)
        fill_table(
            self.bottleneck_table,
            [
                [item.component, item.severity, item.message, format_percent(item.value_percent)]
                for item in snapshot.bottlenecks
            ],
        )
        fill_table(
            self.recommendation_table,
            [
                [item.title, item.description, item.action, "Oui" if item.reversible else "Non", "Oui" if item.requires_admin else "Non"]
                for item in snapshot.recommendations
            ],
        )
        if snapshot.issues:
            self.issues_label.setText(
                "\n".join(f"[{issue.severity}] {issue.source} : {issue.message}" for issue in snapshot.issues)
            )
        else:
            self.issues_label.setText("Aucun avertissement de performance")
        self.set_measuring(False)
