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

from api.ble.scan import scan as ble_scan
from api.ble.connect import connect as ble_connect
from api.ble.lock import ble_lock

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

class BLEScannerWidget(QWidget):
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

        self.setObjectName("BLEScannerWidget")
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

    def start_scan(self):
        if self.scanning:
            return
        self.scanning = True
        self.scan_task = asyncio.create_task(self.scan_loop())

    async def stop_scan(self):
        if not self.scanning:
            return
        self.scanning = False
        task = self.scan_task
        self.scan_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

    @asyncSlot()
    async def toggle_scan(self):
        if self.scanning:
            await self.stop_scan()
        else:
            self.start_scan()
        self.scan_button.setText("Stop Scan" if self.scanning else "Scan")

    @asynccontextmanager
    async def _paused_scan(self):
        if self._pause_count == 0:
            self._scan_was_running_before_pause = self.scanning
            self._pause_count += 1
            if self._scan_was_running_before_pause:
                await self.stop_scan()
        else:
            self._pause_count += 1
        try:
            yield
        finally:
            self._pause_count -= 1
            if self._pause_count == 0 and self._scan_was_running_before_pause:
                self.start_scan()

    async def scan_loop(self):
        try:
            while self.scanning:
                current_batch = set()
                try:
                    def on_scan(device):
                        address = device.get("address")
                        if address:
                            current_batch.add(address)
                        self.add_device(device)

                    await asyncio.gather(
                        ble_scan(on_scan, sleep_time=3),
                        wss_scan(on_scan, sleep_time=3),
                        return_exceptions=True
                        )
                except asyncio.CancelledError:
                    raise
                except Exception as error:
                    QMessageBox.critical(self, "Scan failed", str(error))
                    break

                stale_addresses = [a for a in list(self.seen_addresses) if a not in current_batch]
                for address in stale_addresses:
                    self.remove_device(address)
        except asyncio.CancelledError:
            pass
        finally:
            self.scanning = False
            self.scan_task = None
            self.scan_button.setText("Scan")

    def remove_device(self, address):
        count = self.devices_list.count()
        for index in range(count):
            try:
                item = self.devices_list.item(index)
                row = self.devices_list.itemWidget(item)
            except RuntimeError:
                return
            if isinstance(row, DeviceRow) and row.device.get("address") == address:
                button_text = row.connect_button.text()
                if button_text in ("Connecting", "Disconnecting", "Disconnect"):
                    return

                self.devices_list.takeItem(index)
                self.seen_addresses.discard(address)
                break

    def add_device(self, device):
        address = device.get("address") 
        if not address:
            return

        existing_row = self.find_device_row(address)
        if existing_row is not None:
            device_name = device.get("name", "") or "Unknown Device"
            existing_row.device = device
            existing_row.device_name = device_name
            existing_row.name_label.setText(device_name)
            existing_row.has_name = device_name != "Unknown Device"   
            existing_row.address_label.setText(address)
            self.seen_addresses.add(address)
            return

        self.seen_addresses.add(address)
        device_name = device.get("name")
        has_name = bool(device_name and device_name != "Unknown Device")
        insert_index = self.devices_list.count()

        if has_name:
            for index in range(self.devices_list.count()):
                existing_widget = self.devices_list.itemWidget(self.devices_list.item(index))
                if isinstance(existing_widget, DeviceRow) and not existing_widget.has_name:
                    insert_index = index
                    break

        item = QListWidgetItem()
        self.devices_list.insertItem(insert_index, item)
        device_widget = DeviceRow(device)
        item.setSizeHint(device_widget.sizeHint())
        self.devices_list.setItemWidget(item, device_widget)
        device_widget.connection_requested.connect(self.connect)
        self.connection_state(device_widget)

    def find_device_row(self, address) -> DeviceRow | None:
        for index in range(self.devices_list.count()):
            try:
                item = self.devices_list.item(index)
                row = self.devices_list.itemWidget(item)
            except RuntimeError:
                return None
            if isinstance(row, DeviceRow) and row.device.get("address") == address:
                return row
        return None

    def get_connect_button(self, address):
        row = self.find_device_row(address)
        if row is None:
            return None
        return row.connect_button

    def _is_row_valid(self, row):
        for index in range(self.devices_list.count()):
            if self.devices_list.itemWidget(self.devices_list.item(index)) is row:
                return True
        return False

    def connection_state(self, row):
        if row is None or not self._is_row_valid(row):
            return
        try:
            address = row.device["address"]
            client = self.ble_clients.get(address)
            button = row.connect_button
            if address in self.connecting_addresses:
                button.setText("Connecting")
                button.setEnabled(False)
            elif client and client.is_connected:
                button.setText("Disconnect")
                button.setEnabled(True)
            else:
                button.setText("Connect")
                button.setEnabled(True)
        except RuntimeError:
            pass

    @asyncSlot(str)
    async def connect(self, address):
        client = self.ble_clients.get(address)

        if client and client.is_connected:
            await self.disconnect(address)
            return

        if address in self.connecting_addresses:
            return

        row = self.find_device_row(address)

        if row is None or not self._is_row_valid(row):
            QMessageBox.warning(
                self,
                "Connection failed",
                f"{address} is no longer available."
            )
            return

        device_info = dict(row.device)
        device_type = device_info.get("type") or "BLE"

        self.connecting_addresses.add(address)
        self.connection_state(row)

        async with self._paused_scan():
            try:
                if device_type == "BLE":
                    client, results = await ble_connect(
                        address,
                        self.handle_disconnect
                    )
                else:
                    client = await wss_connect(
                        address,
                        self.handle_disconnect,
                        device_info
                    )
                    results = {}

                self.ble_clients[address] = client
                self.active_address = address

                self.connected_client.emit(client, address, results)

            except Exception as error:
                self.ble_clients.pop(address, None)
                self.device_services.pop(address, None)

                QMessageBox.critical(
                    self,
                    "Connection failed",
                    f"Could not connect to {address}:\n{error}"
                )
            finally:
                self.connecting_addresses.discard(address)
                row = self.find_device_row(address)
                if row and self._is_row_valid(row):
                    self.connection_state(row)

    @asyncSlot(str)
    async def disconnect(self, address):
        async with self._paused_scan():
            client = self.ble_clients.get(address)
            row = self.find_device_row(address)
            if not client:
                if row and self._is_row_valid(row):
                    self.connection_state(row)
                return

            try:
                if row and self._is_row_valid(row):
                    button = self.get_connect_button(address)
                    if button is not None:
                        button.setText("Disconnecting")
                        button.setEnabled(False)

                if client.is_connected:
                    async with ble_lock:
                        await client.disconnect()
            except Exception as error:
                row = self.find_device_row(address)
                if row and self._is_row_valid(row):
                    self.connection_state(row)
                QMessageBox.critical(
                    self,
                    "Disconnection failed",
                    f"Could not disconnect from {address}:\n{error}",
                )
            finally:
                self.handle_disconnect(address)

    def handle_disconnect(self, address):
        self.ble_clients.pop(address, None)
        if self.active_address == address:
            self.active_address = None
        self.disconnected_client.emit(address)
        row = self.find_device_row(address)
        if row and self._is_row_valid(row):
            self.connection_state(row)
