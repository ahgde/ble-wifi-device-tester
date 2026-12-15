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
    "6e2c": "01"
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

class ToggleConfigurationFieldWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.uuid = "6e2c"
        self.setObjectName("parameterFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)
        self.name_label = QLabel("Configuration 08")
        self.name_label.setObjectName("parameterFieldLabel")
        self.name_label.setWordWrap(True)
        self.status_button = QPushButton()
        self.status_button.setCheckable(True)
        self.status_button.setMaximumWidth(50)
        self.status_button.setObjectName("toggleConfigurationButton")
        self.status_button.setProperty("disabled", True)
        self.status_button.setChecked(False)
        self.status_button.toggled.connect(self._update_button_text)
        self.status_label = QLabel("(Unknown)")
        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.status_button)
        layout.addWidget(self.status_label)
        self.set_value(1)

    def _update_button_text(self, enabled):
        self.status_button.setProperty("disabled", not enabled)
        self.status_label.setText("(Enabled)" if enabled else "(Disabled)")
        self.status_button.style().unpolish(self.status_button)
        self.status_button.style().polish(self.status_button)

    def value(self):
        return 0 if self.status_button.isChecked() else 1

    def set_value(self, value):
        try:
            value = int(value)
        except (TypeError, ValueError):
            value = 1
        self.status_button.blockSignals(True)
        self.status_button.setChecked(value == 0)
        self.status_button.blockSignals(False)
        self.status_button.setProperty("disabled", value != 0)
        self.status_label.setText("(Enabled)" if value == 0 else "(Disabled)")
        self.status_button.style().unpolish(self.status_button)
        self.status_button.style().polish(self.status_button)

class ConfigurationPairFieldWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("parameterFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)
        self.uuid = "6e15"
        self.name_label = QLabel("Configuration 05 / 06")
        self.name_label.setObjectName("parameterFieldLabel")
        self.name_label.setWordWrap(True)
        self.first_input = QLineEdit()
        self.first_input.setObjectName("parameterFieldLine")
        self.first_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.first_input.setFixedWidth(80)
        self.first_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e15_mf"])
        self.first_input.setValidator(QDoubleValidator(-1000000.0, 1000000.0, 6, self.first_input))
        self.second_input = QLineEdit()
        self.second_input.setObjectName("parameterFieldLine")
        self.second_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.second_input.setFixedWidth(80)
        self.second_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e15_cf"])
        self.second_input.setValidator(QDoubleValidator(-1000000.0, 1000000.0, 6, self.second_input))
        self.first_input.setToolTip("Configuration 05")
        self.second_input.setToolTip("Configuration 06")
        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.first_input)
        layout.addWidget(self.second_input)

    def value(self):
        return self.first_input.text().strip(), self.second_input.text().strip()

    def set_value(self, first, second):
        self.first_input.setText("" if first is None else str(first))
        self.second_input.setText("" if second is None else str(second))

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

        self.configuration_01_field = ConfigureFieldWidget(
            "6e12", "Configuration 01",
            max_length=15,)
        self.configuration_02_field = ConfigureFieldWidget(
            "6e13", "Configuration 02",
            validator=QDoubleValidator(0.0, 4294967295.0, 0))
        self.configuration_03_field = ConfigureFieldWidget(
            "6e11", "Configuration 03",
            validator=QIntValidator(0, 65535),)
        self.configuration_04_field = ConfigureFieldWidget(
            "6e14", "Configuration 04",
            validator=QIntValidator(0, 65535),)
        self.paired_configuration_field = ConfigurationPairFieldWidget()
        self.configuration_07_field = ConfigureFieldWidget(
            "6e2a", "Configuration 07",
            validator=QIntValidator(0, 100),)
        self.toggle_configuration_field = ToggleConfigurationFieldWidget()

        self.config_fields = [
            self.configuration_01_field,
            self.configuration_02_field,
            self.configuration_03_field,
            self.configuration_04_field,
            self.paired_configuration_field,
            self.configuration_07_field,
            self.toggle_configuration_field,]

        self.configuration_01_field.value_input.setPlaceholderText("1")
        self.configuration_02_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e13"])
        self.configuration_03_field.value_input.setPlaceholderText(CONFIGURE_DEFAULTS["6e11"])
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
        values = self.session.get_configuration()
        value_01 = values.get("6e12")
        if value_01 in (None, ""):
            value_01 = "1"
        self.configuration_01_field.value_input.setPlaceholderText(str(value_01))
        self.configuration_02_field.value_input.setPlaceholderText(
            str(values.get("6e13", CONFIGURE_DEFAULTS["6e13"])))
        self.configuration_03_field.value_input.setPlaceholderText(
            str(values.get("6e11", CONFIGURE_DEFAULTS["6e11"])))
        self.configuration_04_field.value_input.setPlaceholderText(
            str(values.get("6e14", CONFIGURE_DEFAULTS["6e14"])))
        self.paired_configuration_field.first_input.setPlaceholderText(
            str(values.get("6e15_mf", CONFIGURE_DEFAULTS["6e15_mf"])))
        self.paired_configuration_field.second_input.setPlaceholderText(
            str(values.get("6e15_cf", CONFIGURE_DEFAULTS["6e15_cf"])))
        self.configuration_07_field.value_input.setPlaceholderText(
            str(values.get("6e2a", CONFIGURE_DEFAULTS["6e2a"])))
        self.toggle_configuration_field.set_value(values.get("6e2c", "01"))
        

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
                first, second = field.value()
                values["6e15_mf"] = first or CONFIGURE_DEFAULTS["6e15_mf"]
                values["6e15_cf"] = second or CONFIGURE_DEFAULTS["6e15_cf"]
                continue
            values[field.uuid] = value or CONFIGURE_DEFAULTS.get(field.uuid, "")
            values["6e2c"] = self.toggle_configuration_field.value()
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
