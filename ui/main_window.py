import asyncio

from PySide6.QtWidgets import QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QApplication
from PySide6.QtGui import QCloseEvent

from app_paths import APP_NAME
from api.session_manager import DeviceSessionManager
from api.logger import setup_logger
from ui.pages.device_page import DevicePage
from ui.pages.reports_page import ReportsPage
from ui.pages.device_tabs import DeviceTabs
from ui.windows.ble_scanner import BLEScannerWidget
from ui.windows.ws_scanner import WSScannerWidget
from ui.windows.reports_window import ReportsWindow
from ui.windows.log_window import LogWindow
from api.report_database import ReportDatabase

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1200, 700)
        self._closing = False
        self._shutdown_task = None


        self.log_window = LogWindow(self)
        self.log_emitter = setup_logger()
        self.log_window.set_emitter(self.log_emitter)
        self.session_manager = DeviceSessionManager()
        self.report_database = ReportDatabase()
        self.ble_scanner_window = BLEScannerWidget()
        self.wss_scanner_window = WSScannerWidget()
        self.device_page = DevicePage(session_manager=self.session_manager, ble_scanner_window=self.ble_scanner_window, wss_scanner_window=self.wss_scanner_window)
        self.reports_window = ReportsWindow(self.report_database)
        self.reports_page = ReportsPage(self.reports_window, self.log_window)
        self.device_tabs = DeviceTabs(self.device_page)

        self.device_page.setObjectName("devicePage")
        central_widget = QWidget()
        central_layout = QHBoxLayout(central_widget)
        central_layout.setContentsMargins(0,0,0,5)
        central_layout.setSpacing(0)

        left_column = QWidget()
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self.device_page)
        left_layout.addWidget(self.reports_page)

        divider = QWidget()
        divider.setFixedWidth(4)
        divider.setStyleSheet("background-color: #2B656B;")

        central_layout.addWidget(left_column, 2)
        central_layout.addWidget(divider)
        central_layout.addWidget(self.device_tabs, 3)
        self.setCentralWidget(central_widget)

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
        session.report_database_changed.connect(self.reports_window.load_reports)
        self.device_tabs.add_device(session)

    def handle_session_removed(self, session_id):
        self.device_tabs.remove_device(session_id)

    def _enqueue_remove_session(self, session_id):
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.session_manager.remove_session(session_id))
        except RuntimeError:
            pass

    def closeEvent(self, event: QCloseEvent):
        if self._closing:
            event.accept()
            return
        event.ignore()
        if self._shutdown_task is None or self._shutdown_task.done():
            self._shutdown_task = asyncio.create_task(self._shutdown())

    async def _shutdown(self):
        try:
            for window in QApplication.topLevelWidgets():
                if window is not self:
                    window.close()
            sessions = list(self.session_manager.get_sessions())
            for session in sessions:
                try:
                    await session.close()
                except Exception as error:
                    pass
            self._closing = True
            self.close()
        except asyncio.CancelledError:
            pass
        except Exception as error:
            self._closing = True
            self.close()
            