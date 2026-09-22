import asyncio
from contextlib import asynccontextmanager

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QWidget,
)
from qasync import asyncSlot

from api.wss.scan import scan as wss_scan
from api.wss.connect import connect as wss_connect

class DeviceRow(QWidget):
    connection_requested = Signal(str)

    def __init__(self, device, parent=None):
        super().__init__(parent)
        self.device = device
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        device_name = device.get("name") or "Unknown Device"
        self.has_name = bool(device.get("name") and device.get("name") != "Unknown Device")
        self.device_name = device_name

        self.name_label = QLabel(self.device_name)
        self.name_label.setObjectName("deviceNameLabel")
        self.address_label = QLabel(device.get("address", ""))
        self.address_label.setObjectName("deviceAddressLabel")

        self.connect_button = QPushButton("Connect")
        self.connect_button.setFixedWidth(90)
        self.connect_button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.connect_button.clicked.connect(
            lambda: self.connection_requested.emit(self.device["address"])
        )

        layout.addWidget(self.name_label, 3)
        layout.addWidget(self.address_label, 2)
        layout.addWidget(self.connect_button)

        self.setLayout(layout)
        self.setStyleSheet("DeviceRow { border-bottom: 1px solid #d0d0d0; }")

class WSScannerWidget(QWidget):
    connected_client = Signal(object, str, object)
    disconnected_client = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ble_clients = {}
        self.active_address = None
        self.scanning = False
        self.scan_task = None
        self.seen_addresses = set()
        self.device_services = {}
        self.connecting_addresses = set()
        self._pause_count = 0
        self._scan_was_running_before_pause = False

        self.setObjectName("WSScannerWidget")
        self.setWindowTitle("WS Scanner")
        self.resize(700, 400)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title_widget = QWidget()
        title_widget.setObjectName("panelTitleBar")
        title_widget.setFixedHeight(40)
        title_layout = QHBoxLayout(title_widget)
        title_layout.setContentsMargins(10, 4, 10, 4)
        title_layout.setSpacing(6)

        name_header = QLabel("Device name")
        name_header.setObjectName("panelTitleLabel")
        address_header = QLabel("Address")
        address_header.setObjectName("panelTitleLabel")

        self.scan_button = QPushButton("Scan")
        self.scan_button.setFixedWidth(90)
        self.scan_button.clicked.connect(self.toggle_scan)

        title_layout.addWidget(name_header, 3)
        title_layout.addWidget(address_header, 3)
        title_layout.addWidget(self.scan_button)
        layout.addWidget(title_widget)

        self.devices_list = QListWidget()
        self.devices_list.setObjectName("scannerList")
        self.devices_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.devices_list.verticalScrollBar().setSingleStep(10)
        layout.addWidget(self.devices_list)