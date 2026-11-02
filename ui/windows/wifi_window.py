import asyncio
import ipaddress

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
from PySide6.QtGui import QDoubleValidator

from api.device_session import DeviceSession

WIFI_DEFAULTS = {
    "6e32": "Enter network SSID",
    "6e35": "192.168.1.",
    "6e36": "192.168.1.1",
    "6e37": "255.255.255.0",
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
        self.value_input.setFixedWidth(110)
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

class WifiWindow(QWidget):

    CARD_WIDTH = 380
    WIDE_CARD_WIDTH = 440

    messagebox = Signal(str, str)
    
    def __init__(self, session: DeviceSession, anchor_button, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("wifiPage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.session = session
        self.anchor_button = anchor_button
        self.wifi_inputs = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        self.ssid_field = ConfigureFieldWidget(
            "6e32", "SSID", "",
            max_length=32,)
        self.password_field = ConfigureFieldWidget(
            "6e33", "Password", "",
            max_length=64,)
        self.mode_field = ConfigureFieldWidget(
            "6e34", "Mode", "",)
        self.static_ip_field = ConfigureFieldWidget(
            "6e35", "Static IP", "",
            max_length=15,)
        self.gateway_field = ConfigureFieldWidget(
            "6e36", "Gateway", "",
            max_length=15,)
        self.netmask_field = ConfigureFieldWidget(
            "6e37", "Netmask", "",
            max_length=15,)

        self.ssid_field.value_input.setPlaceholderText(WIFI_DEFAULTS["6e32"])
        self.static_ip_field.value_input.setPlaceholderText(WIFI_DEFAULTS["6e35"])
        self.gateway_field.value_input.setPlaceholderText(WIFI_DEFAULTS["6e36"])
        self.netmask_field.value_input.setPlaceholderText(WIFI_DEFAULTS["6e37"])

        self.password_field.value_input.setEchoMode(QLineEdit.EchoMode.Password)

        self.mode_field.value_input.deleteLater()
        self.mode_field.value_input = QComboBox()
        self.mode_field.value_input.setObjectName("parameterFieldLine")
        self.mode_field.value_input.setFixedWidth(110)
        self.mode_field.value_input.addItem("DHCP", 0x00)
        self.mode_field.value_input.addItem("STATIC", 0x01)
        self.mode_field.value_input.currentIndexChanged.connect(self._update_static_inputs)
        self.mode_field.layout().insertWidget(1, self.mode_field.value_input)

        self.wifi_inputs["6e32"] = self.ssid_field.value_input
        self.wifi_inputs["6e33"] = self.password_field.value_input
        self.wifi_inputs["6e34"] = self.mode_field.value_input
        self.wifi_inputs["6e35"] = self.static_ip_field.value_input
        self.wifi_inputs["6e36"] = self.gateway_field.value_input
        self.wifi_inputs["6e37"] = self.netmask_field.value_input

        self.wifi_fields = [
            self.ssid_field,
            self.password_field,
            self.mode_field,
            self.static_ip_field,
            self.gateway_field,
            self.netmask_field,]

        for field in self.wifi_fields:
            layout.addWidget(field)

        layout.addStretch()

        self.wifi_apply_button = QPushButton("Apply")
        self.wifi_apply_button.setObjectName("wifiApplyButton")
        self.wifi_apply_button.clicked.connect(self._enqueue_wifi_apply)
        layout.addWidget(self.wifi_apply_button)

        self.setFixedWidth(460)

        self._update_static_inputs()

    def _create_wifi_section(self, characteristic_map):
        wifi_container = QWidget()
        wifi_container.setObjectName("wifiContainer")

        wifi_layout = QVBoxLayout(wifi_container)
        wifi_layout.setContentsMargins(0, 0, 0, 0)
        wifi_layout.setSpacing(4)

        wifi_header = QWidget()
        wifi_header.setObjectName("configureCard")

        header_layout = QHBoxLayout(wifi_header)
        header_layout.setContentsMargins(18, 8, 18, 8)
        header_layout.setSpacing(12)

        status_entry = self.session.find_char_entry("6e39")

        status_value = None
        if status_entry is not None:
            status_value = status_entry.get("value")

        self.wifi_status_label = QLabel(
            "NOT CONFIGURED"
            if status_value in (None, "")
            else str(status_value))
        self.wifi_status_label.setObjectName("wifiStatusLabel")

        header_layout.addWidget(self.wifi_status_label)
        wifi_layout.addWidget(wifi_header)

        self.wifi_details_widget = QWidget()
        self.wifi_details_widget.setObjectName("wifiDetailsWidget")

        details_layout = QVBoxLayout(self.wifi_details_widget)
        details_layout.setContentsMargins(24, 6, 0, 0)
        details_layout.setSpacing(10)

        self.wifi_inputs = {}
        wifi_order = [
            "6e32",
            "6e33",
            "6e34",
            "6e35",
            "6e36",
            "6e37",
            "6e38",
        ]
        for uuid in wifi_order:
            char_entry = characteristic_map.get(uuid)
            card = self._wifi_card_creation(uuid, char_entry)
            if card is not None:
                details_layout.addWidget(card)

        wifi_layout.addWidget(self.wifi_details_widget)
        self.grid_layout.addWidget(wifi_container)
        self._update_static_inputs()

    def _wifi_card_creation(self, uuid, char_entry):
        entry = self._entry_or_default(uuid, char_entry)

        card = QWidget()
        card.setObjectName("configureCard")
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        card.setMinimumHeight(52)
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(18, 8, 18, 8)
        row_layout.setSpacing(12)

        if uuid == "6e32":
            card.setFixedWidth(self.WIDE_CARD_WIDTH)
            label = QLabel("SSID")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            value_input = QLineEdit()
            value_input.setObjectName("wifiLine")
            value_input.setMaxLength(32)
            value_input.setFixedWidth(220)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)

            self.wifi_inputs[uuid] = value_input

        elif uuid == "6e33":
            card.setFixedWidth(self.WIDE_CARD_WIDTH)
            label = QLabel("Password")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            value_input = QLineEdit()
            value_input.setObjectName("wifiLine")
            value_input.setEchoMode(QLineEdit.EchoMode.Password)
            value_input.setMaxLength(64)
            value_input.setFixedWidth(220)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)

            self.wifi_inputs[uuid] = value_input

        elif uuid == "6e34":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Mode")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            mode_input = QComboBox()
            mode_input.setObjectName("wifiModeCombo")
            mode_input.addItem("DHCP", 0x00)
            mode_input.addItem("STATIC", 0x01)
            mode_input.setFixedWidth(120)

            mode_input.currentIndexChanged.connect(self._update_static_inputs)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(mode_input)

            self.wifi_inputs[uuid] = mode_input

        elif uuid == "6e35":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Static IP")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            value_input = QLineEdit()
            value_input.setObjectName("wifiStaticLine")
            value_input.setMaxLength(15)
            value_input.setFixedWidth(150)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)

            self.wifi_inputs[uuid] = value_input

        elif uuid == "6e36":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Gateway")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            value_input = QLineEdit()
            value_input.setObjectName("wifiStaticLine")
            value_input.setMaxLength(15)
            value_input.setFixedWidth(150)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)

            self.wifi_inputs[uuid] = value_input

        elif uuid == "6e37":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Netmask")
            label.setObjectName("wifiLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

            value_input = QLineEdit()
            value_input.setObjectName("wifiStaticLine")
            value_input.setMaxLength(15)
            value_input.setFixedWidth(150)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)

            self.wifi_inputs[uuid] = value_input

        elif uuid == "6e38":
            card.setFixedWidth(self.CARD_WIDTH)
            self.wifi_apply_button = QPushButton("Apply")
            self.wifi_apply_button.setObjectName("wifiApplyButton")
            self.wifi_apply_button.clicked.connect(self._enqueue_wifi_apply)

            row_layout.addStretch()
            row_layout.addWidget(self.wifi_apply_button)
            row_layout.addStretch()

        else:
            return None
        return card

    def _set_wifi_placeholders(self, values):
        ssid_input = self.wifi_inputs.get("6e32")
        ip_input = self.wifi_inputs.get("6e35")
        gateway_input = self.wifi_inputs.get("6e36")
        netmask_input = self.wifi_inputs.get("6e37")
        if isinstance(ssid_input, QLineEdit):
            value = values.get("6e32")
            ssid_input.setPlaceholderText(str(value) if value not in (None, "") else WIFI_DEFAULTS["6e32"])
        if isinstance(ip_input, QLineEdit):
            ip_input.setPlaceholderText("192.168.1.")
        if isinstance(gateway_input, QLineEdit):
            value = values.get("6e36")
            gateway_input.setPlaceholderText(str(value) if value not in (None, "") else WIFI_DEFAULTS["6e36"])
        if isinstance(netmask_input, QLineEdit):
            value = values.get("6e37")
            netmask_input.setPlaceholderText(str(value) if value not in (None, "") else WIFI_DEFAULTS["6e37"])
        mode_input = self.wifi_inputs.get("6e34")
        if isinstance(mode_input, QComboBox):
            mode = values.get("6e34")
            if mode not in (0x00, 0x01):
                mode = 0x01
            index = mode_input.findData(mode)
            if index >= 0:
                mode_input.setCurrentIndex(index)
        self._update_static_inputs()

    def _enqueue_wifi_apply(self):
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._apply_wifi_config())
        except RuntimeError:
            pass

    async def _apply_wifi_config(self):
        serial_input = self.session.serial_no
        ssid_input = self.wifi_inputs.get("6e32")
        password_input = self.wifi_inputs.get("6e33")
        mode_input = self.wifi_inputs.get("6e34")
        ip_input = self.wifi_inputs.get("6e35")
        gateway_input = self.wifi_inputs.get("6e36")
        netmask_input = self.wifi_inputs.get("6e37")
        if not isinstance(serial_input, QLineEdit):
            return
        if not isinstance(ssid_input, QLineEdit):
            return
        if not isinstance(password_input, QLineEdit):
            return
        if not isinstance(mode_input, QComboBox):
            return
        serial_no = serial_input.text().strip() or serial_input.placeholderText().strip()
        ssid = ssid_input.text().strip()
        if not ssid:
            stored_ssid = ssid_input.placeholderText().strip()
            if stored_ssid != WIFI_DEFAULTS["6e32"]:
                ssid = stored_ssid
        password = password_input.text().strip()
        mode = mode_input.currentData()
        if not serial_no:
            self.messagebox.emit(
                "Invalid Wi-Fi Configuration",
                "The device must have a serial no. to connect to Wi-Fi. Enter one and try again.",)
            serial_input.setFocus()
            self.scroll_area.ensureWidgetVisible(serial_input)
            return
        if not ssid:
            self.messagebox.emit(
                "Invalid Wi-Fi Configuration",
                "Enter a Wi-Fi SSID before applying Wi-Fi configuration.",)
            ssid_input.setFocus()
            self.scroll_area.ensureWidgetVisible(ssid_input)
            return
        if not password:
            self.messagebox.emit(
                "Invalid Wi-Fi Configuration",
                "Enter the Wi-Fi password before applying Wi-Fi configuration.",)
            password_input.setFocus()
            self.scroll_area.ensureWidgetVisible(password_input)
            return
        wifi_values = {"6e32": ssid, "6e33": password, "6e34": mode,}
        if mode == 0x01:
            if not isinstance(ip_input, QLineEdit) or not isinstance(gateway_input, QLineEdit) or not isinstance(netmask_input, QLineEdit):
                return
            static_ip = ip_input.text().strip()
            gateway = gateway_input.text().strip() or gateway_input.placeholderText().strip()
            netmask = netmask_input.text().strip() or netmask_input.placeholderText().strip()
            if not static_ip:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a static IP address before applying Wi-Fi configuration.",)
                ip_input.setFocus()
                self.scroll_area.ensureWidgetVisible(ip_input)
                return
            if not gateway:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a gateway before applying Wi-Fi configuration.",)
                gateway_input.setFocus()
                self.scroll_area.ensureWidgetVisible(gateway_input)
                return
            if not netmask:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a netmask before applying Wi-Fi configuration.",)
                netmask_input.setFocus()
                self.scroll_area.ensureWidgetVisible(netmask_input)
                return
            try:
                ipaddress.IPv4Address(static_ip)
                ipaddress.IPv4Address(gateway)
                ipaddress.IPv4Network(f"0.0.0.0/{netmask}")
            except (ipaddress.AddressValueError, ipaddress.NetmaskValueError):
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter valid Static IP, Gateway and Netmask values.",)
                ip_input.setFocus()
                self.scroll_area.ensureWidgetVisible(ip_input)
                return
            wifi_values["6e35"] = static_ip
            wifi_values["6e36"] = gateway
            wifi_values["6e37"] = netmask
        self.session.set_serial_no(serial_no)
        await self.session.apply_wifi_config(wifi_values)

    def _on_wifi_ip_conflict(self, ip):
        self.messagebox.emit(
            "Static IP Already In Use",
            f"{ip} is already assigned to another device. Use a different static IP.",)
        ip_input = self.wifi_inputs.get("6e35")
        if isinstance(ip_input, QLineEdit):
            ip_input.setFocus()
            self.scroll_area.ensureWidgetVisible(ip_input)

    def _update_static_inputs(self, _index=None):
        mode_input = self.wifi_inputs.get("6e34")
        if not isinstance(mode_input, QComboBox):
            return
        static_enabled = mode_input.currentData() == 0x01
        for uuid in ("6e35", "6e36", "6e37"):
            value_input = self.wifi_inputs.get(uuid)
            if isinstance(value_input, QLineEdit):
                value_input.setEnabled(static_enabled)

    def _entry_or_default(self, uuid, char_entry):
        if char_entry is not None:
            return char_entry
        print(f"Characteristic {uuid} was not found on this device.")
        return {
            "uuid": uuid,
            "name": uuid.upper(),
            "data_type": "unknown",
            "function": "Not available on this device",
            "raw_uuid": uuid,}

    def toggle(self):
        if self.isVisible():
            self.hide()
            return
        anchor_point = self.anchor_button.mapToGlobal(self.anchor_button.rect().bottomRight())
        self.move(anchor_point.x() - self.width(), anchor_point.y())
        self.show()
