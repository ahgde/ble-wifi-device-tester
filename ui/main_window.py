import asyncio

from PySide6.QtWidgets import QMainWindow

from api.session_manager import DeviceSessionManager
from ui.pages.device_page import DevicePage
from ui.pages.device_tabs import DeviceTabs
from ui.windows.ble_scanner import BLEScannerWidget
from ui.windows.ws_scanner import WSScannerWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SGLT Tester")
        self.resize(1200, 700)

        self.session_manager = DeviceSessionManager()

        self.ble_scanner_window = BLEScannerWidget()

        self.device_page = DevicePage(session_manager=self.session_manager, ble_scanner_window=self.ble_scanner_window)

        self.device_tabs = DeviceTabs(self.device_page)

        self.setCentralWidget(self.device_tabs)

        self.ble_scanner_window.connected_client.connect(self.handle_device_connected)
        self.ble_scanner_window.disconnected_client.connect(self.handle_device_disconnected)

        self.wss_scanner_window.connected_client.connect(self.handle_device_connected)
        self.wss_scanner_window.disconnected_client.connect(self.handle_device_disconnected)

        self.session_manager.session_added.connect(self.handle_session_added)
        self.session_manager.session_removed.connect(self.handle_session_removed)

        self.device_page.remove_requested.connect(self._enqueue_remove_session)

        self.showMaximized()

    def handle_device_connected(self, client, address, results):
        if isinstance(results, dict) and results.get("type") == "WSS":
            ip = address
            name = results.get("name")
            if name is None:
                name = "Unknown Device"
            self.session_manager.create_wss_session(ip, client, name)
        else:
            add = address
            row = self.ble_scanner_window.find_device_row(add)
            if row is not None:
                name = row.device.get("name") or "Unknown Device"
            else:
                name = getattr(client, "name", None) or "Unknown Device"
            self.session_manager.create_ble_session(add, client, results, name)

    def handle_device_disconnected(self, identifier, connection_type):
        if connection_type == "BLE":
            self.session_manager.handle_ble_disconnect(identifier)
        elif connection_type == "WSS":
            self.session_manager.handle_wss_disconnect(identifier)

    def handle_session_added(self, session):
        self.device_tabs.add_device(session)

    def handle_session_removed(self, session_id):
        self.device_tabs.remove_device(session_id)

    def _enqueue_remove_session(self, session_id):
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.session_manager.remove_session(session_id))
        except RuntimeError:
            pass