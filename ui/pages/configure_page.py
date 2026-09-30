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

CONFIGURE_DEFAULTS = {
    "6e11": "60",
<<<<<<< Updated upstream
    "6e12": "Username1",
=======
    "6e12": "SGLT_TEST",
>>>>>>> Stashed changes
    "6e13": "100",
    "6e14": "170",
    "6e15_mf": "1.0",
    "6e15_cf": "0.0",
    "6e2a": "20",
}

WIFI_DEFAULTS = {
    "6e32": "Enter network SSID",
    "6e35": "192.168.1.",
    "6e36": "192.168.1.1",
    "6e37": "255.255.255.0",
}

class ConfigurePage(QWidget):
    CARD_WIDTH = 380
    WIDE_CARD_WIDTH = 440

    messagebox = Signal(str, str)

    def __init__(self, session: DeviceSession, parent=None):
        super().__init__(parent)
        self.setObjectName("configurePage")
        self.session = session
        self.wifi_expanded = False
        self.wifi_inputs = {}
        self.config_inputs = {}
        self.wifi_toggle_button = None
        self.wifi_apply_button = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")
        title_layout = QVBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_label = QLabel("Configuration")
        title_label.setObjectName("panelTitleLabel")
        title_layout.addWidget(title_label)
        layout.addWidget(title)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("configureScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_widget = QWidget()
        self.scroll_widget.setObjectName("panelContent")
        self.grid_layout = QVBoxLayout(self.scroll_widget)
        self.grid_layout.setContentsMargins(14, 14, 14, 14)
        self.grid_layout.setSpacing(10)
        self.grid_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self.scroll_area.setWidget(self.scroll_widget)
        self.grid_layout.setSizeConstraint(
            QLayout.SizeConstraint.SetMinimumSize
        )
        layout.addWidget(self.scroll_area)

        self.message = QLabel("No configuration options found for connected device.")
        self.message.setObjectName("panelStatusLabel")
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setVisible(False)
        layout.addWidget(self.message)

        self.refresh_characteristics()
        self.session.wifi_ip_conflict.connect(self._on_wifi_ip_conflict)

    def refresh_characteristics(self):
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.wifi_inputs.clear()
        self.config_inputs.clear()
        characteristics = self.session.find_characteristics()
        characteristic_map = {}
        for char_entry in characteristics:
            uuid = char_entry.get("uuid", "").lower()
            characteristic_map[uuid] = char_entry
        config_order = [
            "6e12",
            "6e13",
            "6e11",
            "6e14",
            "6e15",
            "6e2a",
        ]
        for uuid in config_order:
            char_entry = characteristic_map.get(uuid)
            card = self._card_creation(uuid, char_entry)
            if card is not None:
                self.grid_layout.addWidget(card)
        self.save_config_button = QPushButton("Save Configuration")
        self.save_config_button.setObjectName("saveConfigButton")
        self.save_config_button.clicked.connect(self._save_configuration)
        self.grid_layout.addWidget(self.save_config_button)
        self._load_saved_configuration()
        self._enqueue_configuration_read()
        self._create_wifi_section(characteristic_map)
        self.scroll_area.setVisible(True)
        self.message.setVisible(False)

    def _entry_or_default(self, uuid, char_entry):
        if char_entry is not None:
            return char_entry
        print(f"Characteristic {uuid} was not found on this device.")
        return {
            "uuid": uuid,
            "name": uuid.upper(),
            "data_type": "unknown",
            "function": "Not available on this device",
            "raw_uuid": uuid,
        }

    def _card_creation(self, uuid, char_entry):
        entry = self._entry_or_default(uuid, char_entry)

        card = QWidget()
        card.setObjectName("configureCard")
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        card.setMinimumHeight(52)
        row_layout = QHBoxLayout(card)
        row_layout.setContentsMargins(18, 8, 18, 8)
        row_layout.setSpacing(12)

        if uuid == "6e12":
            card.setFixedWidth(self.WIDE_CARD_WIDTH)
            label = QLabel("Device Serial Number")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
<<<<<<< Updated upstream
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
=======
            label.setToolTip(f"{entry['name']}\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")

>>>>>>> Stashed changes
            value_input = QLineEdit()
            value_input.setAlignment(Qt.AlignmentFlag.AlignLeft)
            value_input.setObjectName("configureLine")
            value_input.setFixedWidth(200)
            value_input.setMaxLength(15)

            if self.session.serial_no:
                value_input.setText(self.session.serial_no)

            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)
            self.config_inputs[uuid] = value_input

        elif uuid == "6e13":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Report Serial No.")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
            value_input = QLineEdit()
            value_input.setAlignment(Qt.AlignmentFlag.AlignLeft)
            value_input.setObjectName("configureLine")
            value_input.setFixedWidth(110)
            validator = QDoubleValidator(
                0.0,
                4294967295.0,
                0,
                value_input,
                )
            value_input.setValidator(validator)
            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)
            self.config_inputs[uuid] = value_input

        elif uuid == "6e11":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Auto Shutoff Time")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (s)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
            value_input = QLineEdit()
            value_input.setObjectName("configureLine")
            value_input.setFixedWidth(80)
            validator = QDoubleValidator(
                0.0,
                65535.0,
                0,
                value_input,
                )
            value_input.setValidator(validator)
            unit_label = QLabel("(s)")
            unit_label.setObjectName("configureUnitLabel")
            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)
            row_layout.addWidget(unit_label)
            self.config_inputs[uuid] = value_input

        elif uuid == "6e14":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Inflatable Seal Pressure")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (kPa)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
            value_input = QLineEdit()
            value_input.setObjectName("configureLine")
            value_input.setFixedWidth(80)
            unit_label = QLabel("(kPa)")
            unit_label.setObjectName("configureUnitLabel")
            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)
            row_layout.addWidget(unit_label)
            self.config_inputs[uuid] = value_input

        elif uuid == "6e15":
            card.setFixedWidth(self.WIDE_CARD_WIDTH)
            label = QLabel("BMP Calibration")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (-)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
            mf_input = QLineEdit()
            mf_input.setObjectName("configureLine")
            mf_input.setFixedWidth(80)
            cf_input = QLineEdit()
            cf_input.setObjectName("configureLine")
            cf_input.setFixedWidth(80)
            row_layout.addWidget(label, 1)
            row_layout.addWidget(mf_input)
            row_layout.addWidget(cf_input)
            self.config_inputs[uuid] = (mf_input, cf_input)

        elif uuid == "6e2a":
            card.setFixedWidth(self.CARD_WIDTH)
            label = QLabel("Battery Low Limit")
            label.setObjectName("configureLabel")
            label.setWordWrap(True)
            label.setToolTip(f"{entry['name']} (%)\n" f"Expected data type: {entry['data_type']}\n" f"{entry['function']}")
            value_input = QLineEdit()
            value_input.setObjectName("configureLine")
            value_input.setFixedWidth(80)
            validator = QDoubleValidator(
                0.0,
                100.0,
                0,
                value_input,
                )
            value_input.setValidator(validator)
            unit_label = QLabel("(%)")
            unit_label.setObjectName("configureUnitLabel")
            row_layout.addWidget(label, 1)
            row_layout.addWidget(value_input)
            row_layout.addWidget(unit_label)
            self.config_inputs[uuid] = value_input
        else:
            return None

        return card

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

        self.wifi_toggle_button = QPushButton("Configure Wi-Fi ▶")
        self.wifi_toggle_button.setObjectName("configureWifiButton")
        self.wifi_toggle_button.clicked.connect(self._toggle_wifi_details)

        status_entry = self.session.find_char_entry("6e39")

        status_value = None

        if status_entry is not None:
            status_value = status_entry.get("value")

        self.wifi_status_label = QLabel(
            "NOT CONFIGURED"
            if status_value in (None, "")
            else str(status_value)
        )
        self.wifi_status_label.setObjectName("wifiStatusLabel")

        header_layout.addWidget(self.wifi_toggle_button)
        header_layout.addStretch()
        header_layout.addWidget(self.wifi_status_label)

        wifi_layout.addWidget(wifi_header)

        self.wifi_details_widget = QWidget()
        self.wifi_details_widget.setObjectName("wifiDetailsWidget")
        self.wifi_details_widget.setVisible(self.wifi_expanded)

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

        serial_input = self.config_inputs.get("6e12")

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

    def _toggle_wifi_details(self):
        if self.wifi_toggle_button is None:
            return

        if not self.wifi_toggle_button.isEnabled():
            return

        self.wifi_expanded = not self.wifi_expanded

        self.wifi_details_widget.setVisible(
            self.wifi_expanded
        )

        self.wifi_toggle_button.setText(
            "Configure Wi-Fi ▼"
            if self.wifi_expanded
            else "Configure Wi-Fi ▶"
        )

        if self.wifi_expanded:
            QTimer.singleShot(
                0,
                lambda: self.scroll_area.ensureWidgetVisible(
                    self.wifi_details_widget,
                    0,
                    20,
                )
            )

    def _update_static_inputs(self, _index=None):
        mode_input = self.wifi_inputs.get("6e34")
        if not isinstance(mode_input, QComboBox):
            return
        static_enabled = mode_input.currentData() == 0x01
        for uuid in ("6e35", "6e36", "6e37"):
            value_input = self.wifi_inputs.get(uuid)
            if isinstance(value_input, QLineEdit):
                value_input.setEnabled(static_enabled)

    def _enqueue_configuration_read(self):
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._read_device_configuration())
        except RuntimeError:
            pass

    async def _read_device_configuration(self):
        config_values = await self.session.read_configuration()
        wifi_values = await self.session.read_wifi_configuration()

        self._set_configuration_placeholders(config_values)
        self._set_wifi_placeholders(wifi_values)

    def _set_configuration_placeholders(self, values):
        for uuid, input_widget in self.config_inputs.items():
            if uuid == "6e15":
                mf_input, cf_input = input_widget

                mf = values.get("6e15_mf") or CONFIGURE_DEFAULTS["6e15_mf"]
                cf = values.get("6e15_cf") or CONFIGURE_DEFAULTS["6e15_cf"]

                mf_input.setPlaceholderText(str(mf))
                cf_input.setPlaceholderText(str(cf))
                continue

            if not isinstance(input_widget, QLineEdit):
                continue

            value = values.get(uuid)

            if value in (None, ""):
                value = CONFIGURE_DEFAULTS.get(uuid, "")

            input_widget.setPlaceholderText(str(value))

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
        serial_input = self.config_inputs.get("6e12")
