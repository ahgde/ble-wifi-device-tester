import asyncio
import ipaddress

from qasync import asyncSlot
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QComboBox,
    QSizePolicy,
    QLayout,
)
from PySide6.QtGui import QDoubleValidator, QIntValidator

from api.device_session import DeviceSession

CONFIGURE_DEFAULTS = {
    "6e11": "60",
    "6e13": "100",
    "6e14": "170",
    "6e15_mf": "1.0",
    "6e15_cf": "0.0",
    "6e2a": "20",
}

class ConfigureFieldWidget(QWidget):
    def __init__(self, uuid, label_text, unit_text="", validator=None, max_length=None, parent=None):
        super().__init__(parent)
        self.uuid = uuid
        self.setObjectName("parameterFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)
        self.name_label = QLabel(label_text)
        self.name_label.setObjectName("parameterFieldLabel")
        self.name_label.setWordWrap(True)
        self.value_input = QLineEdit()
        self.value_input.setObjectName("parameterFieldLine")
        self.value_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_input.setMinimumWidth(110)
        if validator is not None:
            self.value_input.setValidator(validator)
        if max_length is not None:
            self.value_input.setMaxLength(max_length)
        self.unit_label = QLabel(unit_text)
        self.unit_label.setObjectName("parameterFieldUnit")
        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.value_input)
        if unit_text:
            layout.addWidget(self.unit_label)

    def value(self):
        return self.value_input.text().strip()

    def set_value(self, value):
        self.value_input.setText("" if value is None else str(value))

class CalibrationFieldWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("parameterFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)
        self.uuid = "6e15"
        self.name_label = QLabel("Configuration Field 05")
        self.name_label.setObjectName("parameterFieldLabel")
        self.name_label.setWordWrap(True)
        self.mf_input = QLineEdit()
        self.mf_input.setObjectName("parameterFieldLine")
        self.mf_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mf_input.setFixedWidth(80)
        self.mf_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e15_mf"])
        self.mf_input.setValidator(QDoubleValidator(-1000000.0, 1000000.0, 6, self.mf_input))
        self.cf_input = QLineEdit()
        self.cf_input.setObjectName("parameterFieldLine")
        self.cf_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cf_input.setFixedWidth(80)
        self.cf_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e15_cf"])
        self.cf_input.setValidator(QDoubleValidator(-1000000.0, 1000000.0, 6, self.cf_input))
        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.mf_input)
        layout.addWidget(self.cf_input)

    def value(self):
        return self.mf_input.text().strip(), self.cf_input.text().strip()

    def set_value(self, mf, cf):
        self.mf_input.setText("" if mf is None else str(mf))
        self.cf_input.setText("" if cf is None else str(cf))

class ConfigureWindow(QWidget):

    messagebox = Signal(str, str)

    def __init__(self, session: DeviceSession, anchor_button, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("parameterWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.session = session
        self.anchor_button = anchor_button
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.session.session_changed.connect(self._refresh_configuration)

        self.configuration_02_field = ConfigureFieldWidget(
            "6e12", "Configuration Field 02", "",
            max_length=15,)
        self.configuration_03_field = ConfigureFieldWidget(
            "6e13", "Configuration Field 03", "",
            validator=QDoubleValidator(0.0, 4294967295.0, 0))
        self.configuration_01_field = ConfigureFieldWidget(
            "6e11", "Configuration Field 01", "s",
            validator=QIntValidator(0, 65535),)
        self.configuration_04_field = ConfigureFieldWidget(
            "6e14", "Configuration Field 04", "",
            validator=QIntValidator(0, 65535),)
        self.calibration_field = CalibrationFieldWidget()
        self.configuration_07_field = ConfigureFieldWidget(
            "6e2a", "Configuration Field 07", "",
            validator=QIntValidator(0, 100),)

        self.config_fields = [
            self.configuration_02_field,
            self.configuration_03_field,
            self.configuration_01_field,
            self.configuration_04_field,
            self.calibration_field,
            self.configuration_07_field,]

        self.configuration_02_field.value_input.setPlaceholderText("1")
        self.configuration_03_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e13"])
        self.configuration_01_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e11"])
        self.configuration_04_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e14"])
        self.configuration_07_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e2a"])

        for field in self.config_fields:
            layout.addWidget(field)

        layout.addStretch()

        self.save_config_button = QPushButton("Save Configuration")
        self.save_config_button.setObjectName("saveConfigButton")
        self.save_config_button.clicked.connect(self._save_configuration)
        layout.addWidget(self.save_config_button)
        self.setMinimumWidth(460)

    def _refresh_configuration(self):
        values = self.session.latest_configuration
        serial_no = values.get("6e12")
        if serial_no in (None, ""):
            serial_no = self.session.name
        if serial_no in (None, ""):
            serial_no = "DEVICE_TEST"
        self.configuration_02_field.value_input.setPlaceholderText(str(serial_no))
        self.configuration_03_field.value_input.setPlaceholderText(
            str(values.get("6e13", CONFIGURE_DEFAULTS["6e13"])))
        self.configuration_01_field.value_input.setPlaceholderText(
            str(values.get("6e11", CONFIGURE_DEFAULTS["6e11"])))
        self.configuration_04_field.value_input.setPlaceholderText(
            str(values.get("6e14", CONFIGURE_DEFAULTS["6e14"])))
        self.calibration_field.mf_input.setPlaceholderText(
            str(values.get("6e15_mf", CONFIGURE_DEFAULTS["6e15_mf"])))
        self.calibration_field.cf_input.setPlaceholderText(
            str(values.get("6e15_cf", CONFIGURE_DEFAULTS["6e15_cf"])))
        self.configuration_07_field.value_input.setPlaceholderText(
            str(values.get("6e2a", CONFIGURE_DEFAULTS["6e2a"])))

    def _load_saved_configuration(self):
        saved = self.session.get_configuration()
        for field in self.config_fields:
            if field.uuid == "6e15_mf":
                if "6e15_mf" in saved:
                    field.set_value(saved["6e15_mf"])
                continue
            if field.uuid == "6e15_cf":
                if "6e15_cf" in saved:
                    field.set_value(saved["6e15_cf"])
                continue
            if field.uuid in saved:
                field.set_value(saved[field.uuid])

    @asyncSlot()
    async def _save_configuration(self):
        values = {}
        for field in self.config_fields:
            value = field.value()
            if field.uuid == "6e12":
                if value:
                    values[field.uuid] = value
                continue
            if field.uuid == "6e15":
                mf, cf = field.value()
                values["6e15_mf"] = mf or CONFIGURE_DEFAULTS["6e15_mf"]
                values["6e15_cf"] = cf or CONFIGURE_DEFAULTS["6e15_cf"]
                continue
            values[field.uuid] = value or CONFIGURE_DEFAULTS.get(field.uuid, "")
        self.session.save_configuration(values)
        try:
            await self.session._send_configuration()
        except Exception as error:
            QMessageBox.critical(self, "Failed to send configuration", str(error))

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        self._refresh_configuration()
        anchor_point = self.anchor_button.mapToGlobal(self.anchor_button.rect().bottomRight())
        self.move(anchor_point.x() - self.width(), anchor_point.y())
        self.show()
