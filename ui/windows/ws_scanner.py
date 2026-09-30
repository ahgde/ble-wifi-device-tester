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
    disconnected_client = Signal(str, str)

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
<<<<<<< Updated upstream
        layout.addWidget(self.devices_list)
=======

        layout.addWidget(self.devices_list)

    def start_scan(self):
        if self.scanning:
            return

        self.scanning = True
        self.scan_button.setText("Stop")
        self.scan_task = asyncio.create_task(self.scan_loop())

    async def stop_scan(self):
        if not self.scanning:
            return

        self.scanning = False
        await stop_scan()

        task = self.scan_task
        self.scan_task = None

        if task is not None:
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

        self.scan_button.setText("Scan")

    @asyncSlot()
    async def toggle_scan(self):
        if self.scanning:
            await self.stop_scan()
        else:
            self.start_scan()

    async def scan_loop(self):
        try:
            def on_scan(device):
                ip = device.get("ip")

                if not ip:
                    return

                self.seen_addresses.add(ip)
                self.add_device(device)

            await scan(on_scan)

        except asyncio.CancelledError:
            pass

        except Exception as error:
            QMessageBox.critical(self, "WSS Scan Failed", str(error))

        finally:
            self.scanning = False
            self.scan_task = None
            self.scan_button.setText("Scan")

    def add_device(self, device):
        ip = device.get("ip")

        if not ip:
            return

        existing_row = self.find_device_row(ip)

        if existing_row is not None:
            existing_row.update_device(device)
            return

        item = QListWidgetItem()
        device_widget = WSSDeviceRow(device)

        self.devices_list.addItem(item) 
        self.devices_list.setItemWidget(item, device_widget)

        device_widget.size_hint_changed.connect(lambda: item.setSizeHint(device_widget.sizeHint()))
        item.setSizeHint(device_widget.sizeHint())
        device_widget.connection_requested.connect(self.connect)

        self.connection_state(device_widget)

    def find_device_row(self, ip):
        for index in range(self.devices_list.count()):
            item = self.devices_list.item(index)
            row = self.devices_list.itemWidget(item)

            if isinstance(row, WSSDeviceRow) and row.device.get("ip") == ip:
                return row

        return None

    def _is_row_valid(self, row):
        for index in range(self.devices_list.count()):
            if self.devices_list.itemWidget(self.devices_list.item(index)) is row:
                return True

        return False

    def connection_state(self, row):
        if row is None or not self._is_row_valid(row):
            return

        try:
            ip = row.device["ip"]
            client = self.clients.get(ip)

            if client:
                row.connect_button.setText("Disconnect")
                row.connect_button.setEnabled(True)
            else:
                row.connect_button.setText("Connect")
                row.connect_button.setEnabled(self.connecting_address is None)

        except RuntimeError:
            pass

    @asyncSlot(str)
    async def connect(self, ip):
        client = self.clients.get(ip)
        if client:
            await self.disconnect(ip)
            return
        if self.connecting_address is not None:
            return
        row = self.find_device_row(ip)
        if row is None or not self._is_row_valid(row):
            return
        device_info = dict(row.device)
        self.connecting_address = ip
        try:
            row.connect_button.setText("Connecting")
            row.connect_button.setEnabled(False)
            client = await connect(ip, self.handle_disconnect, device_info)
            self.clients[ip] = client
            self.connected_client.emit(client, ip, device_info)
            row = self.find_device_row(ip)

            if row is not None:
                self.connection_state(row)

        except Exception as error:
            self.clients.pop(ip, None)
            row = self.find_device_row(ip)
            if row is not None:
                self.connection_state(row)
            QMessageBox.critical(self, "Connection Failed", f"Could not connect to {ip}:\n{error}")

        finally:
            self.connecting_address = None
            for index in range(self.devices_list.count()):
                row = self.devices_list.itemWidget(self.devices_list.item(index))
                if isinstance(row, WSSDeviceRow):
                    self.connection_state(row)

    @asyncSlot(str)
    async def disconnect(self, ip):
        client = self.clients.get(ip)

        if client is None:
            return

        row = self.find_device_row(ip)

        try:
            if row is not None:
                row.connect_button.setText("Disconnecting")
                row.connect_button.setEnabled(False)

            if client:
                await client.close()
                await client.wait_closed()

        except Exception as error:
            QMessageBox.critical(self, "Disconnection Failed", f"Could not disconnect from {ip}:\n{error}")

        finally:
            self.handle_disconnect(ip)

    def handle_disconnect(self, ip):
        self.clients.pop(ip, None)
        self.disconnected_client.emit(ip, "WSS")

        row = self.find_device_row(ip)

        if row is not None:
            self.connection_state(row)

    def closeEvent(self, event):
        asyncio.ensure_future(self.stop_scan())
        super().closeEvent(event)
>>>>>>> Stashed changes
