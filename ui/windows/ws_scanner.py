import asyncio

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)
from qasync import asyncSlot

from api.wss.connect import connect
from api.wss.scan import scan
from api.wss.scan import stop_scan


class WSSDeviceRow(QWidget):
    connection_requested = Signal(str)
    size_hint_changed = Signal()

    def __init__(self, device, display_name="Device", parent=None):
        super().__init__(parent)

        self.device = device
        self.expanded = False
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(4)

        main_row = QHBoxLayout()
        main_row.setContentsMargins(0, 0, 0, 0)
        main_row.setSpacing(6)

        self.expand_button = QToolButton()
        self.expand_button.setText(">")
        self.expand_button.setCheckable(True)
        self.expand_button.setFixedSize(20, 20)
        self.expand_button.toggled.connect(self._toggle_details)

        self.display_name = display_name
        self.name_label = QLabel(display_name)
        self.name_label.setObjectName("deviceNameLabel")

        self.ip_label = QLabel(device.get("ip", ""))
        self.ip_label.setObjectName("deviceAddressLabel")

        self.port_label = QLabel(str(device.get("port", "")))
        self.port_label.setObjectName("deviceConnectableLabel")

        self.connect_button = QPushButton("Connect")
        self.connect_button.setFixedWidth(90)
        self.connect_button.clicked.connect(lambda: self.connection_requested.emit(self.device["ip"]))

        main_row.addWidget(self.expand_button)
        main_row.addWidget(self.name_label, 3)
        main_row.addWidget(self.ip_label, 2)
        main_row.addWidget(self.port_label, 1)
        main_row.addWidget(self.connect_button)

        self.details_widget = QWidget()
        details_layout = QVBoxLayout(self.details_widget)
        details_layout.setContentsMargins(26, 4, 4, 8)
        details_layout.setSpacing(3)

        details_layout.addWidget(QLabel("Additional details hidden"))

        self.details_widget.hide()

        layout.addLayout(main_row)
        layout.addWidget(self.details_widget)

        self.update_device(device)

    def update_device(self, device):
        self.device = device
        self.name_label.setText(self.display_name)
        self.ip_label.setText(device.get("ip", ""))
        self.port_label.setText(str(device.get("port", "")))

    def _toggle_details(self, checked):
        self.expanded = checked
        self.expand_button.setText("v" if checked else ">")
        self.details_widget.setVisible(checked)
        self.size_hint_changed.emit()