<<<<<<< Updated upstream
        serial = serial_input.text().strip()
        if not serial:
            self.value_input_label.show()
            serial_input.setFocus()
            self.scroll_area.ensureWidgetVisible(serial_input)
            return
        self.value_input_label.hide()
=======
        ssid_input = self.wifi_inputs.get("6e32")
        password_input = self.wifi_inputs.get("6e33")
        mode_input = self.wifi_inputs.get("6e34")
        ip_input = self.wifi_inputs.get("6e35")
        gateway_input = self.wifi_inputs.get("6e36")
        netmask_input = self.wifi_inputs.get("6e37")
>>>>>>> Stashed changes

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
                "Enter a device serial number before applying Wi-Fi configuration.",
            )
            serial_input.setFocus()
            self.scroll_area.ensureWidgetVisible(serial_input)
            return

        if not ssid:
            self.messagebox.emit(
                "Invalid Wi-Fi Configuration",
                "Enter a Wi-Fi SSID before applying Wi-Fi configuration.",
            )
            ssid_input.setFocus()
            self.scroll_area.ensureWidgetVisible(ssid_input)
            return

        if not password:
            self.messagebox.emit(
                "Invalid Wi-Fi Configuration",
                "Enter the Wi-Fi password before applying Wi-Fi configuration.",
            )
            password_input.setFocus()
            self.scroll_area.ensureWidgetVisible(password_input)
            return

        wifi_values = {
            "6e32": ssid,
            "6e33": password,
            "6e34": mode,
        }

        if mode == 0x01:
            if not isinstance(ip_input, QLineEdit) or not isinstance(gateway_input, QLineEdit) or not isinstance(netmask_input, QLineEdit):
                return

            static_ip = ip_input.text().strip()
            gateway = gateway_input.text().strip() or gateway_input.placeholderText().strip()
            netmask = netmask_input.text().strip() or netmask_input.placeholderText().strip()

            if not static_ip:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a static IP address before applying Wi-Fi configuration.",
                )
                ip_input.setFocus()
                self.scroll_area.ensureWidgetVisible(ip_input)
                return

            if not gateway:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a gateway before applying Wi-Fi configuration.",
                )
                gateway_input.setFocus()
                self.scroll_area.ensureWidgetVisible(gateway_input)
                return

            if not netmask:
                self.messagebox.emit(
                    "Invalid Wi-Fi Configuration",
                    "Enter a netmask before applying Wi-Fi configuration.",
                )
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
                    "Enter valid Static IP, Gateway and Netmask values.",
                )
                ip_input.setFocus()
                self.scroll_area.ensureWidgetVisible(ip_input)
                return

            wifi_values["6e35"] = static_ip
            wifi_values["6e36"] = gateway
            wifi_values["6e37"] = netmask

        self.session.set_serial_no(serial_no)

