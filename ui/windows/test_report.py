from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QLineEdit,
)

import pyqtgraph as pg


REPORT_DISPLAY_FIELDS = [
    ("rfid_uuid", "RFID UUID", ""),
    ("battery", "Battery Percentage", "%"),
    ("pressure", "Relative Glove Pressure", "Pa"),
    ("temperature", "Temperature", "°C"),
    ("stage_description", "Current Stage Description", ""),
    ("test_result", "Current Test Result", ""),
    ("seal_pressure", "Seal Pressure", "kPa"),
    ("stbl_start", "Pressure at the beginning of Stabilising", "Pa"),
    ("stbl_end", "Pressure at the end of Stabilising", "Pa"),
    ("hold_start", "Pressure at the beginning of Hold", "Pa"),
    ("hold_end", "Pressure at the end of Hold", "Pa"),
    ("fill_time", "Filling Duration", "s"),
    ("stbl_time", "Stabilising Duration", "s"),
    ("hold_time", "Hold Duration", "s"),
    ("total_time", "Total Elapsed Time", "s"),
    ("tester_ids", "Tester IDs", ""),
    ("date_time", "Date/Time", ""),
    ("username", "Operator Username", ""),
    ("user_id", "Operator ID", ""),
    ("equipment_id", "Equipment ID", ""),
    ("port_num", "Port Number", ""),
]


class ReportFieldWidget(QWidget):
    def __init__(self, label_text, unit_text="", parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel(label_text)
        self.name_label.setObjectName("testFieldLabel")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_row = QWidget()
        value_row.setFixedWidth(300)
        value_layout = QHBoxLayout(value_row)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.setSpacing(6)
        value_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.value_input = QLineEdit("--")
        self.value_input.setObjectName("testFieldLine")
        self.value_input.setReadOnly(True)
        self.value_input.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.unit_label = QLabel(unit_text)
        self.unit_label.setObjectName("testFieldUnit")

        value_layout.addWidget(self.value_input)
        if unit_text:
            value_layout.addWidget(self.unit_label)

        layout.addWidget(self.name_label)
        layout.addWidget(value_row)

    def set_value(self, value):
        self.value_input.setText("--" if value in (None, "") else str(value))


class ReportGraphWidget(QWidget):
    def __init__(self, samples, parent=None):
        super().__init__(parent)
        self.setObjectName("reportGraphWidget")

        self.samples = list(samples or [])

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")

        title_layout = QHBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        title_label = QLabel("Graph")
        title_label.setObjectName("panelTitleLabel")

        title_layout.addWidget(title_label)
        title_layout.addStretch()

        layout.addWidget(title)
        content = QWidget()
        content.setObjectName("panelContent")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 12, 12, 12)
        content_layout.setSpacing(8)

        self.graph_widget = pg.PlotWidget()
        self.graph_widget.setObjectName("pressureGraph")
        self.graph_widget.setMinimumHeight(350)
        self.graph_widget.setBackground("#163C41")
        self.graph_widget.setLabel("left", "Pressure", units="Pa")
        self.graph_widget.setLabel("bottom", "Total time", units= "s")
        self.graph_widget.showGrid(x=True, y=True, alpha=0.25)
        self.graph_widget.setMouseEnabled(x=True, y=True)
        self.graph_widget.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)

        for axis_name in ("left", "bottom"):
            axis = self.graph_widget.getAxis(axis_name)
            axis.setPen("#DFF9FB")
            axis.setTextPen("#DFF9FB")

        self.graph_curve = self.graph_widget.plot(pen=pg.mkPen("#46C4D2", width=2))

        content_layout.addWidget(self.graph_widget)
        layout.addWidget(content)

        self._plot_graph()

    def _plot_graph(self):
        if not self.samples:
            self.graph_curve.clear()
            return

        x_values = list(range(len(self.samples)))
        self.graph_curve.setData(x_values, self.samples)

        if len(self.samples) > 1:
            self.graph_widget.setXRange(0, len(self.samples) - 1)


class TestReportWindow(QWidget):
    def __init__(self, report_data, parent=None):
        super().__init__(parent, Qt.WindowType.Window)

        self.report_data = report_data or {}
        self.report_values = self.report_data.get("report_values", {})
        self.graph_samples = self.report_data.get("graph_values", [])
        print(self.report_values)

        self.setWindowTitle("Test Report")
        self.resize(900, 650)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        scroll_content = QWidget()

        content_layout = QVBoxLayout(scroll_content)
        content_layout.setContentsMargins(16, 16, 16, 16)
        content_layout.setSpacing(12)

        title = QWidget()
        title.setObjectName("panelTitleBar")

        title_layout = QHBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        title_label = QLabel("Test Report")
        title_label.setObjectName("panelTitleLabel")

        title_layout.addWidget(title_label)
        title_layout.addStretch()

        layout.addWidget(title)

        for field_name, title_text, unit in REPORT_DISPLAY_FIELDS:
            field = ReportFieldWidget(title_text, unit)
            field.setObjectName("testFieldWidget")
            field.set_value(self.report_values.get(field_name))
            content_layout.addWidget(field)

        self.graph_widget = ReportGraphWidget(self.graph_samples)
        content_layout.addWidget(self.graph_widget)

        content_layout.addStretch()

        self.scroll_area.setWidget(scroll_content)
        layout.addWidget(self.scroll_area)