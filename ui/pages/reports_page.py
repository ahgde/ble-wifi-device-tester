from PySide6.QtWidgets import (
    QPushButton,
    QLabel,
    QVBoxLayout,
    QWidget,
)

class ReportsPage(QWidget):
    def __init__(self, reports_window=None, parent=None):
        super().__init__(parent)
        self.reports_window = reports_window
        if self.reports_window is not None:
            self.reports_window.hide()
        self.setObjectName("reportsPage")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        view_reports_button = QPushButton("View Reports")
        view_reports_button.setFixedHeight(60)
        view_reports_button.clicked.connect(self._toggle_reports_window)
        layout.addWidget(view_reports_button)

    def _toggle_reports_window(self):
        if self.reports_window is None:
            return
        self.reports_window.show()
        self.reports_window.raise_()
        self.reports_window.activateWindow()