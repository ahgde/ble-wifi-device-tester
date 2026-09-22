from enum import Enum, auto
import struct
from PySide6.QtCore import QObject, Signal
import asyncio
from api.ble.protocol import WIFI_UUIDS
from api.ble.lock import ble_lock

TEST_PAYLOAD_FIELDS = [
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "seal_pressure",
    "stbl_start",
    "stbl_end",
    "hold_end",
    "hold_start",
    "fill_time",
    "stbl_time",
    "hold_time",
    "total_time",
]

TEST_PARAMETER_UUIDS = [
    "6e01",
    "6e02",
    "6e03",
    "6e04",
    "6e05",
    "6e06",
    "6e07",
    "6e08",
    "6e09",
    "6e0a",
    "6e0b",
    "6e0c",
]

CONFIGURATION_UUIDS = [
    "6e11",
    "6e12",
    "6e13",
    "6e14",
    "6e15",
    "6e2a",
]

REPORT_FIELDS = [
    ("rfid_uuid", "6e16", "string"),
    ("battery", "6e17", "uint8_t"),
    ("pressure", "6e18", "float32"),
    ("temperature", "6e19", "uint8_t"),
    ("stage_description", "6e1a", "string"),
    ("test_result", "6e1b", "string"),
    ("seal_pressure", "6e1c", "float32"),
    ("stbl_start", "6e1d", "float32"),
    ("stbl_end", "6e1e", "float32"),
    ("hold_end", "6e1f", "float32"),
    ("fill_time", "6e20", "uint32_t"),
    ("stbl_time", "6e21", "uint32_t"),
    ("hold_time", "6e22", "uint32_t"),
    ("total_time", "6e23", "uint32_t"),
    ("tester_ids", "6e24", "string"),
    ("date_time", "6e25", "string"),
    ("username", "6e26", "string"),
    ("user_id", "6e27", "string"),
    ("equipment_id", "6e28", "string"),
    ("port_num", "6e29", "string"),
    ("hold_start", "6e30", "float32"),
]

TEST_NOTIFY_UUID = "6e51"
COMMAND_REQUEST_UUID = "6e0d"
GRAPH_UUID = "6e31"
GRAPH_HEADER = 0xFFFFFFFF

class DeviceState(Enum):
    TEST_RUNNING = auto()
    ACTIVE = auto()
    IDLE = auto()
    DISCONNECTED = auto()

class TestCommand:
    START = 1
    ABORT = 2
    SEND_CONFIGURATION = 3
    VIEW_REPORT = 4

