DARK_STYLESHEET = """
QWidget {
    background-color: #101722;
    color: #e6edf7;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QFrame#metricCard, QFrame#panel {
    background-color: #17222f;
    border: 1px solid #263748;
    border-radius: 8px;
}
QLabel#cardTitle { color: #8fa9c4; font-size: 11px; font-weight: 600; }
QLabel#cardValue { color: #f2f7fc; font-size: 25px; font-weight: 700; }
QLabel#cardDetail { color: #9db1c7; font-size: 11px; }
QLabel#pageTitle { color: #f2f7fc; font-size: 22px; font-weight: 700; }
QLabel#subtitle { color: #9db1c7; }
QLabel#warning { color: #f2c14e; }
QPushButton {
    background-color: #1f6feb;
    color: white;
    border: 1px solid #2d7ff0;
    border-radius: 5px;
    padding: 7px 13px;
    font-weight: 600;
}
QPushButton:hover { background-color: #2d7ff0; }
QPushButton:pressed { background-color: #1857b5; }
QPushButton:disabled { background-color: #334455; border-color: #445566; color: #9aaaba; }
QPushButton#secondary {
    background-color: #263648;
    border-color: #3b5066;
}
QTabWidget::pane { border: 1px solid #2b3d50; background: #121c28; }
QTabBar::tab {
    background: #17222f;
    color: #b8c7d8;
    padding: 10px 16px;
    border: 1px solid #2b3d50;
}
QTabBar::tab:selected { background: #1f6feb; color: white; }
QTableWidget, QTableView, QTreeView {
    background-color: #121c28;
    alternate-background-color: #17222f;
    color: #e6edf7;
    gridline-color: #2b3d50;
    border: 1px solid #2b3d50;
}
QHeaderView::section {
    background-color: #223245;
    color: #dce8f5;
    padding: 6px;
    border: 1px solid #2b3d50;
    font-weight: 600;
}
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: #121c28;
    color: #e6edf7;
    border: 1px solid #34495e;
    padding: 5px;
}
QStatusBar { background-color: #17222f; color: #b8c7d8; }
QMenuBar, QMenu { background-color: #17222f; color: #e6edf7; }
QMenuBar::item:selected, QMenu::item:selected { background-color: #1f6feb; }
QScrollArea { border: none; }
QToolTip { background-color: #223245; color: #ffffff; border: 1px solid #3b5066; }
"""


def apply_dark_theme(application) -> None:
    application.setStyleSheet(DARK_STYLESHEET)
