from qasync import asyncSlot

from PySide6.QtCore import Qt, Signal, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)

from api.device_session import DeviceSession

class DeviceButton(QPushButton):
    def __init__(self, session: DeviceSession, parent=None):
        super().__init__(parent)

        self.session = session
        self.device_id = session.session_id

        self.setObjectName("connectedDeviceButton")
        self.setProperty("active", False)
        self.setMinimumHeight(110)
        self.setMaximumHeight(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)

        top_layout = QHBoxLayout()
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(8)

        self.name_label = QLabel()
        self.name_label.setObjectName("connectedDeviceName")
        self.name_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.transport_button = QPushButton()
        self.transport_button.setObjectName("transportBadge")
        self.transport_button.setEnabled(False)
        self.transport_button.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        top_layout.addWidget(self.name_label, 1)
        top_layout.addWidget(self.transport_button)

        bottom_layout = QHBoxLayout()
        bottom_layout.setContentsMargins(0, 0, 0, 0)
        bottom_layout.setSpacing(8)

        self.battery_label = QLabel()
        self.battery_label.setObjectName("deviceInfoLabel")
        self.battery_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.address_label = QLabel()
        self.address_label.setObjectName("deviceInfoLabel")
        self.address_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.address_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.state_button = QPushButton()
        self.state_button.setObjectName("sessionStateBadge")
        self.state_button.setEnabled(False)
        self.state_button.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        bottom_layout.addWidget(self.battery_label)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.address_label)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.state_button)

        layout.addLayout(top_layout)
        layout.addLayout(bottom_layout)

        self.update_session(session)

    def update_session(self, session: DeviceSession):
        self.session = session
        self.device_id = session.session_id
        self.name_label.setText(session.name or "Unknown Device")
        transport = session.active_transport or ""
        if transport == "WSS":
            address = session.wss_address or ""
        elif transport == "BLE":
            address = session.ble_address or ""
        else:
            address = session.wss_address or session.ble_address or ""
        self.transport_button.setVisible(bool(transport))
        if transport:
            self.transport_button.setText(transport)
            self.transport_button.setProperty("transport", transport)
        self.address_label.setText(str(address))
        battery = session.latest_values.get("battery")
        self._update_battery_icon(battery)
        state_name = session.state.name
        self.state_button.setText(state_name.replace("_", " "))
        self.state_button.setProperty("state", state_name)
        self._refresh_style(self.transport_button)
        self._refresh_style(self.state_button)
        self.setToolTip(
            f"Session: {session.session_id}\n"
            f"Address/IP: {address}\n"
            f"State: {state_name}")

    def _update_battery_icon(self, battery):
        pixmap = QPixmap(44, 24)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        outline = QColor("#2B656B")
        painter.setPen(QPen(outline, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(2, 4, 34, 16), 3, 3)
        painter.drawRoundedRect(QRectF(37, 9, 4, 6), 1, 1)

        if battery is None:
            painter.setPen(outline)
            painter.drawText(
                QRectF(2, 4, 34, 16),
                Qt.AlignmentFlag.AlignCenter,
                "?")
        else:
            painter.setPen(outline)
            painter.drawText(
                QRectF(2, 4, 34, 16),
                Qt.AlignmentFlag.AlignCenter,
                f"{int(battery)}")
            level = max(0, min(100, int(battery)))
            if level < 20:
                fill = QColor("#F67474")
            elif level < 50:
                fill = QColor("#FCDE70")
            else:
                fill = QColor("#8BFC8F")

            fill_width = 26 * level / 100
            if fill_width > 0:
                painter.fillRect(QRectF(5, 7, fill_width, 10), fill)

        painter.end()
        self.battery_label.setPixmap(pixmap)
        self.battery_label.setToolTip("Battery level unknown" if battery is None else f"Battery: {level}%")

    def set_active(self, active):
        self.setProperty("active", active)
        self._refresh_style(self)

    def _refresh_style(self, widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()


class DevicePage(QWidget):
    device_requested = Signal(str)
    remove_requested = Signal(str)
    ble_scan_requested = Signal()
    wss_scan_requested = Signal()

    def __init__(self, session_manager=None, ble_scanner_window=None, wss_scanner_window=None, parent=None):
        super().__init__(parent)
        self.session_manager = session_manager
        self.ble_scanner_window = ble_scanner_window
        self.wss_scanner_window = wss_scanner_window

        self._device_buttons = {}
        self._selected_device_id = None
        self._remove_confirmation_pending = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")

        title_layout = QVBoxLayout(title)
        title_layout.setContentsMargins(0,0,0,0)

        title_label = QLabel("Device selector")
        title_label.setObjectName("panelTitleLabel")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_layout.addWidget(title_label)

        layout.addWidget(title)

        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("devicePageScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        self.scroll_content = QWidget()
        self.scroll_content.setObjectName("panelContent")

        self.device_layout = QVBoxLayout(self.scroll_content)
        self.device_layout.setContentsMargins(0,0,0,0)
        self.device_layout.setSpacing(8)
        self.device_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area.setWidget(self.scroll_content)
        layout.addWidget(self.scroll_area, 1)

        bottom_bar = QWidget()
        bottom_bar.setObjectName("deviceBottomBar")

        bottom_layout = QHBoxLayout(bottom_bar)
        bottom_layout.setContentsMargins(0,0,0,0)
        bottom_layout.setSpacing(8)

        self.connect_button = QPushButton("Scan BLE")
        self.connect_button.setObjectName("connectNewDeviceButton")
        self.connect_button.clicked.connect(self._open_ble_scanner)

        self.wss_button = QPushButton("Scan Network")
        self.wss_button.setObjectName("scanNetworkButton")
        self.wss_button.clicked.connect(self._open_wss_scanner)

        self.remove_button = QPushButton("Disconnect")
        self.remove_button.setObjectName("removeSelectedDeviceButton")
        self.remove_button.setObjectName("disconnectSelectedDeviceButton")
        self.remove_button.clicked.connect(self._remove_selected)
        self.remove_button.setEnabled(False)
        self.remove_button.setVisible(False)

        self.connect_button.setFixedHeight(60)
        self.wss_button.setFixedHeight(60)
        self.remove_button.setFixedHeight(60)

        bottom_layout.addWidget(self.connect_button, 1)
        bottom_layout.addWidget(self.wss_button, 1)
        bottom_layout.addWidget(self.remove_button, 1)

        layout.addWidget(bottom_bar)

        if self.session_manager is not None:
            self.session_manager.session_added.connect(self.add_session)
            self.session_manager.session_updated.connect(self.update_session)
            self.session_manager.session_removed.connect(self.remove_session)
            for session in self.session_manager.get_sessions():
                self.add_session(session)
        self._update_remove_button_visibility()

    def add_session(self, session: DeviceSession):
        device_id = session.session_id
        button = self._device_buttons.get(device_id)
        if button is not None:
            button.update_session(session)
            return
        button = DeviceButton(session)
        button.clicked.connect(lambda _checked=False, current_id=device_id: self.device_requested.emit(current_id))
        session.session_changed.connect(lambda current_session=session: self.update_session(current_session))
        self._device_buttons[device_id] = button
        self.device_layout.addWidget(button)
        self._update_remove_button_visibility()

    def update_session(self, session: DeviceSession):
        button = self._device_buttons.get(session.session_id)
        if button is None:
            self.add_session(session)
            return
        button.update_session(session)
        if self._selected_device_id == session.session_id:
            self._refresh_remove_button()

    def remove_session(self, device_id):
        button = self._device_buttons.pop(device_id, None)
        if button is None:
            return
        self.device_layout.removeWidget(button)
        button.deleteLater()
        if self._selected_device_id == device_id:
            self._selected_device_id = None
        self._reset_remove_confirmation()
        self.remove_button.setEnabled(self._selected_device_id is not None)
        self._update_remove_button_visibility()

    def set_selected_device(self, device_id):
        button = self._device_buttons.get(device_id)
        if button is None:
            self._selected_device_id = None
        else:
            self._selected_device_id = device_id
        for current_id, current_button in self._device_buttons.items():
            current_button.set_active(current_id == device_id)
        self._refresh_remove_button()

    def _update_remove_button_visibility(self):
        self.remove_button.setVisible(bool(self._device_buttons))

    def _open_ble_scanner(self):
        if self.ble_scanner_window is None:
            self.ble_scan_requested.emit()
            return

        self.ble_scanner_window.show()
        self.ble_scanner_window.raise_()
        self.ble_scanner_window.activateWindow()

    def _open_wss_scanner(self):
        if self.wss_scanner_window is None:
            self.wss_scan_requested.emit()
            return
        self.wss_scanner_window.show()
        self.wss_scanner_window.raise_()
        self.wss_scanner_window.activateWindow()

    @asyncSlot()
    async def _remove_selected(self):
        if self._selected_device_id is None:
            return
        session = self._get_selected_session()
        if session is None:
            return
        self._pending_session = session
        if session.state.name != "DISCONNECTED":
            self._show_confirmation(
                "Disconnect Device",
                f"Are you sure you want to disconnect {session.name}?",
                self._disconnect_confirmed)
            return

        self._show_confirmation(
            "Remove Device",
            f"Are you sure you want to remove {session.name}?",
            self._remove_confirmed)

    def _get_selected_session(self):
        if self._selected_device_id is None:
            return None
        return self.session_manager.get_session(self._selected_device_id)

    @asyncSlot()
    async def _disconnect_confirmed(self, button):
        if self._message_box.standardButton(button) != QMessageBox.StandardButton.Yes:
            return
        if self._pending_session is None:
            return
        await self.session_manager.disconnect_session(self._pending_session.session_id)
        self._pending_session = None

    @asyncSlot()
    async def _remove_confirmed(self, button):
        if self._message_box.standardButton(button) != QMessageBox.StandardButton.Yes:
            return
        if self._pending_session is None:
            return
        await self.session_manager.remove_session(self._pending_session.session_id)
        self._pending_session = None

    def _reset_remove_confirmation(self):
        self._remove_confirmation_pending = False
        self._refresh_remove_button()

    def _refresh_remove_button(self):
        session = self._get_selected_session()
        if session is None:
            self.remove_button.setEnabled(False)
            self.remove_button.setVisible(False)
            return
        self.remove_button.setEnabled(True)
        self.remove_button.setVisible(True)
        if session.state.name == "DISCONNECTED":
            self.remove_button.setText("Remove Device")
        else:
            self.remove_button.setText("Disconnect")
        self.remove_button.style().unpolish(self.remove_button)
        self.remove_button.style().polish(self.remove_button)
        self.remove_button.update()

    def _show_confirmation(self, title, message, callback):
        self._message_box = QMessageBox(self)
        self._message_box.setIcon(QMessageBox.Icon.Question)
        self._message_box.setWindowTitle(title)
        self._message_box.setText(message)
        self._message_box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        self._message_box.setDefaultButton(QMessageBox.StandardButton.No)
        self._message_box.buttonClicked.connect(callback)
        self._message_box.show()
