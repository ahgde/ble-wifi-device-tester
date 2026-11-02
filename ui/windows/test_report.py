from PySide6.QtCore import Qt, QBuffer, QByteArray, QIODevice
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QLineEdit,
    QPushButton,
    QMessageBox,
)
from PySide6.QtGui import QPainter, QPainterPath, QPen, QImage

from qasync import asyncSlot
import pyqtgraph as pg


REPORT_DISPLAY_FIELDS = [
    ("rfid", "RFID UUID", ""),
    ("battery", "Battery Percentage", "%"),
    ("pressure", "Pressure", "Pa"),
    ("temperature", "Temperature", "°C"),
    ("device_status", "Device Status", ""),
    ("test_status", "Test Result", ""),
    ("test_field_01", "Test Field 01", ""),
    ("test_field_02", "Test Field 02", ""),
    ("test_field_03", "Test Field 03", ""),
    ("test_field_04", "Test Field 04", ""),
    ("test_field_05", "Test Field 05", ""),
    ("test_field_06", "Test Field 06", ""),
    ("test_field_07", "Test Field 07", ""),
    ("test_field_08", "Test Field 08", ""),
    ("total_time", "Total Elapsed Time", "s"),
    ("tester_ids", "User IDs", ""),
    ("date_time", "Date/Time", ""),
    ("username", "Username", ""),
    ("user_id", "User ID", ""),
    ("equipment_id", "Equipment ID", ""),
    ("test_field_09", "Test Field 09", ""),
    ("report_serial", "Report ID", "")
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
        value_row.setObjectName("testFieldValueRow")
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
    def __init__(self, samples, sample_period = 500, parent=None):
        super().__init__(parent)
        self.setObjectName("testFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.samples = list(samples or [])
        self.sample_period = sample_period / 1000.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(2,2,2,2)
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
        self.graph_widget.setMouseEnabled(x=False, y=False)
        self.graph_widget.setObjectName("pressureGraph")
        self.graph_widget.setProperty("selected", False)
        self.graph_widget.setStyleSheet("")
        self._selected = False
        self.graph_widget.scene().sigMouseClicked.connect(self._on_graph_clicked)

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
        x_values = [index * self.sample_period for index in range(len(self.samples))]
        self.graph_curve.setData(x_values, self.samples)
        if len(self.samples) > 1:
            self.graph_widget.setXRange(0, (len(self.samples) - 1)*self.sample_period)

    def _on_graph_clicked(self, event):
        if not self.graph_widget.sceneBoundingRect().contains(event.scenePos()):
            return
        if not self._selected:
            self._selected = True
            self.graph_widget.setMouseEnabled(x=True, y=True)
        else:
            self._selected = False
            self.graph_widget.setMouseEnabled(x=False, y=False)
        self.graph_widget.setProperty("selected", self._selected)
        self.graph_widget.style().unpolish(self.graph_widget)
        self.graph_widget.style().polish(self.graph_widget)
        self.graph_widget.update()


class SignatureField(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("testFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(140)
        self.strokes = []
        self.current_stroke = None
        self.saved_signature = None
        self.read_only = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel("Signature")
        self.name_label.setObjectName("testFieldLabel")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.name_label)

        value_row = QWidget()
        value_row.setObjectName("testFieldValueRow")
        value_row.setFixedWidth(300)
        value_layout = QVBoxLayout(value_row)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.setSpacing(4)

        self.signature_canvas = QWidget()
        self.signature_canvas.setObjectName("signatureWidget")
        self.signature_canvas.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.signature_canvas.setFixedSize(200, 80)
        self.signature_canvas.setMouseTracking(True)
        self.signature_canvas.mousePressEvent = self._mouse_press
        self.signature_canvas.mouseMoveEvent = self._mouse_move
        self.signature_canvas.mouseReleaseEvent = self._mouse_release
        self.signature_canvas.paintEvent = self._paint_signature
        value_layout.addWidget(self.signature_canvas)

        self.clear_button = QPushButton("Clear Signature")
        self.clear_button.setObjectName("clearSignatureButton")
        self.clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_button.clicked.connect(self.clear_signature)
        value_layout.addWidget(self.clear_button, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(value_row)

    def has_signature(self):
        return bool(self.strokes or self.current_stroke or self.saved_signature)

    def clear_signature(self):
        if self.read_only:
            return
        self.strokes.clear()
        self.current_stroke = None
        self.saved_signature = None
        self.signature_canvas.update()

    def set_signature_png(self, signature):
        self.saved_signature = QImage.fromData(signature, "PNG") if signature else None
        self.signature_canvas.update()

    def set_read_only(self, read_only):
        self.read_only = read_only
        self.clear_button.setVisible(not read_only)
        self.signature_canvas.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, read_only)

    def _mouse_press(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.current_stroke = QPainterPath()
            self.current_stroke.moveTo(event.position())
            self.signature_canvas.update()

    def _mouse_move(self, event):
        if self.current_stroke is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.current_stroke.lineTo(event.position())
            self.signature_canvas.update()

    def _mouse_release(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.current_stroke is not None:
            self.current_stroke.lineTo(event.position())
            self.strokes.append(self.current_stroke)
            self.current_stroke = None
            self.signature_canvas.update()

    def _paint_signature(self, event):
        painter = QPainter(self.signature_canvas)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(Qt.GlobalColor.black, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            if self.saved_signature is not None:
                painter.drawImage(self.signature_canvas.rect(), self.saved_signature)
            for stroke in self.strokes:
                painter.drawPath(stroke)
            if self.current_stroke is not None:
                painter.drawPath(self.current_stroke)
        finally:
            painter.end()

    def signature_png(self):
        if not self.has_signature():
            return None
        image = self.signature_canvas.grab().toImage()
        buffer = QByteArray()
        device = QBuffer(buffer)
        device.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(device, "PNG")
        device.close()
        return bytes(buffer)


class TestReportWindow(QWidget):
    def __init__(self, report_data, session = None, read_only = False, report_database = None, parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.session = session
        self.read_only = read_only
        self.report_database = report_database
        self.report_data = report_data or {}
        self.fields = {}
        self.report_values = self.report_data.get("report_values", {})
        self.graph_samples = self.report_data.get("graph_values", [])
        self.graph_sample_period = self.report_data.get("sample_period", 500)

        self.setWindowTitle("Test Report")
        self.resize(640, 750)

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

        self.title = QWidget()
        self.title.setObjectName("panelTitleBar")
        self.title.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        title_layout = QHBoxLayout(self.title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        self.title_label = QLabel()
        self.title_label.setObjectName("panelTitleLabel")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.test_result_label = QLabel()
        self.test_result_label.setObjectName("panelTitleLabel")
        self.test_result_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)


        title_layout.addWidget(self.title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.test_result_label)

        layout.addWidget(self.title)

        layout.addWidget(self.title)

        for field_name, title_text, unit in REPORT_DISPLAY_FIELDS:
            field = ReportFieldWidget(title_text, unit)
            field.setObjectName("testFieldWidget")
            field.set_value(self.report_values.get(field_name))
            self.fields[field_name] = field
            content_layout.addWidget(field)

        self.graph_widget = ReportGraphWidget(self.graph_samples, self.graph_sample_period)
        content_layout.addWidget(self.graph_widget)
        self.signature_field = SignatureField()
        self.signature_field.set_signature_png(self.report_data.get("signature"))
        self.signature_field.set_read_only(self.read_only)
        content_layout.addWidget(self.signature_field)

        database_layout = QHBoxLayout()
        database_layout.setContentsMargins(20, 10, 20, 40)
        self.request_button = QPushButton("Request Report")
        self.request_button.setFixedWidth(150)
        self.request_button.clicked.connect(self._request_report)
        database_layout.addWidget(self.request_button)
        database_layout.addStretch()
        self.save_button = QPushButton("Save Report")
        self.save_button.setFixedWidth(150)
        self.save_button.clicked.connect(self._save_report)
        database_layout.addWidget(self.save_button)
        content_layout.addLayout(database_layout)
        self.request_button.setVisible(not self.read_only)
        self.save_button.setVisible(not self.read_only)
        self.scroll_area.setWidget(scroll_content)
        layout.addWidget(self.scroll_area)
        if self.session is not None:
            self.session.report_changed.connect(self.set_report_data)
        self._update_report_header()

    def _update_report_header(self):
        if self.read_only:
            device_name = self.report_data.get("device_name") or "Unknown device"
        else:
            device_name = self.session.name if self.session is not None else "Unknown device"
        self.title_label.setText(f"Report for {device_name}")
        result = self._get_test_result()
        if result == "fail":
            self.test_result_label.setText("Test Failed")
        elif result == "aborted":
            self.test_result_label.setText("Test Aborted")
        elif result == "pass":
            self.test_result_label.setText("Test Pass")
        else:
            self.test_result_label.setText("...")
        self.title.setProperty("result", result)
        self.title.style().unpolish(self.title)
        self.title.style().polish(self.title)
        self.title.update()

    def _get_test_result(self):
        status = self.report_values.get("test_status", "")
        if status == "Test_Pass":
            return "pass"
        elif status == "abort":
            return "aborted"
        elif status not in (
            None,
            "",
            "Standby",
            "New_test",
            "Ready for testing",
            "Test in Progress",
        ):
            return "fail"
        return "..."

    def _display_test_status(self, status):
        if status == "Test_Pass":
            return "Passed"
        if status == "abort":
            return "Aborted"
        if status in ("Test in Progress", "New_test", "Ready for testing"):
            return "In Progress"
        if status in (None, "", "Standby"):
            return "Idle"
        return "Failed"

    def _display_device_status(self, status):
        if status in (None, "", "Standby"):
            return "Idle"
        if status in ("Complete", "Test_Pass"):
            return "Complete"
        return "In Progress"

    def set_report_data(self, report_data):
        self.report_data = report_data or {}
        self.report_values = self.report_data.get("report_values", {})
        self.graph_samples = self.report_data.get("graph_values", [])
        self.graph_sample_period = self.report_data.get("sample_period", 500)
        for field_name, field in self.fields.items():
            value = self.report_values.get(field_name)
            if field_name == "test_status":
                value = self._display_test_status(value)
            elif field_name == "device_status":
                value = self._display_device_status(value)
            field.set_value(value)
        self.graph_widget.samples = list(self.graph_samples or [])
        self.graph_widget.sample_period = self.graph_sample_period / 1000.0
        self.graph_widget._plot_graph()
        self.signature_field.set_signature_png(self.report_data.get("signature"))
        self._update_report_header()

    @asyncSlot()
    async def _request_report(self):
        if self.session is None:
            QMessageBox.warning(self, "Request Report", "No device session is attached.")
            return
        self.request_button.setEnabled(False)
        try:
            await self.session.request_test_report()
        except Exception as error:
            QMessageBox.critical(self, "Request Failed", str(error))
        finally:
            self.request_button.setEnabled(True)

    @asyncSlot()
    async def _save_report(self):
        if self.session is None:
            QMessageBox.warning(self, "Save Report", "No device session is attached.")
            return
        if not self.report_data or not self.report_data.get("report_id"):
            QMessageBox.warning(self, "Save Report", "No report found to save.")
            return
        signature = self.signature_field.signature_png()
        if signature is None:
            QMessageBox.warning(self, "Signature", "Sign the report before saving.")
            return
        report = dict(self.report_data)
        report["signature"] = signature
        report_id = report["report_id"]
        overwrite = False
        new_report = False
        report_id = report["report_id"]
        if self.session.report_database.report_exists(report_id):
            dialog = QMessageBox(self)
            dialog.setWindowTitle("Report Already Exists")
            dialog.setText("A report already exists for this test. Create new report or overwrite existing report?")
            new_button = dialog.addButton("New Report", QMessageBox.ButtonRole.AcceptRole)
            overwrite_button = dialog.addButton("Overwrite", QMessageBox.ButtonRole.DestructiveRole)
            dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
            dialog.exec()
            clicked = dialog.clickedButton()
            if clicked is new_button:
                new_report = True
            elif clicked is overwrite_button:
                overwrite = True
            else:
                return
        self.save_button.setEnabled(False)
        try:
            saved = await self.session.save_test_report(report, overwrite=overwrite, new_report=new_report)
            if not saved:
                QMessageBox.warning(self, "Save Report", "The report could not be saved.")
                return
            self.report_data["report_id"] = saved
            QMessageBox.information(self, "Save Report", "The report was saved successfully.")
        finally:
            self.save_button.setEnabled(True)