class WSScannerWidget(QWidget):
    connected_client = Signal(object, str, object)
    disconnected_client = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.clients = {}
        self.scanning = False
        self.scan_task = None
        self.seen_addresses = set()
        self.device_labels = {}
        self.connecting_address = None

        self.setObjectName("scannerWidget")
        self.setWindowTitle("WSS Scanner")
        self.resize(750, 450)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title_widget = QWidget()
        title_widget.setObjectName("panelTitleBar")
        title_widget.setFixedHeight(40)

        title_layout = QHBoxLayout(title_widget)
        title_layout.setContentsMargins(10, 4, 10, 4)
        title_layout.setSpacing(6)

        expand_header = QLabel("")
        display_header = QLabel("Device")
        display_header.setObjectName("panelTitleLabel")
        ip_header = QLabel("Address")
        ip_header.setObjectName("panelTitleLabel")
        port_header = QLabel("Port")
        port_header.setObjectName("panelTitleLabel")

        self.scan_button = QPushButton("Scan")
        self.scan_button.setFixedWidth(90)
        self.scan_button.clicked.connect(self.toggle_scan)

        title_layout.addWidget(expand_header)
        title_layout.addWidget(display_header, 3)
        title_layout.addWidget(ip_header, 2)
        title_layout.addWidget(port_header, 1)
        title_layout.addWidget(self.scan_button)

        layout.addWidget(title_widget)

        self.devices_list = QListWidget()
        self.devices_list.setObjectName("scannerList")
        self.devices_list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.devices_list.verticalScrollBar().setSingleStep(10)

        layout.addWidget(self.devices_list)

    def refresh_button_states(self):
        self.scan_button.setText("Stop" if self.scanning else "Scan")
        self.scan_button.setEnabled(self.connecting_address is None)
        for index in range(self.devices_list.count()):
            row = self.devices_list.itemWidget(self.devices_list.item(index))
            if not isinstance(row, WSSDeviceRow):
                continue
            ip = row.device.get("ip")
            connected = self._has_connection(self.clients.get(ip))
            connecting = ip == self.connecting_address
            if connected:
                row.connect_button.setText("Disconnect")
                row.connect_button.setEnabled(True)
            elif connecting:
                row.connect_button.setText("Connecting")
                row.connect_button.setEnabled(False)
            else:
                row.connect_button.setText("Connect")
                row.connect_button.setEnabled(self.connecting_address is None)

    def _has_connection(self, client):
        if client is None:
            return False
        state = getattr(client, "state", None)
        if state is not None:
            return getattr(state, "name", None) == "OPEN"
        return bool(getattr(client, "open", False)) and not bool(getattr(client, "closed", True))

    def start_scan(self):
        if self.scanning:
            return
        self.scanning = True
        self.refresh_button_states()
        self.scan_task = asyncio.create_task(self.scan_loop())

    async def stop_scan(self):
        if not self.scanning:
            return
        self.scanning = False
        await stop_scan()
        task = self.scan_task
        self.scan_task = None
        self.refresh_button_states()
        if task is not None:
            try:
                await task
                self.refresh_button_states()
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

    async def scan_loop(self):
        try:
            def on_scan(device):
                ip = device.get("ip")
                if not ip:
                    return
                self.seen_addresses.add(ip)
                self.add_device(device)
            def on_remove(ip):
                self.remove_device(ip)
            await scan(on_scan, on_removed = on_remove)
        except asyncio.CancelledError:
            pass
        except Exception as error:
            QMessageBox.critical(self, "WSS Scan Failed", str(error))
        finally:
            self.scanning = False
            self.scan_task = None
            self.refresh_button_states()

    def add_device(self, device):
        ip = device.get("ip")
        if not ip:
            return
        existing_row = self.find_device_row(ip)
        if existing_row is not None:
            existing_row.update_device(device)
            return
        display_name = self.device_labels.setdefault(
            ip, f"Device {len(self.device_labels) + 1:02d}")
        item = QListWidgetItem()
        device_widget = WSSDeviceRow(device, display_name)

        self.devices_list.addItem(item) 
        self.devices_list.setItemWidget(item, device_widget)

        device_widget.size_hint_changed.connect(lambda: item.setSizeHint(device_widget.sizeHint()))
        item.setSizeHint(device_widget.sizeHint())
        device_widget.connection_requested.connect(self.connect)

        self.connection_state(device_widget)

    def remove_device(self, ip):
        client = self.clients.get(ip)
        if self._has_connection(client) or ip == self.connecting_address:
            return
        for index in range(self.devices_list.count() - 1, -1, -1):
            item = self.devices_list.item(index)
            row = self.devices_list.itemWidget(item)
            if isinstance(row, WSSDeviceRow) and row.device.get("ip") == ip:
                self.devices_list.takeItem(index)
                self.seen_addresses.discard(ip)
                return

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
        self.refresh_button_states()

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
        self.refresh_button_states()
        try:
            client = await connect(ip, self.handle_disconnect, device_info)
            self.clients[ip] = client
            asyncio.create_task(self._wait_disconnect(ip, client))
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
            self.handle_disconnect(ip, client)

    async def _wait_disconnect(self, ip, client):
        await client.wait_closed()
        self.handle_disconnect(ip, client)

    def handle_disconnect(self, ip, client = None):
        current = self.clients.get(ip)
        if current is None or (client is not None and current is not client):
            return
        self.clients.pop(ip, None)
        self.disconnected_client.emit(ip, "WSS")
        row = self.find_device_row(ip)
        if row is not None:
            self.connection_state(row)

    def closeEvent(self, event):
        asyncio.ensure_future(self.stop_scan())
        super().closeEvent(event)
    