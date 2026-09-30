from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCharts import QChart, QChartView, QLineSeries

from qasync import asyncSlot
from ui.windows.parameters import ParametersWindow

class TestFieldWidget(QWidget):
    def __init__(self, label_text, unit_text="", parent=None):
        super().__init__(parent)
        self.setObjectName("testFieldWidget")
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel(label_text)
        self.name_label.setObjectName("testFieldLabel")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_row = QWidget()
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


class TestStatusWidget(QWidget):
    report_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("testStatusWidget")
        self.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground,
            True,
        )
        self.setProperty("testResult", "pending")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.test_status_button = QPushButton("Test Status: --")
        self.test_status_button.setObjectName("testStatusButton")
        self.test_status_button.setEnabled(False)

        self.device_status_button = QPushButton("Device Status: --")
        self.device_status_button.setObjectName("deviceStatusButton")
        self.device_status_button.setEnabled(False)

        self.view_report_button = QPushButton("View Test Report")
        self.view_report_button.setObjectName("viewReportButton")
        self.view_report_button.clicked.connect(self.report_requested.emit)

        layout.addWidget(self.test_status_button)
        layout.addWidget(self.device_status_button)
        layout.addStretch()
        layout.addWidget(self.view_report_button)

    def set_test_status(self, status):
        text = status if status not in (None, "") else "NOT RUNNING"
        self.test_status_button.setText(f"Test Status: {text}")

        normalized = str(status).strip().upper() if status else ""
        if normalized == "PASS":
            result = "pass"
        elif normalized == "FAIL":
            result = "fail"
        else:
            result = "pending"

        self.setProperty("testResult", result)
        self._refresh_style(self)

    def set_device_status(self, status):
        text = status if status not in (None, "") else "--"
        self.device_status_button.setText(f"Device Status: {text}")

    def _refresh_style(self, widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()

    def set_report_enabled(self, enabled):
        self.view_report_button.setEnabled(enabled)

class TestPage(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setObjectName("testPage")
        self.session = session
        self._report_window = None
        self._parameters_window = None
        self._test_active = False
        self._has_test_been_active = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")
        title_layout = QHBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        title_label = QLabel("Test")
        title_label.setObjectName("panelTitleLabel")

        self.new_test_button = QPushButton("New Test")
        self.new_test_button.setObjectName("newTestButton")
        self.new_test_button.setEnabled(False)
        self.new_test_button.clicked.connect(self._start_new_test)

        self.abort_test_button = QPushButton("Abort Test")
        self.abort_test_button.setObjectName("abortTestButton")
        self.abort_test_button.setVisible(False)
        self.abort_test_button.clicked.connect(self._abort_test)

        self.set_parameters_button = QPushButton("Set Parameters")
        self.set_parameters_button.setObjectName("setParametersButton")
        self.set_parameters_button.clicked.connect(self._toggle_parameters_window)

        self.send_configuration_button = QPushButton("Send Configuration")
        self.send_configuration_button.setObjectName("sendConfigurationButton")
        self.send_configuration_button.setEnabled(bool(session.get_configuration()))
        self.send_configuration_button.clicked.connect(self._send_configuration)

        self.send_parameters_button = QPushButton("Send Test Parameters")
        self.send_parameters_button.setObjectName("sendParametersButton")
        self.send_parameters_button.setEnabled(False)
        self.send_parameters_button.clicked.connect(self._send_parameters)

        title_layout.addWidget(self.new_test_button)
        title_layout.addWidget(self.abort_test_button)
        title_layout.addStretch()
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.send_configuration_button)
        title_layout.addWidget(self.send_parameters_button)
        title_layout.addWidget(self.set_parameters_button)
        layout.addWidget(title)

        content = QWidget()
        content.setObjectName("panelContent")
        main_layout = QVBoxLayout(content)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        top_layout = QHBoxLayout()
        top_layout.setSpacing(12)

        self.pressure_field = TestFieldWidget("Pressure", "Pa")
        self.seal_pressure_field = TestFieldWidget("Seal Pressure", "kPa")
        self.temperature_field = TestFieldWidget("Temperature", "\u00b0C")

        for field in (self.pressure_field, self.seal_pressure_field, self.temperature_field):
            field.setMinimumSize(180, 90)
            top_layout.addWidget(field)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        hold_stable_layout = QGridLayout()
        hold_stable_layout.setSpacing(8)

        self.hold_start_field = TestFieldWidget("Hold Start", "Pa")
        self.stbl_start_field = TestFieldWidget("Stbl Start", "Pa")
        self.hold_end_field = TestFieldWidget("Hold End", "Pa")
        self.stbl_end_field = TestFieldWidget("Stbl End", "Pa")
        self.hold_time_field = TestFieldWidget("Hold Time", "s")
        self.stbl_time_field = TestFieldWidget("Stbl Time", "s")

        grid_fields = [
            (self.hold_start_field, 0, 0),
            (self.stbl_start_field, 0, 1),
            (self.hold_end_field, 1, 0),
            (self.stbl_end_field, 1, 1),
            (self.hold_time_field, 2, 0),
            (self.stbl_time_field, 2, 1),
        ]

        for field, row, col in grid_fields:
            field.setMinimumSize(130, 65)
            hold_stable_layout.addWidget(field, row, col)

        time_layout = QVBoxLayout()
        time_layout.setSpacing(8)

        self.fill_time_field = TestFieldWidget("Fill Time", "s")
        self.total_time_field = TestFieldWidget("Total Time", "s")
        self.delta_p_field = TestFieldWidget("Delta P", "Pa")

        for field in (self.fill_time_field, self.total_time_field, self.delta_p_field):
            field.setMinimumSize(170, 65)
            time_layout.addWidget(field)

        self.test_status_widget = TestStatusWidget()
        self.test_status_widget.setMaximumWidth(450)
        self.test_status_widget.setMinimumWidth(360)
        self.test_status_widget.report_requested.connect(self._open_test_report)

        bottom_layout.addLayout(hold_stable_layout)
        bottom_layout.addLayout(time_layout)
        bottom_layout.addWidget(self.test_status_widget)

        self.live_data_widget = QWidget()
        live_data_layout = QVBoxLayout(self.live_data_widget)
        live_data_layout.setContentsMargins(0, 0, 0, 0)
        live_data_layout.setSpacing(12)
        live_data_layout.addLayout(top_layout)
        live_data_layout.addLayout(bottom_layout)
        self.live_data_widget.setVisible(False)

        self.waiting_label = QLabel("No test currently running.")
        self.waiting_label.setObjectName("panelStatusLabel")
        self.waiting_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.live_data_widget.setVisible(False)

        main_layout.addWidget(self.live_data_widget)
        main_layout.addWidget(self.waiting_label)
        main_layout.addStretch()
        layout.addWidget(content)
        
        self.session.session_changed.connect(self._refresh_buttons)
        self.session.parameters_sent_changed.connect(lambda value: self._refresh_buttons())
        self.session.test_data_updated.connect(self._on_test_data_updated)
        self.session.test_ready_changed.connect(lambda value: self._refresh_buttons())
        self.session.configuration_saved.connect(lambda values: self._refresh_buttons())
        self._refresh_buttons()
        self.session.messagebox.connect(self._show_messagebox)

    def _on_test_data_updated(self, data):
        self.pressure_field.set_value(data.get("pressure"))
        self.seal_pressure_field.set_value(data.get("seal_pressure"))
        self.temperature_field.set_value(data.get("temperature"))

        self.hold_start_field.set_value(data.get("hold_start"))
        self.stbl_start_field.set_value(data.get("stbl_start"))
        self.hold_end_field.set_value(data.get("hold_end"))
        self.stbl_end_field.set_value(data.get("stbl_end"))
        self.hold_time_field.set_value(data.get("hold_time"))
        self.stbl_time_field.set_value(data.get("stbl_time"))

        self.fill_time_field.set_value(data.get("fill_time"))
        self.total_time_field.set_value(data.get("total_time"))

        pressure = data.get("pressure")
        stbl_start = data.get("stbl_start")
        if pressure is not None and stbl_start is not None:
            try:
                delta_p = float(stbl_start) - float(pressure)
                self.delta_p_field.set_value(delta_p)
            except (TypeError, ValueError):
                self.delta_p_field.set_value(None)
        else:
            self.delta_p_field.set_value(None)

        self.test_status_widget.set_test_status(data.get("test_status"))
        self.test_status_widget.set_device_status(data.get("device_status"))

    def _refresh_buttons(self):
        connected = self.session.has_ble()
        running = self.session._test_running
        parameters_saved = self.session.has_saved_parameters()
        configuration_saved = bool(self.session.get_configuration())
        parameters_sent = self.session._parameters_sent
        self.send_configuration_button.setEnabled(configuration_saved and not running)
        self.send_parameters_button.setEnabled(parameters_saved and not running)
        self.new_test_button.setEnabled(parameters_sent and not running)
        self.abort_test_button.setVisible(running)
        self.abort_test_button.setEnabled(running)
        self.test_status_widget.set_report_enabled(not running)

    @asyncSlot()
    async def _start_new_test(self):
        try:
            await self.session.start_new_test()
            if not self._has_test_been_active:
                self._has_test_been_active = True
                self.live_data_widget.setVisible(True)
                self.waiting_label.setVisible(False)
        except Exception as error:
            self.new_test_button.setText("New Test")
            QMessageBox.critical(self, "Test failed to start", str(error))

    @asyncSlot()
    async def _abort_test(self):
        try:
            aborted = await self.session.abort_test()
            if aborted:
                self._test_active = False
        except Exception as error:
            QMessageBox.critical(self, "Test couldn't be aborted.", str(error))
        finally:
            self._refresh_buttons()

    @asyncSlot()
    async def _send_parameters(self):
        try:
            await self.session._send_test_parameters()
        except Exception as error:
            QMessageBox.critical(self, "Failed to send parameters", str(error))

    @asyncSlot()
    async def _send_configuration(self):
        try:
            await self.session._send_configuration()
        except Exception as error:
            QMessageBox.critical(self, "Failed to send configuration", str(error))

    @asyncSlot()
    async def _open_test_report(self):
        try:
            report_data = await self.session.request_test_report()
            if report_data is None:
                return
            from ui.windows.test_report import TestReportWindow
            self._report_window = TestReportWindow(report_data)
            self._report_window.show()

        except Exception as error:
            print(f"Failed to request test report: {error}")

    def _toggle_parameters_window(self):
        if self._parameters_window is None:
            self._parameters_window = ParametersWindow(self.session, self.set_parameters_button)
        self._parameters_window.toggle()

    def _show_messagebox(self, title, message):
        self._message_box = QMessageBox(self)
        self._message_box.setIcon(QMessageBox.Icon.Information)
        self._message_box.setWindowTitle(title)
        self._message_box.setText(message)
        self._message_box.show()