<<<<<<< Updated upstream
        wifi_values = {}

        mode_input = self.wifi_inputs.get("6e34")
        static_mode = False
=======
        await self.session.apply_wifi_config(wifi_values)
>>>>>>> Stashed changes

    def _on_wifi_ip_conflict(self, ip):
        self.messagebox.emit(
            "Static IP Already In Use",
            f"{ip} is already assigned to another device. Use a different static IP.",
        )

        ip_input = self.wifi_inputs.get("6e35")

<<<<<<< Updated upstream
            if isinstance(value_input, QLineEdit):
                wifi_values[uuid] = value_input.text()

        if static_mode:
            for uuid in ("6e35", "6e36", "6e37"):
                value_input = self.wifi_inputs.get(uuid)

                if isinstance(value_input, QLineEdit):
                    wifi_values[uuid] = value_input.text()

        try:
            await self.session.apply_wifi_config(
                wifi_values
            )
        except Exception:
            pass
=======
        if isinstance(ip_input, QLineEdit):
            ip_input.setFocus()
            self.scroll_area.ensureWidgetVisible(ip_input)
>>>>>>> Stashed changes

    def _save_configuration(self):
        values = {}
        for uuid, input_widget in self.config_inputs.items():
            if uuid == "6e15":
                mf_input, cf_input = input_widget
                values["6e15_mf"] = mf_input.text().strip() or CONFIGURE_DEFAULTS.get("6e15_mf", "")
                values["6e15_cf"] = cf_input.text().strip() or CONFIGURE_DEFAULTS.get("6e15_cf", "")
                continue
            if not isinstance(input_widget, QLineEdit):
                continue
            values[uuid] = input_widget.text().strip() or input_widget.placeholderText().strip()
        self.session.save_configuration(values)

    def _load_saved_configuration(self):
        saved = self.session.get_configuration()

        for uuid, input_widget in self.config_inputs.items():
            if uuid == "6e15":
                mf_input, cf_input = input_widget
                if "6e15_mf" in saved:
                    mf_input.setText(saved["6e15_mf"])
                if "6e15_cf" in saved:
                    cf_input.setText(saved["6e15_cf"])
                continue

            if uuid in saved:
                input_widget.setText(saved[uuid])
