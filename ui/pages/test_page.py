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

SAFE_TEST_PARAMETERS = {
    "6e01": "50.0",
    "6e02": "25",
    "6e03": "30",
    "6e04": "30",
    "6e05": "120.0",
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

        self.status_01_button = QPushButton("Ready")
        self.status_01_button.setObjectName("deviceStatusButton")
        self.status_01_button.setEnabled(False)
        self.status_01_button.setVisible(False)
        self.status_01_button.setFixedSize(75,30)

        self.view_report_button = QPushButton("View Test Report")
        self.view_report_button.setObjectName("viewReportButton")
        self.view_report_button.clicked.connect(self.report_requested.emit)

        layout.addWidget(self.test_status_button)
        layout.addWidget(self.device_status_button)
        layout.addStretch()
        layout.addWidget(self.status_01_button)
        layout.addWidget(self.view_report_button)

    def set_test_status(self, status):
        if status in ("Result 05", None):
            status_text = "Idle"
        elif status == "Result 06":
            status_text = "Ready"
        elif status == "Result 01":
            status_text = "Passed"
        elif status == "Result 04":
            status_text = "In Progress"
        elif status == "Result 03":
            status_text = "Aborted"
        elif status == "Result 02":
            status_text = "Failed"
        else:
            status_text = "Active" if status else "Idle"
        self.test_status_button.setText(f"Test Status: {status_text}")
        if status == "Result 01":
            result = "pass"
        elif status == "Result 03":
            result = "aborted"
        elif status == "Result 02":
            result = "fail"
        elif status in ("Result 05", "Result 06"):
            result = "ready"
        elif status == "Result 04":
            result = "pending"
        else:
            result = "ready"
        self.setProperty("testResult", result)
        self._refresh_style(self)

    def set_device_status(self, status):
        if status in ("Status 05", None):
            status_text = "Idle"
        elif status in ("Status 01", "Status 02", "Status 03"):
            status_text = "Active"
        elif status == "Status 04":
            status_text = "Completed"
        elif status == "Status 06":
            status_text = "Failed"
        else:
            status_text = "Active" if status else "Idle"

        text = status_text if status_text not in (None, "") else "--"
        self.device_status_button.setText(f"Device Status: {text}")

    def set_status_01(self, status):
        if status == True:
            self.status_01_button.setVisible(True)
        else:
            self.status_01_button.setVisible(False)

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
        self._status_01_complete = self.session._status_01_complete
        self.session.status_01_changed.connect(self._on_status_01_changed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")
        title_layout = QHBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        title_label = QLabel("Device")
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

        self.val_04_field = TestFieldWidget("Val 04")
        self.val_06_field = TestFieldWidget("Val 06")
        self.val_05_field = TestFieldWidget("Val 05")

        for field in (self.val_04_field, self.val_06_field, self.val_05_field):
            field.setMinimumSize(180, 90)
            top_layout.addWidget(field)

        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        hold_stable_layout = QGridLayout()
        hold_stable_layout.setObjectName("holdstableLayout")
        hold_stable_layout.setSpacing(8)

        self.val_09_field = TestFieldWidget("Val 09")
        self.val_07_field = TestFieldWidget("Val 07")
        self.val_11_field = TestFieldWidget("Val 11")
        self.val_10_field = TestFieldWidget("Val 10")
        self.val_08_field = TestFieldWidget("Val 08")
        self.val_14_field = TestFieldWidget("Val 14")
        self.val_13_field = TestFieldWidget("Val 13")
        self.val_12_field = TestFieldWidget("Val 12")
        self.val_16_field = TestFieldWidget("Val 16")

        grid_fields = [
            (self.val_09_field, 0, 0),
            (self.val_07_field, 0, 1),
            (self.val_11_field, 0, 2),

            (self.val_10_field, 1, 0),
            (self.val_08_field, 1, 1),
            (self.val_14_field, 1, 2),

            (self.val_13_field, 2, 0),
            (self.val_12_field, 2, 1),
            (self.val_16_field, 2, 2)
        ]

        for field, row, col in grid_fields:
            field.setMinimumSize(130, 65)
            field.setProperty("compact", True)
            hold_stable_layout.addWidget(field, row, col)

        self.test_status_widget = TestStatusWidget()
        self.test_status_widget.setMaximumWidth(450)
        self.test_status_widget.setMinimumWidth(360)
        self.test_status_widget.report_requested.connect(self._open_test_report)

        bottom_layout.addLayout(hold_stable_layout)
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
        self.val_04_field.set_value(data.get("val_04"))
        self.val_05_field.set_value(data.get("val_05"))
        self.val_06_field.set_value(data.get("val_06"))
        self.val_07_field.set_value(data.get("val_07"))
        self.val_08_field.set_value(data.get("val_08"))
        self.val_09_field.set_value(data.get("val_09"))
        self.val_10_field.set_value(data.get("val_10"))
        self.val_11_field.set_value(data.get("val_11"))
        self.val_12_field.set_value(data.get("val_12"))
        self.val_13_field.set_value(data.get("val_13"))
        self.val_14_field.set_value(data.get("val_14"))

        value_04 = data.get("val_04")
        value_07 = data.get("val_07")
        if value_04 is not None and value_07 not in (None, "0.00"):
            try:
                value_12 = round(float(value_07) - float(value_04), 2)
                self.val_16_field.set_value(value_12)
            except (TypeError, ValueError):
                self.val_16_field.set_value(None)
        else:
            self.val_16_field.set_value(None)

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

    def _on_status_01_changed(self, ready: bool) -> None:
        self._status_01_complete = ready
        self.test_status_widget.set_status_01(ready)

    def _confirm_start_with_safe_parameters(self) -> bool:
        reply = QMessageBox.question(
            self,
            "Test Not Ready",
            f"The test will run with these parameters:\n\n"
            f"Parameter 01:       50.0\n"
            f"Parameter 02:       25\n"
            f"Parameter 03:       30\n"
            f"Parameter 04:       30\n"
            f"Parameter 05:       120.0\n"
            f"Parameter 06:       100.0\n"
            f"Parameter 07:       120\n"
            f"USERNAME:       TEST_USER_1\n"
            f"User ID:       USER_01\n"
            f"Equipment ID:       EQUIP_01\n"
            f"Port Number:       1\n\n"
            f"Do you want to continue?",
            QMessageBox.StandardButton.No | QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No)
        return reply == QMessageBox.StandardButton.Yes

    @asyncSlot()
    async def _start_new_test(self):
        if not self._status_01_complete:
            if not self._confirm_start_with_safe_parameters():
                return
            original_parameters = self.session.pending_test_parameters
            self.session.pending_test_parameters = SAFE_TEST_PARAMETERS.copy()
            try:
                await self.session._send_test_parameters()
                await self.session.start_new_test()
                if not self._has_test_been_active:
                    self._has_test_been_active = True
            except Exception:
                pass
            finally:
                self.session.pending_test_parameters = original_parameters
            return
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
                                        f"Parameter 01:       500.0\n"
                                        f"Parameter 02:       25\n"
                                        f"Parameter 03:       60\n"
                                        f"Parameter 04:       30\n"
                                        f"Parameter 05:       150.0\n"
                                        f"Parameter 06:       100.0\n"
                                        f"Parameter 07:       120\n"
                                        f"USERNAME:       TEST_USER_1\n"
                                        f"User ID:       USER_01\n"
                                        f"Equipment ID:       EQUIP_01\n"
                                        f"Port Number:       1\n\n",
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
