import sqlite3
import uuid

from app_paths import user_data_path


class DeviceRegistry:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = user_data_path("devices.db")
        self.connection = sqlite3.connect(db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                ble_address TEXT UNIQUE,
                serial_no TEXT,
                static_ip TEXT UNIQUE
            )
        """)
        self.connection.commit()

    def find_by_ble_address(self, address):
        return self.connection.execute(
            "SELECT * FROM devices WHERE ble_address = ?",
            (address,)
        ).fetchone()

    def find_by_static_ip(self, ip):
        return self.connection.execute(
            "SELECT * FROM devices WHERE static_ip = ?",
            (ip,)
        ).fetchone()

    def get_device(self, device_id):
        return self.connection.execute(
            "SELECT * FROM devices WHERE device_id = ?",
            (device_id,)
        ).fetchone()

    def create_device(self, ble_address):
        device_id = str(uuid.uuid4())
        self.connection.execute(
            "INSERT INTO devices (device_id, ble_address) VALUES (?, ?)",
            (device_id, ble_address)
        )
        self.connection.commit()
        return device_id

    def update_serial(self, device_id, serial_no):
        self.connection.execute(
            "UPDATE devices SET serial_no = ? WHERE device_id = ?",
            (serial_no, device_id)
        )
        self.connection.commit()

    def update_static_ip(self, device_id, static_ip):
        self.connection.execute(
            "UPDATE devices SET static_ip = ? WHERE device_id = ?",
            (static_ip, device_id)
        )
        self.connection.commit()

    def update_ble_address(self, device_id, address):
        self.connection.execute(
            "UPDATE devices SET ble_address = ? WHERE device_id = ?",
            (address, device_id)
        )
        self.connection.commit()