class DeviceSession(QObject):
    state_changed = Signal(object)
    transport_changed = Signal()
    session_changed = Signal()
    parameters_saved = Signal(dict)
    test_started = Signal()
    test_aborted = Signal()
    values_changed = Signal(str, object)
    test_data_updated = Signal(dict)
    test_ready_changed = Signal(bool)
    parameters_sent_changed = Signal(bool)
    configuration_saved = Signal(dict)
    graph_updated = Signal(list)
    configuration_sent_changed = Signal(bool)
    messagebox = Signal(str, str)

    def __init__(self, session_id, name = "Unknown Device", parent = None):
        super().__init__(parent)
        self.session_id = session_id
        self.name = name
        self.serial_no = None
        self.graph_sample_count = 0
        self.graph_expected_samples = None
        self._graph_read_task = None
        self.ble_client = None
        self.ble_address = None
        self.wss_client = None
        self.wss_address = None

        self.results = {}
        self.latest_values = {}
        self.pending_configuration = {}
        self.graph_samples = []

        self._waiting_for_wss = False
        self._test_running = False
        self.test_ready = False
        self.pending_test_parameters = None
        self._test_notify_active = False
        self._parameters_sent = False
        self._configuration_sent = False

        self.state = DeviceState.DISCONNECTED

    def set_client(self, client, results):
        self.ble_client = client
        self.results = results or {}
        self._waiting_for_wss = False
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    #Connection type handling

    def attach_ble(self, client, address, results=None):
        self.ble_client = client
        self.ble_address = address

        if results is not None:
            self.results = results

        self._waiting_for_wss = False
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    def attach_wss(self, client, address=None):
        self.wss_client = client
        self.wss_address = address
        self._waiting_for_wss = False
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    def detach_ble(self):
        self.ble_client = None

        self._refresh_state()

        self.transport_changed.emit()
        self.session_changed.emit()

    def detach_wss(self):
        self.wss_client = None

        self._refresh_state()

        self.transport_changed.emit()
        self.session_changed.emit()

    def has_ble(self):
        return self.ble_client is not None

    def has_wss(self):
        return self.wss_client is not None

    def has_transport(self):
        return self.has_ble() or self.has_wss()

    @property
    def connection_types(self):
        types = set()

        if self.has_ble():
            types.add("BLE")

        if self.has_wss():
            types.add("WSS")

        return types

    #State handlder

    def _set_state(self, state):
        if self.state == state:
            return

        self.state = state
        self.state_changed.emit(state)
        self.session_changed.emit()

    def _refresh_state(self):
        if self._waiting_for_wss:
            self._set_state(DeviceState.IDLE)

        elif self._test_running and self.has_transport():
            self._set_state(DeviceState.TEST_RUNNING)

        elif self.has_transport():
            self._set_state(DeviceState.ACTIVE)

        else:
            self._set_state(DeviceState.DISCONNECTED)

    # Commands

    async def send_command(self, command):
        if self.ble_client is None or not self.ble_client.is_connected:
            print("BLE is not connected.")
            return

        entry = self.find_char_entry(COMMAND_REQUEST_UUID)

        if entry is None:
            print("Command request characteristic was not found.")
            return

        payload = self._encode_by_type(
            "uint8_t",
            command,
        )

        async with ble_lock:
            await self.ble_client.write_gatt_char(
                entry["raw_uuid"],
                payload,
            )

    #Configuration handling

    def save_configuration(self, values):
        self.pending_configuration = dict(values) if values else {}
        self.configuration_saved.emit(self.pending_configuration)
        self.session_changed.emit()

    def get_configuration(self):
        return dict(self.pending_configuration) if self.pending_configuration else {}

    async def _send_configuration(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            print("BLE is not connected.")
            return

        if not self.pending_configuration:
            self.messagebox.emit("Empty Configuration", "Fill every configuration and try again.")
            return

        client = self.ble_client

        async with ble_lock:
            for uuid in CONFIGURATION_UUIDS:
                if self.ble_client is not client or not client.is_connected:
                    print("BLE connection was lost while sending configuration.")
                    return

                char_entry = self.find_char_entry(uuid)

                if char_entry is None:
                    print(f"Characteristic {uuid} was not found.")
                    continue

                if uuid == "6e15":
                    mf = self.pending_configuration.get("6e15_mf")
                    cf = self.pending_configuration.get("6e15_cf")

                    if mf in (None, "") or cf in (None, ""):
                        print("Configuration 6e15 has missing MF or CF value.")
                        continue

                    value = (mf, cf)

                else:
                    value = self.pending_configuration.get(uuid)

                    if value in (None, ""):
                        print(f"Configuration {uuid} has no value.")
                        continue

                payload = self._encode_by_type(
                    char_entry["data_type"],
                    value,
                )

                if payload is None:
                    print(f"Failed to encode {uuid}: bad value {value!r}")
                    continue

                try:
                    await client.write_gatt_char(
                        char_entry["raw_uuid"],
                        payload,
                    )
                    print(f"Sent configuration {uuid}: {value}")

                except Exception as error:
                    print(f"Failed to send {uuid}: {error}")
                    return

        await self.send_command(
            TestCommand.SEND_CONFIGURATION
        )

        self._configuration_sent = True
        self.configuration_sent_changed.emit(True)

    #Parameter handling

    def save_parameters(self, parameters):
        self.pending_test_parameters = dict(parameters) if parameters else {}
        self.test_ready = bool(self.pending_test_parameters)
        self._parameters_sent = False
        self.parameters_sent_changed.emit(False)
        self.parameters_saved.emit(self.pending_test_parameters)
        self.test_ready_changed.emit(self.test_ready)
        self.session_changed.emit()

    def has_saved_parameters(self):
        return bool(self.pending_test_parameters)

    def get_test_parameters(self):
        return dict(self.pending_test_parameters) if self.pending_test_parameters else {}

    async def _send_test_parameters(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            print("BLE is not connected.")
            return

        if not self.pending_test_parameters:
            print("No saved test parameters found. Save and try again.")
            return

        async with ble_lock:
            for uuid in TEST_PARAMETER_UUIDS:
                if uuid not in self.pending_test_parameters:
                    print(f"Test parameter {uuid} is missing.")
                    continue
                value = self.pending_test_parameters[uuid]
                if uuid == "6e01":
                    value_pressure = self.pending_test_parameters.get("6e01")
                    value_stab = self.pending_test_parameters.get("6e06")
                    if value_pressure is None or value_stab is None:
                        return
                    try:
                        value = float(value_pressure) + float(value_stab)
                    except (TypeError, ValueError):
                        return
                if value is None or value == "":
                    print(f"Test parameter {uuid} has no value.")
                    continue
                char_entry = self.find_char_entry(uuid)
                if char_entry is None:
                    print(f"Characteristic {uuid} was not found.")
                    continue
                payload = self._encode_by_type(char_entry["data_type"], value)
                if payload is None:
                    print(f"Failed to encode {uuid}: bad value {value!r}")
                    continue
                try:
                    await self.ble_client.write_gatt_char(char_entry["raw_uuid"],payload,)
                    print(f"Sent parameter {uuid}: {value}")
                except Exception as error:
                    print(f"Failed to send {uuid}: {error}")
        self._parameters_sent = True
        self.parameters_sent_changed.emit(True)

    #services and characteristics

    def find_characteristics(self):
        characteristics = []

        for service in self.results.values():
            for char_entry in service.get("characteristics", {}).values():
                characteristics.append(char_entry)

        return characteristics

    def find_char_entry(self, uuid):
        uuid = uuid.lower()

        for char_entry in self.find_characteristics():
            if char_entry.get("uuid", "").lower() == uuid:
                return char_entry

            if char_entry.get("raw_uuid", "").lower() == uuid:
                return char_entry

        return None

    def set_serial_no(self, serial_no):
        self.serial_no = serial_no
        self.session_changed.emit()

    #Wifi connection handler

    async def apply_wifi_config(self, wifi_inputs):
        if self.ble_client is None:
            print("BLE is not connected")
            return

        async with ble_lock:
            for uuid in WIFI_UUIDS:
                if uuid in ("6e38", "6e39"):
                    continue

                value = wifi_inputs.get(uuid)

                if value is None or value == "":
                    continue

                entry = self.find_char_entry(uuid)

                if entry is None:
                    continue

                payload = self._encode_wifi_value(
                    uuid,
                    value,
                )

                if payload is None:
                    continue

                await self.ble_client.write_gatt_char(
                    entry["raw_uuid"],
                    payload,
                )

            apply_entry = self.find_char_entry("6e38")

            if apply_entry is None:
                print("Wi-Fi Apply characteristic was not found")

            await self.ble_client.write_gatt_char(
                apply_entry["raw_uuid"],
                b"\x01",
            )

        self._waiting_for_wss = True
        self.session_changed.emit()

    #Encoder

    def _encode_by_type(self, data_type, value):
        try:
            if data_type == "uint8_t":
                return struct.pack("<B", int(value))
            if data_type == "uint16_t":
                return struct.pack("<H", int(value))
            if data_type == "uint32_t":
                return struct.pack("<I", int(value))
            if data_type == "float32":
                return struct.pack("<f", float(value))
            if data_type == "2floats":
                mf, cf = value
                return struct.pack("<ff", float(mf), float(cf))
            if data_type == "string":
                return str(value).encode("utf-8")
        except (TypeError, ValueError):
            return None
        return str(value).encode("utf-8")

    def _encode_wifi_value(self, uuid, input):
        if uuid == "6e34":
            try:
                return bytes([int(input)])
            except (TypeError, ValueError):
                return None

        try:
            return str(input).encode("utf-8")
        except Exception:
            return None

    #Testpage

    def _on_test_notification(self, sender, raw_value):
        data = self._decode_test_payload(raw_value)
        battery = data.get("battery")
        if battery is not None:
            self.latest_values["battery"] = battery
            self.session_changed.emit()
        self.test_data_updated.emit(data)

    def _decode_test_payload(self, raw_value):
        if isinstance(raw_value, (bytes, bytearray)):
            text = raw_value.decode("utf-8", errors="ignore")
        else:
            text = str(raw_value)
        parts = text.split("|")
        return dict(zip(TEST_PAYLOAD_FIELDS, parts))

    async def start_new_test(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            print("Device is not connected.")
            return

        if not self.pending_test_parameters:
            self.messagebox.emit("Empty Test Parameters", "No test parameters saved. Configure and save parameters first.")
            return

        char_entry = self.find_char_entry(TEST_NOTIFY_UUID)
        if char_entry is None:
            print("This device does not support live test notifications.")
            return

        async with ble_lock:
            if not self._test_notify_active:
                await self.ble_client.start_notify(char_entry["raw_uuid"], self._on_test_notification)
                self._test_notify_active = True
        await self.send_command(TestCommand.START)
        print("\n TEST STARTED. \n")
        self._test_running = True
        self._refresh_state()
        self.test_started.emit()

    async def abort_test(self):
        await self.send_command(TestCommand.ABORT)
        print("\n TEST ABORTED \n")
        self._test_running = False
        self._refresh_state()
        self.test_aborted.emit()

    async def stop_test_notifications(self):
        if self.ble_client is None or not self._test_notify_active:
            return
        char_entry = self.find_char_entry(TEST_NOTIFY_UUID)
        if char_entry is None:
            return
        async with ble_lock:
            try:
                await self.ble_client.stop_notify(char_entry["raw_uuid"])
            except Exception:
                pass
        self._test_notify_active = False

    #Report

    def _decode_by_type(self, data_type, raw_value):
        try:
            data = bytes(raw_value)
            if data_type == "uint8_t":
                return struct.unpack("<B", data)[0]
            if data_type == "uint16_t":
                return struct.unpack("<H", data)[0]
            if data_type == "uint32_t":
                return struct.unpack("<I", data)[0]
            if data_type == "float32":
                return struct.unpack("<f", data)[0]
            if data_type == "2floats":
                return struct.unpack("<ff", data)
            if data_type == "string":
                return data.decode("utf-8", errors="ignore").rstrip("\x00")
        except (struct.error, TypeError, ValueError):
            return None
        return raw_value

    async def request_test_report(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            self.messagebox.emit("No Report Found", "No report was obtained. Recheck device connection.")
            return None
        await self.send_command(TestCommand.VIEW_REPORT)
        report_values = await self._read_report()
        graph_values = await self._read_graph()
        return {
            "report_values": report_values,
            "graph_values": graph_values,
        }

    async def _read_report(self):
        report_values = {}
        for field_name, uuid, data_type in REPORT_FIELDS:
            char_entry = self.find_char_entry(uuid)
            if char_entry is None:
                print(f"Report characteristic {uuid} not found")
                continue
            try:
                async with ble_lock:
                    raw_value = await self.ble_client.read_gatt_char(char_entry["raw_uuid"])
            except Exception as error:
                print(f"Failed to read report characteristic {uuid}: {error}")
                continue
            value = self._decode_by_type(data_type, raw_value)
            if value is None:
                print(f"Failed to decode report characteristic {uuid}.")
                continue
            report_values[field_name] = value
        return report_values

    def _decode_header(self, raw_value):
        if len(raw_value) < 8:
            print("Graph packet too short.")
            return None, []
        header, sample_count = struct.unpack_from("II", raw_value, 0)
        if header != GRAPH_HEADER:
            print("Invalid graph header, 0x{header:08X}")
            return None, []
        sample_bytes = raw_value[8:]
        sample_length = len(sample_bytes // 4)
        if sample_length == 0:
            return sample_count, []
        samples = struct.unpack(f"{sample_length}", sample_bytes[:len(sample_bytes)])
        return sample_count, list(samples)

    def _decode_graph(self, raw_value):
        sample_count = len(raw_value) // 4
        if sample_count == 0:
            return []
        samples = struct.unpack(f"<{sample_count}f",raw_value[:sample_count * 4])
        return list(samples)

    async def _graph_read_loop(self):
        while self._test_running and self.has_ble():
            complete = await self._read_graph()
            if complete:
                print("Graph report ready.")
                break

    async def _read_graph(self):
        char_entry = self.find_char_entry(GRAPH_UUID)

        if char_entry is None:
            print("Graph characteristic 6e31 was not found.")
            return []

        graph_samples = []
        expected_samples = None
        first_packet = True

        while self.ble_client is not None and self.ble_client.is_connected:
            try:
                async with ble_lock:
                    raw_value = await self.ble_client.read_gatt_char(char_entry["raw_uuid"])
            except Exception as error:
                print(f"Failed to read report graph: {error}")
                return graph_samples

            if first_packet:
                expected_samples, samples = self._decode_header(raw_value)

                if expected_samples is None:
                    return graph_samples

                if expected_samples > 1024:
                    print(f"Invalid graph sample count: {expected_samples}")
                    return graph_samples

                first_packet = False
            else:
                samples = self._decode_header(raw_value)

            remaining_samples = expected_samples - len(graph_samples)

            if remaining_samples <= 0:
                break

            graph_samples.extend(samples[:remaining_samples])

            if len(graph_samples) >= expected_samples:
                break

            await asyncio.sleep(0.2)

        return graph_samples

    async def stop_graph_reading(self):
        if self._graph_read_task is None:
            return

        self._graph_read_task.cancel()

        try:
            await self._graph_read_task
        except asyncio.CancelledError:
            pass

        self._graph_read_task = None

    async def close(self):
        self._waiting_for_wss = False
        self._test_running = False

        if self.ble_client is not None:
            try:
                await self.stop_graph_reading()
                await self.stop_test_notifications()
                await self.ble_client.disconnect()
            except Exception:
                pass

        if self.wss_client is not None:
            try:
                await self.wss_client.close()
            except Exception:
                pass

        self.ble_client = None
        self.wss_client = None

        self._set_state(DeviceState.DISCONNECTED)

