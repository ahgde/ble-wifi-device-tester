from PySide6.QtWidgets import (
    QPushButton,
    QLabel,
    QVBoxLayout,
    QWidget,
    QHBoxLayout,
)

class ReportsPage(QWidget):
    def __init__(self, reports_window=None, log_window=None, parent=None):
        super().__init__(parent)
        self.reports_window = reports_window
        self.log_window = log_window
        if self.log_window is not None:
            self.log_window.hide()
        if self.reports_window is not None:
            self.reports_window.hide()
        self.setObjectName("reportsPage")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6,0,6,6)
        layout.setSpacing(0)
        button_layout = QHBoxLayout()
        view_reports_button = QPushButton("View Reports")
        view_reports_button.setFixedHeight(60)
        view_reports_button.clicked.connect(self._toggle_reports_window)
        view_logs_button = QPushButton("Open Logs")
        view_logs_button.setFixedSize(100,60)
        view_logs_button.clicked.connect(self._toggle_log_window)
        button_layout.addWidget(view_reports_button)
        button_layout.addSpacing(10)
        button_layout.addWidget(view_logs_button)
        layout.addLayout(button_layout)

    def _toggle_reports_window(self):
        if self.reports_window is None:
            return
        self.reports_window.show()
        self.reports_window.raise_()
        self.reports_window.activateWindow()

    def _toggle_log_window(self):
        if self.log_window is None:
            return
        self.log_window.show()
        self.log_window.raise_()
        self.log_window.activateWindow()