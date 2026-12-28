from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..models import DiagnosticsSnapshot
from ..system import format_bytes, format_datetime, format_percent
from .widgets import fill_table, make_table


class DiagnosticsWidget(QWidget):
    refresh_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 14)
        header = QHBoxLayout()
        title = QLabel("Diagnostic Windows")
        title.setObjectName("pageTitle")
        self.refresh_button = QPushButton("Actualiser les diagnostics")
        self.refresh_button.clicked.connect(self.refresh_requested.emit)
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.refresh_button)
        layout.addLayout(header)

        self.summary_label = QLabel("Les événements et les processus seront chargés avec le rapport complet.")
        self.summary_label.setObjectName("subtitle")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)
        note = QLabel(
            "Les pilotes signalés sont des indices heuristiques à vérifier, pas une preuve de causalité. "
            "La lecture de certains journaux peut être limitée sans droits administrateur."
        )
        note.setObjectName("warning")
        note.setWordWrap(True)
        layout.addWidget(note)

        self.tabs = QTabWidget()
        self.events_table = make_table(["Date", "Journal", "Source", "ID", "Niveau", "Message"])
        self.risks_table = make_table(["Pilote", "Gravité", "Indice", "IDs d'événements"])
        self.cpu_process_table = make_table(["PID", "Nom", "CPU", "Mémoire", "RAM", "État"])
        self.memory_process_table = make_table(["PID", "Nom", "CPU", "Mémoire", "RAM", "État"])
        self.tabs.addTab(self._table_tab("Événements Windows", self.events_table), "Événements")
        self.tabs.addTab(self._table_tab("Pilotes à vérifier", self.risks_table), "Pilotes à vérifier")
        self.tabs.addTab(self._table_tab("Processus CPU", self.cpu_process_table), "Processus CPU")
        self.tabs.addTab(self._table_tab("Processus mémoire", self.memory_process_table), "Processus mémoire")
        layout.addWidget(self.tabs, stretch=1)

        self.issues_label = QLabel("")
        self.issues_label.setObjectName("warning")
        self.issues_label.setWordWrap(True)
        layout.addWidget(self.issues_label)
        self.generated_label = QLabel("")
        self.generated_label.setObjectName("subtitle")
        layout.addWidget(self.generated_label)

    @staticmethod
    def _table_tab(title: str, table) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        label = QLabel(title)
        label.setObjectName("subtitle")
        layout.addWidget(label)
        layout.addWidget(table)
        return widget

    def set_loading(self, loading: bool) -> None:
        self.refresh_button.setDisabled(loading)
        if loading:
            self.generated_label.setText("Lecture des événements et des processus en cours…")

    def update_diagnostics(self, snapshot: DiagnosticsSnapshot) -> None:
        self.summary_label.setText(
            f"{snapshot.error_count} erreur(s)/critique(s) · {snapshot.warning_count} avertissement(s) · "
            f"{len(snapshot.events)} événement(s) récupéré(s)"
        )
        fill_table(
            self.events_table,
            [
                [
                    format_datetime(event.time_generated),
                    event.log_name,
                    event.source,
                    event.event_id if event.event_id is not None else "—",
                    event.level,
                    event.message,
                ]
                for event in snapshot.events
            ],
        )
        fill_table(
            self.risks_table,
            [
                [risk.driver_name, risk.severity, risk.reason, ", ".join(str(value) for value in risk.event_ids) or "—"]
                for risk in snapshot.driver_risks
            ],
        )
        headers = [
            [process.pid, process.name, format_percent(process.cpu_percent), format_percent(process.memory_percent), format_bytes(process.memory_bytes), process.status]
            for process in snapshot.processes
        ]
        fill_table(self.cpu_process_table, headers)
        fill_table(
            self.memory_process_table,
            [
                [process.pid, process.name, format_percent(process.cpu_percent), format_percent(process.memory_percent), format_bytes(process.memory_bytes), process.status]
                for process in snapshot.memory_processes
            ],
        )
        if snapshot.issues:
            self.issues_label.setText(
                "\n".join(f"[{issue.severity}] {issue.source} : {issue.message}" for issue in snapshot.issues)
            )
        else:
            self.issues_label.setText("Aucun avertissement de diagnostic")
        self.generated_label.setText(f"Diagnostic du {format_datetime(snapshot.generated_at)}")
        self.set_loading(False)
