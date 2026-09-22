from PySide6.QtCore import QObject, Signal

from api.device_session import DeviceSession


class DeviceSessionManager(QObject):
    session_added = Signal(object)
    session_updated = Signal(object)
    session_removed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.sessions = {}
        self.ble_sessions = {}
        self.serial_sessions = {}

    def create_ble_session(self, address, client, results, name="Unknown Device"):
        existing_session = self.find_by_ble_address(address)

        if existing_session is not None:
            existing_session.attach_ble(
                client,
                address,
                results,
            )
            return existing_session

        session = DeviceSession(
            session_id=address,
            name=name,
        )

        session.attach_ble(
            client,
            address,
            results,
        )

        self.sessions[session.session_id] = session
        self.ble_sessions[address] = session.session_id

        session.session_changed.connect(
            lambda current=session:
            self._handle_session_changed(current)
        )

        self.session_added.emit(session)

        return session

    def attach_wss_session(self, serial_no, client, address=None):
        session = self.find_by_serial(serial_no)
        if session is None:
            return None
        session.attach_wss(client, address,)
        return session

    def handle_ble_disconnect(self, address):
        session = self.find_by_ble_address(address)

        if session is None:
            return

        session.detach_ble()

    def handle_wss_disconnect(self, serial_no):
        session = self.find_by_serial(serial_no)

        if session is None:
            return

        session.detach_wss()

    def get_session(self, session_id):
        return self.sessions.get(session_id)

    def get_sessions(self):
        return list(self.sessions.values())

    def find_by_ble_address(self, address):
        session_id = self.ble_sessions.get(address)

        if session_id is None:
            return None

        return self.sessions.get(session_id)

    def find_by_serial(self, serial_no):
        session_id = self.serial_sessions.get(serial_no)

        if session_id is None:
            return None

        return self.sessions.get(session_id)

    def _handle_session_changed(self, session):
        if session.ble_address:
            self.ble_sessions[session.ble_address] = session.session_id

        if session.serial_no:
            self.serial_sessions[session.serial_no] = session.session_id

        self.session_updated.emit(session)

    async def disconnect_session(self, session_id):
        session = self.sessions.get(session_id)

        if session is None:
            return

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

        ble_address = session.ble_address
        serial_no = session.serial_no

        await session.close()

        if ble_address:
            self.ble_sessions.pop(ble_address, None)

        if serial_no:
            self.serial_sessions.pop(serial_no, None)

        self.sessions.pop(session_id, None)

        self.session_removed.emit(session_id)