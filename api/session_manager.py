from PySide6.QtCore import QObject, Signal

from api.device_session import DeviceSession
from api.device_manager import DeviceRegistry
import uuid

class DeviceSessionManager(QObject):
    session_added = Signal(object)
    session_updated = Signal(object)
    session_id_updated = Signal(str, str, object)
    session_removed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.registry = DeviceRegistry()
        self.sessions = {}
        self.ble_sessions = {}
        self.wss_sessions = {}
        self.serial_sessions = {}

    def create_ble_session(self, address, client, results, name = "Unknown Device"):
        existing_session = self.find_by_ble_address(address)
        if existing_session is not None:
            existing_session.attach_ble(client, address, results)
            return existing_session
        record = self.registry.find_by_ble_address(address)
        if record is not None:
            session_id = record["device_id"]
        else:
            session_id = self.registry.create_device(address)
        session = DeviceSession(session_id = session_id, name = name)
        session.ble_address = address
        if record is not None:
            session.serial_no = record["serial_no"]
            session.static_ip = record["static_ip"]
        session.attach_ble(client, address, results)
        self.sessions[session_id] = session
        self.ble_sessions[address] = session_id
        if session.serial_no:
            self.serial_sessions[session.serial_no] = session_id
        if session.static_ip:
            self.wss_sessions[session.static_ip] = session_id

        session.session_changed.connect(lambda current=session: self._handle_session_changed(current))
        self.session_added.emit(session)
        return session
    
    def create_wss_session(self, ip, client, name= "Unknown Device"):
        existing_session = self.find_by_static_ip(ip)
        if existing_session is not None:
            existing_session.attach_wss(client, ip)
            return existing_session
        record = self.registry.find_by_static_ip(ip)
        if record is not None:
            session_id = record["device_id"]
            existing_session = self.sessions.get(session_id)
            if existing_session is not None:
                existing_session.static_ip = ip
                existing_session.attach_wss(client, ip)
                self.wss_sessions[ip] = session_id
                return existing_session
            session = DeviceSession(session_id=session_id, name=name)
            session.serial_no = record["serial_no"]
            session.ble_address = record["ble_address"]
            session.static_ip = ip
        else:
            session_id = str(uuid.uuid4())
            session = DeviceSession(session_id=session_id, name=name)
            session.static_ip = ip
        session.attach_wss(client, ip)
        self.sessions[session_id] = session
        self.wss_sessions[ip] = session_id
        if session.serial_no:
            self.serial_sessions[session.serial_no] = session_id
        if session.ble_address:
            self.ble_sessions[session.ble_address] = session_id
        session.session_changed.connect(lambda current=session: self._handle_session_changed(current))
        self.session_added.emit(session)
        return session

    def handle_ble_disconnect(self, address):
        session = self.find_by_ble_address(address)
        if session is None:
            return
        try:
            session.detach_ble()
        except Exception as error:
            return

    def handle_wss_disconnect(self, ip):
        session = self.find_by_static_ip(ip)
        if session is None:
            return
        session.detach_wss()

    def get_session(self, session_id):
        return self.sessions.get(session_id)

    def get_sessions(self):
        return list(self.sessions.values())

    def find_by_ble_address(self, address):
        session_id = self.ble_sessions.get(address)
        print(f"session found: {self.sessions.get(session_id)}")
        if session_id is None:
            return None
        return self.sessions.get(session_id)

    def find_by_static_ip(self, ip):
        session_id = self.wss_sessions.get(ip)
        if session_id is not None:
            return self.sessions.get(session_id)
        record = self.registry.find_by_static_ip(ip)
        if record is None:
            return None
        return self.sessions.get(record["device_id"])

    def find_by_serial(self, serial_no):
        session_id = self.serial_sessions.get(serial_no)

        if session_id is None:
            return None

        return self.sessions.get(session_id)

    def is_ip_available(self, session, ip):
        record = self.registry.find_by_static_ip(ip)
        if record is None:
            return True
        return record["device_id"] == session.session_id

    def _handle_session_changed(self, session):
        if session.ble_address:
            self.ble_sessions[session.ble_address] = session.session_id
        if session.static_ip:
            self.registry.update_static_ip(session.session_id, session.static_ip)
            self.wss_sessions[session.static_ip] = session.session_id
        if session.serial_no:
            self.serial_sessions[session.serial_no] = session.session_id
        self.session_updated.emit(session)

    def update_wss_ip(self, session, new_ip):
        new_ip = new_ip.strip()

        if not self.is_ip_available(session, new_ip):
            return False

        old_ip = session.static_ip

        if old_ip and old_ip != new_ip:
            if self.wss_sessions.get(old_ip) == session.session_id:
                self.wss_sessions.pop(old_ip, None)

        self.registry.update_static_ip(session.session_id, new_ip)
        session.static_ip = new_ip
        self.wss_sessions[new_ip] = session.session_id
        session.session_changed.emit()
        return True

    def update_serial(self, session, new_serial):
        new_serial = new_serial.strip()
        old_serial = session.serial_no

        if old_serial and old_serial != new_serial:
            if self.serial_sessions.get(old_serial) == session.session_id:
                self.serial_sessions.pop(old_serial, None)

        self.registry.update_serial(session.session_id, new_serial)
        session.serial_no = new_serial

        if new_serial:
            self.serial_sessions[new_serial] = session.session_id

        session.session_changed.emit()

    async def disconnect_session(self, session_id):
        session = self.sessions.get(session_id)
        if session is None:
            return
        session._test_running = False
        if session.ble_client is not None:
            try:
                await session.ble_client.disconnect()
            except Exception:
                pass
        if session.wss_client is not None:
            try:
                await session.wss_client.close()
            except Exception:
                pass
        session.ble_client = None
        session.wss_client = None
        session._refresh_state()
        session.transport_changed.emit()
        session.session_changed.emit()

    async def remove_session(self, session_id):
        session = self.sessions.get(session_id)
        if session is None:
            return
        await self.disconnect_session(session_id)

        if session.ble_address and self.ble_sessions.get(session.ble_address) == session_id:
            self.ble_sessions.pop(session.ble_address, None)
        if session.serial_no and self.serial_sessions.get(session.serial_no) == session_id:
            self.serial_sessions.pop(session.serial_no, None)
        if session.static_ip and self.wss_sessions.get(session.static_ip) == session_id:
            self.wss_sessions.pop(session.static_ip, None)

        self.sessions.pop(session_id, None)
        self.session_removed.emit(session_id)

