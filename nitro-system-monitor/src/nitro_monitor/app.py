from __future__ import annotations

import sys

import pyqtgraph as pg
from PySide6.QtWidgets import QApplication, QMessageBox

from . import __version__
from .ui.main_window import MainWindow
from .ui.theme import apply_dark_theme


def main() -> int:
    application = QApplication(sys.argv)
    application.setApplicationName("NITRO SYSTEM MONITOR")
    application.setApplicationVersion(__version__)
    application.setOrganizationName("NITRO")
    application.setStyle("Fusion")
    pg.setConfigOptions(antialias=True)
    apply_dark_theme(application)
    try:
        window = MainWindow()
    except Exception as exc:
        QMessageBox.critical(None, "NITRO SYSTEM MONITOR", f"Impossible de démarrer l'application : {exc}")
        return 1
    window.show()
    return application.exec()
