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
from PySide6.QtGui import QIcon
from PySide6.QtCharts import QChart, QChartView, QLineSeries

from datetime import datetime
from qasync import asyncSlot
from ui.windows.parameter_window import ParametersWindow
from ui.windows.configure_window import ConfigureWindow
from ui.windows.wifi_window import WifiWindow

TEST_PARAMETER_DEFAULTS = {
    "6e01": "500.0",
    "6e02": "25",
    "6e03": "60",
    "6e04": "30",
    "6e05": "150.0",
    "6e06": "100.0",
    "6e07": "120",
    "6e09": "TEST_USER_1",
    "6e0a": "USER_01",
    "6e0b": "EQUIP_01",
    "6e0c": "1",
}

class TestFieldWidget(QWidget):
    def __init__(self, label_text, unit_text="", parent=None):
        super().__init__(parent)
        self.setObjectName("testFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.name_label = QLabel(label_text)
        self.name_label.setObjectName("testFieldLabel")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_row = QWidget()
        value_row.setObjectName("testFieldValueRow")
        value_layout = QHBoxLayout(value_row)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.setSpacing(0)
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
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setProperty("testResult", "ready")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.test_status_button = QPushButton("Test Status: Idle")
        self.test_status_button.setObjectName("testStatusButton")
        self.test_status_button.setEnabled(False)

        self.device_status_button = QPushButton("Device Status: Idle")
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
        if status in ("Standby", None, ""):
            status_text = "Idle"
        elif status == "New_test":
            status_text = "Ready"
        elif status == "Test_Pass":
            status_text = "Passed"
        elif status == "Test in Progress":
            status_text = "In Progress"
        elif status == "abort":
            status_text = "Aborted"
        elif status == "Ready for testing":
            status_text = "Ready"
        else:
            status_text = "Failed"
        self.test_status_button.setText(f"Test Status: {status_text}")
        if status == "Test_Pass":
            result = "pass"
        elif status == "abort":
            result = "aborted"
        elif status in ("Ready for testing", "Standby", "New_test"):
            result = "ready"
        elif status == "Test in Progress":
            result = "pending"
        elif status in (None, ""):
            result = "ready"
        else:
            result = "fail"
        self.setProperty("testResult", result)
        self._refresh_style(self)

    def set_device_status(self, status):
        if status in ("Standby", None, ""):
            status_text = "Idle"
        elif status in ("Complete", "Test_Pass"):
            status_text = "Completed"
        else:
            status_text = "In Progress"

        text = status_text if status_text not in (None, "") else "--"
        self.device_status_button.setText(f"Device Status: {text}")

    def _refresh_style(self, widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


class TestPage(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setObjectName("testPage")
        self.session = session
        self._report_window = None
        self._parameters_window = None
        self._wifi_window = None
        self._configure_window = None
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

        title_label = QLabel(f"{session.name}")
        title_label.setObjectName("panelTitleLabel")

        self.new_test_button = QPushButton("Start Test")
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

        self.set_wifi_button = QPushButton()
        self.set_wifi_button.setIcon(QIcon.fromTheme(QIcon.ThemeIcon.NetworkWireless))
        self.set_wifi_button.setObjectName("setWifiButton")
        self.set_wifi_button.clicked.connect(self._toggle_wifi_window)

        self.set_configure_button = QPushButton("Configure Device")
        self.set_configure_button.setObjectName("setParametersButton")
        self.set_configure_button.clicked.connect(self._toggle_configure_window)

        title_layout.addWidget(self.new_test_button)
        title_layout.addWidget(self.abort_test_button)
        title_layout.addStretch()
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        title_layout.addWidget(self.set_wifi_button)
        title_layout.addWidget(self.set_configure_button)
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
        self.test_field_01_field = TestFieldWidget("Test Field 01", "")
        self.temperature_field = TestFieldWidget("Temperature", "\u00b0C")

        for field in (self.pressure_field, self.test_field_01_field, self.temperature_field):
            field.setMinimumSize(180, 90)
            top_layout.addWidget(field)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        test_fields_layout = QGridLayout()
        test_fields_layout.setObjectName("testFieldsLayout")
        test_fields_layout.setSpacing(8)

        self.test_field_04_field = TestFieldWidget("Test Field 04", "")
        self.test_field_02_field = TestFieldWidget("Test Field 02", "")
        self.test_field_05_field = TestFieldWidget("Test Field 05", "")
        self.test_field_03_field = TestFieldWidget("Test Field 03", "")
        self.test_field_08_field = TestFieldWidget("Test Field 08", "")
        self.test_field_07_field = TestFieldWidget("Test Field 07", "")
        self.test_field_06_field = TestFieldWidget("Test Field 06", "")
        self.total_time_field = TestFieldWidget("Total Time", "s")
        self.test_field_09_field = TestFieldWidget("Test Field 09", "")

        grid_fields = [
            (self.test_field_04_field, 0, 0),
            (self.test_field_02_field, 0, 1),
            (self.test_field_06_field, 0, 2),

            (self.test_field_05_field, 1, 0),
            (self.test_field_03_field, 1, 1),
            (self.total_time_field, 1, 2),

            (self.test_field_08_field, 2, 0),
            (self.test_field_07_field, 2, 1),
            (self.test_field_09_field, 2, 2)
        ]

        for field, row, col in grid_fields:
            field.setMinimumSize(130, 65)
            field.setProperty("compact", True)
            test_fields_layout.addWidget(field, row, col)

        self.test_status_widget = TestStatusWidget()
        self.test_status_widget.setMaximumWidth(450)
        self.test_status_widget.setMinimumWidth(360)
        self.test_status_widget.report_requested.connect(self._open_test_report)

        bottom_layout.addLayout(test_fields_layout)
        bottom_layout.addWidget(self.test_status_widget)

        self.live_data_widget = QWidget()
        live_data_layout = QVBoxLayout(self.live_data_widget)
        live_data_layout.setContentsMargins(0, 0, 0, 0)
        live_data_layout.setSpacing(12)
        live_data_layout.addLayout(top_layout)
        live_data_layout.addLayout(bottom_layout)

        main_layout.addWidget(self.live_data_widget)

        main_layout.addStretch()
        layout.addWidget(content)
        
        self.session.session_changed.connect(self._refresh_buttons)
        self.session.parameters_sent_changed.connect(lambda value: self._refresh_buttons())
        self.session.test_data_updated.connect(self._on_test_data_updated)
        self.session.status_updated.connect(self._on_status_updated)
        self.session.test_ready_changed.connect(lambda value: self._refresh_buttons())
        self.session.configuration_saved.connect(lambda values: self._refresh_buttons())
        self._refresh_buttons()
        self.session.messagebox.connect(self._show_messagebox)

    def _on_test_data_updated(self, data):
        self.pressure_field.set_value(data.get("pressure"))
        self.test_field_01_field.set_value(data.get("test_field_01"))
        self.temperature_field.set_value(data.get("temperature"))

        self.test_field_04_field.set_value(data.get("test_field_04"))
        self.test_field_02_field.set_value(data.get("test_field_02"))
        self.test_field_05_field.set_value(data.get("test_field_05"))
        self.test_field_03_field.set_value(data.get("test_field_03"))
        self.test_field_08_field.set_value(data.get("test_field_08"))
        self.test_field_07_field.set_value(data.get("test_field_07"))

        self.test_field_06_field.set_value(data.get("test_field_06"))
        self.total_time_field.set_value(data.get("total_time"))

        pressure = data.get("pressure")
        test_field_02 = data.get("test_field_02")
        if pressure is not None and test_field_02 not in (None, "0.00"):
            try:
                test_field_09 = round(float(test_field_02) - float(pressure), 2)
                self.test_field_09_field.set_value(test_field_09)
            except (TypeError, ValueError):
                self.test_field_09_field.set_value(None)
        else:
            self.test_field_09_field.set_value(None)

    def _on_status_updated(self, test_status, device_status):
        self.test_status_widget.set_test_status(test_status)
        self.test_status_widget.set_device_status(device_status)

    def _refresh_buttons(self):
        running = self.session._test_running
        connected = self.session.has_transport()
        self.set_wifi_button.setVisible(self.session.has_ble())
        self.set_wifi_button.setEnabled(connected and not running)
        self.new_test_button.setEnabled(connected and not running)
        self.set_configure_button.setEnabled(connected and not running)
        self.set_parameters_button.setEnabled(connected and not running)
        self.test_status_widget.view_report_button.setEnabled(connected and not running)
        
        self.abort_test_button.setVisible(running)
        self.abort_test_button.setEnabled(running)

    def _save_parameters(self):
        values = TEST_PARAMETER_DEFAULTS.copy()
        values["6e08"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.session.save_parameters(values)

    @asyncSlot()
    async def _start_new_test(self):
        if self.session.has_saved_parameters():
            try:
                try:
                    await self.session._send_test_parameters()
                except Exception as error:
                    QMessageBox.critical(self, "Failed to send parameters", str(error))
                    return
                await self.session.start_new_test()
                if not self._has_test_been_active:
                    self._has_test_been_active = True
            except Exception as error:
                self.new_test_button.setText("Start Test")
                QMessageBox.critical(self, "Test failed to start", str(error))
        else:
            reply = QMessageBox.question(self,
                                        "No saved parameters",
                                        f"No saved test parameters found. Would you like to start the test using default test parameters?\n\n\n"
                                        f"Defaults:\n"
                                        f"PARAMETER_01:       500.0\n"
                                        f"PARAMETER_02:       25\n"
                                        f"PARAMETER_03:       60\n"
                                        f"PARAMETER_04:       30\n"
                                        f"PARAMETER_05:       150.0\n"
                                        f"PARAMETER_06:       100.0\n"
                                        f"PARAMETER_07:       120\n"
                                        f"PARAMETER_09:       TEST_USER_1\n"
                                        f"PARAMETER_10:       USER_01\n"
                                        f"PARAMETER_11:       EQUIP_01\n"
                                        f"PARAMETER_12:       1\n\n",
                                        QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                try:
                    self._save_parameters()
                    await self.session._send_test_parameters()
                    await self.session.start_new_test()
                    if not self._has_test_been_active:
                        self._has_test_been_active = True
                except Exception as error:
                    self.new_test_button.setText("Start Test")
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
    async def _send_configuration(self):
        try:
            await self.session._send_configuration()
        except Exception as error:
            QMessageBox.critical(self, "Failed to send configuration", str(error))

    def _open_test_report(self):
        from ui.windows.test_report import TestReportWindow
        report_data = self.session.latest_report or {}
        if "report_values" not in report_data:
            report_data = {
                "report_values": report_data,
                "graph_values": self.session.latest_graph,
                "sample_period": self.session.latest_graph_sample_period or 500,}
        self._report_window = TestReportWindow(report_data, session=self.session)
        self._report_window.show()

    def _toggle_parameters_window(self):
        if self._parameters_window is None:
            self._parameters_window = ParametersWindow(self.session, self.set_parameters_button)
        self._parameters_window.toggle()

    @asyncSlot()
    async def _toggle_configure_window(self):
        if self._configure_window is None:
            self._configure_window = ConfigureWindow(self.session, self.set_configure_button)
        if self.session.has_ble():
            await self.session._ble_read_configuration()
        if self.session.has_wss():
            await self.session._wss_request_configuration()
        self._configure_window.toggle()

    def _toggle_wifi_window(self):
        if self._wifi_window is None:
            self._wifi_window = WifiWindow(self.session, self.set_wifi_button)
        self._wifi_window.toggle()

    def _show_messagebox(self, title, message):
        self._message_box = QMessageBox(self)
        self._message_box.setIcon(QMessageBox.Icon.Information)
        self._message_box.setWindowTitle(title)
        self._message_box.setText(message)
        self._message_box.show()