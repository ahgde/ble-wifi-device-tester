from enum import Enum, auto
import struct
from PySide6.QtCore import QObject, Signal
import asyncio
from api.ble.protocol import WIFI_UUIDS
from api.ble.lock import ble_lock
from api.report_database import ReportDatabase
import uuid

TEST_BLE_PAYLOAD_FIELDS = [
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "test_field_01",
    "test_field_02",
    "test_field_03",
    "test_field_05",
    "test_field_04",
    "test_field_06",
    "test_field_07",
    "test_field_08",
    "total_time",
]

TEST_WSS_PAYLOAD_FIELDS = [
    "device_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "test_field_01",
    "test_field_02",
    "test_field_03",
    "test_field_04",
    "test_field_05",
    "test_field_06",
    "test_field_07",
    "test_field_08",
    "total_time",
    "test_field_09",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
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

WSS_CONFIGURATION_FIELDS = {
    "6e11": ("CONFIG_01", "uint32"),
    "6e12": ("CONFIG_02", "string"),
    "6e13": ("CONFIG_03", "uint32"),
    "6e14": ("CONFIG_04", "float32"),
    "6e15_mf": ("CONFIG_05", "float32"),
    "6e15_cf": ("CONFIG_06", "float32"),
    "6e2a": ("CONFIG_07", "uint32"),
}

REPORT_WSS_PAYLOAD_FIELDS = [
    "device_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "test_field_01",
    "test_field_02",
    "test_field_03",
    "test_field_04",
    "test_field_05",
    "test_field_06",
    "test_field_07",
    "test_field_08",
    "total_time",
    "test_field_09",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
]

WIFI_CONFIGURATION_UUIDS = [
    "6e32",
    "6e34",
    "6e35",
    "6e36",
    "6e37",
]

PARAMETER_FIELDS = {
    "6e01": ("PARAMETER_01", "float32"),
    "6e02": ("PARAMETER_02", "float32"),
    "6e03": ("PARAMETER_03", "uint32"),
    "6e04": ("PARAMETER_04", "uint32"),
    "6e05": ("PARAMETER_05", "float32"),
    "6e06": ("PARAMETER_06", "float32"),
    "6e07": ("PARAMETER_07", "uint32"),
    "6e08": ("PARAMETER_08", "string"),
    "6e09": ("PARAMETER_09", "string"),
    "6e0a": ("PARAMETER_10", "string"),
    "6e0b": ("PARAMETER_11", "string"),
    "6e0c": ("PARAMETER_12", "string"),
}

REPORT_FIELDS = [
    ("rfid", "6e16", "string"),
    ("battery", "6e17", "uint8_t"),
    ("pressure", "6e18", "float32"),
    ("temperature", "6e19", "uint8_t"),
    ("stage_description", "6e1a", "string"),
    ("test_result", "6e1b", "string"),
    ("test_field_01", "6e1c", "float32"),
    ("test_field_02", "6e1d", "float32"),
    ("test_field_03", "6e1e", "float32"),
    ("test_field_05", "6e1f", "float32"),
    ("test_field_06", "6e20", "uint32_t"),
    ("test_field_07", "6e21", "uint32_t"),
    ("test_field_08", "6e22", "uint32_t"),
    ("total_time", "6e23", "uint32_t"),
    ("tester_ids", "6e24", "string"),
    ("date_time", "6e25", "string"),
    ("username", "6e26", "string"),
    ("user_id", "6e27", "string"),
    ("equipment_id", "6e28", "string"),
    ("test_field_09", "6e29", "string"),
    ("test_field_04", "6e30", "float32"),
]

TEST_NONFINAL_STATUSES = {
    None,
    "",
    "Standby",
    "New_test",
    "Ready for testing",
    "Test in Progress",
}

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
    status_updated = Signal(str, str)
    test_data_updated = Signal(dict)
    test_ready_changed = Signal(bool)
    parameters_sent_changed = Signal(bool)
    configuration_saved = Signal(dict)
    report_changed = Signal(dict)
    report_database_changed = Signal()
    wifi_ip_conflict = Signal(str)
    configuration_sent_changed = Signal(bool)
    graph_updated = Signal(list)
    messagebox = Signal(str, str)

    def __init__(self, session_id, name = "Unknown Device", registry= None, parent = None):
        super().__init__(parent)
        self.session_id = session_id
        self.name = name
        self.registry = registry
        self.report_database = ReportDatabase()
        self.serial_no = None
        self.static_ip = None
        self.graph_sample_count = 0
        self.graph_sample_period = 0
        self.graph_overflow_count = 0
        self.latest_graph_sample_period = 0
        self._test_active_for_report = False
        self._report_requested_for_test = False
        self._graph_version = 0
        self.graph_expected_samples = None
        self.ble_client = None
        self.ble_address = None
        self.wss_client = None
        self.wss_address = None

        self.results = {}
        self.latest_values = {}
        self.latest_graph = []
        self.pending_configuration = {}
        self.latest_configuration = {}
        self.graph_samples = []

        self._waiting_for_wss = False
        self._test_running = False
        self._live_updates = False
        self.test_ready = False
        self._configuration_version = 0
        self.current_test_id = None
        self.pending_test_parameters = None
        self._test_notify_active = False
        self._parameters_sent = False
        self._configuration_sent = False
        self._live_test_task = None
        self._report_version = 0
        self.latest_report = None
        self._graph_complete = False

        self.state = DeviceState.DISCONNECTED

    #Connection type handling

    def attach_ble(self, client, address, results=None):
        self.ble_client = client
        self.ble_address = address
        self._test_notify_active = False
        self._live_updates = False
        if results is not None:
            self.results = results or {}
        self._waiting_for_wss = False
        self._test_running = False
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    def attach_wss(self, client, address=None):
        old_task = self._live_test_task
        if old_task is not None and not old_task.done():
            old_task.cancel()
        self.wss_client = client
        self.wss_address = address
        self._waiting_for_wss = False
        self._live_test_task = asyncio.create_task(self._wss_read_loop(client))
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    def detach_ble(self):
        client = self.ble_client
        self._live_updates = False
        self._test_notify_active = False
        self._test_running = False
        self.ble_client = None
        self.ble_address = None
        if client is not None:
            asyncio.create_task(self.stop_ble_notifications(client))
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()
        asyncio.create_task(self.start_ble_notifications())

    def detach_wss(self):
        if self._live_test_task is not None and not self._live_test_task.done():
            self._live_test_task.cancel()
        self._live_test_task = None
        self.wss_client = None
        self.wss_address = None
        self._refresh_state()
        self.transport_changed.emit()
        self.session_changed.emit()

    def has_ble(self):
        return self.ble_client is not None and self.ble_client.is_connected

    def has_wss(self):
        client = self.wss_client
        if client is None:
            return False
        state = getattr(client, "state", None)
        if state is not None:
            return getattr(state, "name", None) == "OPEN"
        return bool(getattr(client, "open", False)) and not bool(getattr(client, "closed", True))
    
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

    @property
    def active_transport(self):
        if self.has_wss():
            return "WSS"
        if self.has_ble():
            return "BLE"
        return None

    #State handlder

    def _set_state(self, state):
        if self.state == state:
            return

        self.state = state
        self.state_changed.emit(state)
        self.session_changed.emit()

    def _refresh_state(self):
        print(
            "STATE REFRESH:",
            "BLE =", self.has_ble(),
            "WSS =", self.has_wss(),
            "ble_client =", self.ble_client,
            "wss_client =", self.wss_client,
        )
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
            return False
        entry = self.find_char_entry(COMMAND_REQUEST_UUID)
        if entry is None:
            print("Command request characteristic was not found.")
            return False
        payload = self._encode_by_type("uint8_t", command)
        if payload is None:
            print(f"Failed to encode command: {command}")
            return False
        client = self.ble_client
        try:
            async with ble_lock:
                if self.ble_client is not client or not client.is_connected:
                    return False
                await client.write_gatt_char(entry["raw_uuid"], payload)
            return True
        except Exception as error:
            print(f"Failed to send BLE command {command}: {error}")
            return False

    # LIVE READER

    async def _wss_read_loop(self, client):
        try:
            async for message in client:
                print(f"{message}")
                if message.startswith(("CONFIG|", "CONFIG_")):
                    config = message.removeprefix("CONFIG|")
                    self._wss_read_configuration(config)
                elif message.startswith("LIVE|"):
                    decoded = self._decode_test_payload_wss(message)
                    test_status = decoded.get("test_status")
                    device_status = decoded.get("device_status")
                    self._handle_test_status(test_status, device_status)
                    self.test_data_updated.emit(decoded)
                    if decoded is None:
                        continue
                    battery = decoded.get("battery")
                    if battery is not None:
                        self.latest_values["battery"] = battery
                        self.session_changed.emit()
                    self.test_data_updated.emit(decoded)
                elif message.startswith("REPORT|"):
                    decoded = self._decode_test_report_wss(message)
                    if decoded is None:
                        continue
                    self.latest_report = decoded
                    self._test_running = False
                    self._refresh_state()
                    self.status_updated.emit(
                        decoded.get("test_status"),
                        decoded.get("device_status"),
                    )
                    self._report_version += 1
                    self.session_changed.emit()
                elif message.startswith(("GRAPH_BEGIN|", "GRAPH_DATA|", "GRAPH_END|")):
                    graph = self._decode_graph_wss(message)
                    if graph is not None:
                        sample_period, samples = graph
                        self.latest_graph_sample_period = sample_period
                        if samples is not None:
                            self.latest_graph = samples
                            self._graph_complete = True
                            self._graph_version += 1
        except asyncio.CancelledError:
            raise
        except Exception as error:
            print(f"Error during WSS messages: {error}")
        finally:
            if self._live_test_task is asyncio.current_task():
                self._live_test_task = None
            if self.wss_client is client:
                self.wss_client = None
                self.wss_address = None
                self._refresh_state()
                self.transport_changed.emit()
                self.session_changed.emit()
        
    #Configuration handling

    async def read_wifi_configuration(self):
        return await self._ble_read_configuration()

    async def _wss_request_configuration(self):
        if self.wss_client is None:
            print("WSS is not connected.")
            return
        self.latest_configuration = {}
        await self.wss_client.send("GET|CONFIG")

    async def _ble_read_configuration(self):
        values = {}
        if self.ble_client is None or not self.ble_client.is_connected:
            return values
        client = self.ble_client
        async with ble_lock:
            for uuid in CONFIGURATION_UUIDS:
                if self.ble_client is not client or not client.is_connected:
                    return values
                char_entry = self.find_char_entry(uuid)
                if char_entry is None:
                    print(f"Configuration characteristic {uuid} was not found.")
                    continue
                try:
                    raw_value = await client.read_gatt_char(char_entry["raw_uuid"])
                except Exception as error:
                    print(f"Failed to read configuration {uuid}: {error}")
                    continue
                value = self._decode_by_type(char_entry["data_type"], raw_value)
                print(f"Configuration found: {uuid}: {value}")
                if value is None:
                    continue
                if isinstance(value, str):
                    value = value.strip()
                    if value == "":
                        continue
                if uuid == "6e15":
                    if not isinstance(value, (tuple, list)) or len(value) != 2:
                        continue
                    values["6e15_mf"] = str(value[0])
                    values["6e15_cf"] = str(value[1])
                    continue
                values[uuid] = value
        self.latest_configuration = dict(values)
        self.session_changed.emit()

    def _wss_read_configuration(self, config):
        if config == "CONFIG_END":
            self._configuration_version += 1
            self.session_changed.emit()
            return True
        if config.startswith("CONFIG_02|"):
            value = config.removeprefix("CONFIG_02|")
            self.latest_configuration["6e12"] = str(value)
        elif config.startswith("CONFIG_03|"):
            value = config.removeprefix("CONFIG_03|")
            self.latest_configuration["6e13"] = int(value)
        elif config.startswith("CONFIG_01|"):
            value = config.removeprefix("CONFIG_01|")
            self.latest_configuration["6e11"] = int(value)
        elif config.startswith("CONFIG_07|"):
            value = config.removeprefix("CONFIG_07|")
            self.latest_configuration["6e2a"] = int(value)
        elif config.startswith("CONFIG_04|"):
            value = config.removeprefix("CONFIG_04|")
            self.latest_configuration["6e14"] = round(float(value), 3)
        elif config.startswith("CONFIG_05|"):
            value = config.removeprefix("CONFIG_05|")
            self.latest_configuration["6e15_mf"] = round(float(value),2)
        elif config.startswith("CONFIG_06|"):
            value = config.removeprefix("CONFIG_06|")
            self.latest_configuration["6e15_cf"] = round(float(value),2)
        return False

    def save_configuration(self, values):
        self.pending_configuration = dict(values) if values else {}
        self.configuration_saved.emit(self.pending_configuration)
        self.session_changed.emit()

    def get_configuration(self):
        return dict(self.pending_configuration) if self.pending_configuration else {}

    async def _send_configuration(self):
        if self.active_transport == "WSS":
            await self._wss_send_configuration()
        elif self.active_transport == "BLE":
            await self._ble_send_configuration()
        else:
            print("No active transport available.")

    async def _ble_send_configuration(self):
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
                payload = self._encode_by_type(char_entry["data_type"], value,)
                if payload is None:
                    print(f"Failed to encode {uuid}: bad value {value!r}")
                    continue
                try:
                    await client.write_gatt_char(char_entry["raw_uuid"], payload,)
                    print(f"Sent configuration {uuid}: {value}")
                except Exception as error:
                    print(f"Failed to send {uuid}: {error}")
                    return
        await self.send_command(TestCommand.SEND_CONFIGURATION)
        self._configuration_sent = True
        self.configuration_sent_changed.emit(True)

    async def _wss_send_configuration(self):
        if self.wss_client is None:
            print("WSS is not connected.")
            return
        if not self.pending_configuration:
            self.messagebox.emit("Empty Configuration", "Fill every configuration and try again.")
            return
        configuration = dict(self.pending_configuration)
        if not configuration.get("6e12"):
            configuration["6e12"] = self.name
        for key, (parameter, data_type) in WSS_CONFIGURATION_FIELDS.items():
            value = configuration.get(key)
            if value in (None, ""):
                print(f"Configuration {key} has no value.")
                continue
            encoded_value = self._encoder_wss(data_type, value)
            if encoded_value is None:
                print(f"Failed to encode Configuration {parameter}: {value!r}")
                continue
            message = f"SET|CONFIG|{parameter}|{encoded_value}"
            try:
                await self.wss_client.send(message)
                print(f"Sent Configuration: {message}")
            except Exception as error:
                print(f"Failed to send Configuration {parameter}: {error}")
                return
        try:
            await self.wss_client.send("CMD|SAVE")
            print("Configuration saved.")
        except Exception as error:
            print(f"Failed to save configuration: {error}")
            return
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
        if self.active_transport == "WSS":
            await self._send_wss_test_parameters()
        elif self.active_transport == "BLE":
            await self._send_ble_test_parameters()
        else:
            print("No active transport available.")

    async def _send_ble_test_parameters(self):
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
                    value_parameter_05 = self.pending_test_parameters.get("6e05")
                    if value_pressure is None or value_parameter_05 is None:
                        return
                    try:
                        value = float(value_pressure) + float(value_parameter_05)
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

    async def _send_wss_test_parameters(self):
        if self.wss_client is None:
            print("WSS is not connected.")
            return
        if not self.pending_test_parameters:
            self.messagebox.emit("Empty Parameter fields",
                "Save test parameters and try again.",)
            return
        parameters = dict(self.pending_test_parameters)
        if not parameters.get("6e12"):
            parameters["6e12"] = self.name
        value_pressure = parameters.get("6e01")
        value_parameter_05 = parameters.get("6e05")

        if value_pressure in (None, "") or value_parameter_05 in (None, ""):
            print("PARAMETER_01 or PARAMETER_05 is missing.")
            return
        try:
            parameters["6e01"] = float(value_pressure) + float(value_parameter_05)
        except (TypeError, ValueError):
            print("Failed to calculate PARAMETER_01 + PARAMETER_05.")
            return
        for key, (parameter, data_type) in PARAMETER_FIELDS.items():
            value = parameters.get(key)
            if value in (None, ""):
                print(f"Parameter {key} has no value.")
                continue
            encoded_value = self._encoder_wss(data_type, value)
            if encoded_value is None:
                print(f"Failed to encode Parameters "
                    f"{parameter}: {value!r}")
                continue
            message = f"SET|TEST|{parameter}|{encoded_value}"
            try:
                await self.wss_client.send(message)
                print(f"Sent Parameter: {message}")
            except Exception as error:
                print(f"Failed to send Parameters"
                    f"{parameter}: {error}")
                return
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
        if self.ble_client is None or not self.ble_client.is_connected:
            print("BLE is not connected")
            return False
        apply_entry = self.find_char_entry("6e38")
        if apply_entry is None:
            print("Wi-Fi configuration is not available for this device")
            return False
        mode = wifi_inputs.get("6e34")
        static_ip = wifi_inputs.get("6e35")
        if mode == 0x01:
            if not static_ip:
                return False
            if self.registry is not None:
                record = self.registry.find_by_static_ip(static_ip)
                if record is not None and record["device_id"] != self.session_id:
                    self.wifi_ip_conflict.emit(static_ip)
                    return False
        async with ble_lock:
            for uuid in WIFI_UUIDS:
                if uuid in ("6e38", "6e39"):
                    continue
                value = wifi_inputs.get(uuid)
                if value is None or value == "":
                    continue
                entry = self.find_char_entry(uuid)
                if entry is None:
                    print(f"Wi-Fi characteristic {uuid} was not found")
                    continue
                payload = self._encode_wifi_value(uuid, value)
                if payload is None:
                    print(f"Failed to encode Wi-Fi value for {uuid}")
                    continue
                await self.ble_client.write_gatt_char(entry["raw_uuid"], payload)
                print(f"Configuration {uuid} sent: {payload}")
            await self.ble_client.write_gatt_char(apply_entry["raw_uuid"], b"\x01")
            print(f"Configuration applied!")
        if mode == 0x01:
            self.static_ip = static_ip
        self._waiting_for_wss = True
        self.session_changed.emit()
        return True
    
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

    def _encoder_wss(self, data_type, value):
        try:
            if data_type == "uint32":
                return str(int(value))
            if data_type == "float32":
                return str(float(value))
            if data_type == "string":
                return str(value)

        except (TypeError, ValueError):
            return None

        return str(value)
    
    #Testpage

    async def start_ble_notifications(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            return
        if self._test_notify_active:
            return
        char_entry = self.find_char_entry(TEST_NOTIFY_UUID)
        if char_entry is None:
            print("This device does not support live test notifications.")
            return
        client = self.ble_client
        try: 
            async with ble_lock:
                if self.ble_client is not client or not client.is_connected:
                    return
                await client.start_notify(char_entry["raw_uuid"], self._on_test_notification)
                self._test_notify_active = True
        except Exception:
            self._test_notify_active = False
            
    async def start_new_test(self):
        if self.active_transport == "WSS":
            await self.start_new_test_wss()
        elif self.active_transport == "BLE":
            await self.start_new_test_ble()
        else:
            print("No active transport available.")

    def _on_test_notification(self, sender, raw_value):
        data = self._decode_test_payload_ble(raw_value)
        battery = data.get("battery")
        if battery is not None:
            self.latest_values["battery"] = battery
            self.session_changed.emit()
        test_status = data.get("test_status")
        device_status = data.get("device_status")
        self._handle_test_status(test_status, device_status)
        self.test_data_updated.emit(data)
        if self._live_updates:
            self.test_data_updated.emit(data)

    def _decode_test_payload_ble(self, raw_value):
        if isinstance(raw_value, (bytes, bytearray)):
            text = raw_value.decode("utf-8", errors="ignore")
        else:
            text = str(raw_value)
        parts = text.split("|")
        return dict(zip(TEST_BLE_PAYLOAD_FIELDS, parts))

    async def start_new_test_ble(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            print("Device is not connected.")
            return
        self.latest_report = None
        self.graph_samples = []
        if not self.pending_test_parameters:
            self.messagebox.emit("Empty Test Parameters", "No test parameters saved. Configure and save parameters first.")
            return
        self._test_active_for_report = True
        self._report_requested_for_test = False
        if not await self.send_command(TestCommand.START):
            self._test_active_for_report = False
            return
        print("\n TEST STARTED. \n")
        self._test_running = True
        self._refresh_state()
        self.test_started.emit()
        self.current_test_id = str(uuid.uuid4())

    def _handle_test_status(self, test_status, device_status):
        self._test_running = test_status == "Test in Progress"
        self._refresh_state()
        self.status_updated.emit(test_status, device_status)

        if (self._test_active_for_report
            and test_status not in TEST_NONFINAL_STATUSES
            and not self._report_requested_for_test):
            self._test_active_for_report = False
            self._report_requested_for_test = True
            asyncio.create_task(self.request_test_report())

    async def abort_test(self):
        if self.active_transport == "WSS":
            if self.wss_client is None:
                print("WSS is not connected.")
                return False
            await self.wss_client.send("CMD|ABORT")
        elif self.active_transport == "BLE":
            if not await self.send_command(TestCommand.ABORT):
                return False
        else:
            print("No active transport available.")
            return False
        print("\n TEST ABORTED \n")
        self._test_running = False
        self._refresh_state()
        self.test_aborted.emit()
        return True

    async def stop_ble_notifications(self, client = None):
        client = client or self.ble_client
        if client is None or not self._test_notify_active:
            return
        char_entry = self.find_char_entry(TEST_NOTIFY_UUID)
        if char_entry is None:
            return
        async with ble_lock:
            try:
                if client.is_connected:
                    await client.stop_notify(char_entry["raw_uuid"])
            except Exception:
                pass
        self._test_notify_active = False

    def _decode_test_payload_wss(self, payload):
        parts = payload.split("|")
        if not parts:
            return None
        values = parts[1:]
        return dict(zip(TEST_WSS_PAYLOAD_FIELDS, values))

    async def start_new_test_wss(self):
        if self.wss_client is None:
            print("WSS is not connected.")
            return
        self.latest_report = None
        self.graph_samples = []
        if not self.pending_test_parameters:
            self.messagebox.emit("Empty Test Parameters", "No test parameters saved. Configure and save parameters first.")
            return
        self._test_active_for_report = True
        self._report_requested_for_test = False
        try:
            await self.wss_client.send("CMD|START")
        except Exception:
            self._test_active_for_report = False
            raise
        print("\n TEST STARTED. \n")
        self._test_running = True
        self._refresh_state()
        self.test_started.emit()
        self.current_test_id = str(uuid.uuid4())

    #Decode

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

    #Reportt

    async def save_test_report(self, report, overwrite=False, new_report=False):
        if not report:
            return False
        report_to_save = dict(report)
        report_to_save["report_values"] = dict(report.get("report_values") or {})
        report_to_save["graph_values"] = list(report.get("graph_values") or [])
        if new_report:
            report_to_save["report_id"] = str(uuid.uuid4())
        elif not report_to_save.get("report_id"):
            return False
        try:
            saved = self.report_database.save_report(report_to_save, overwrite=overwrite)
        except (TypeError, ValueError) as error:
            print(f"Error saving the report: {error}")
            return False
        if saved:
            self.report_database_changed.emit()
            return report_to_save["report_id"]
        return False

    async def request_test_report(self):
        if self.active_transport == "WSS":
            report = await self.request_test_report_wss()
        elif self.active_transport == "BLE":
            report = await self.request_test_report_ble()
        else:
            print("No active transport available.")
            return None
        if report is None:
            return None
        if not self.current_test_id:
            self.current_test_id = str(uuid.uuid4())
        report["report_id"] = self.current_test_id
        report["device_name"] = self.name
        report["transport"] = self.active_transport
        self.latest_report = report
        self.report_changed.emit(report)
        return report

    async def request_test_report_ble(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            self.messagebox.emit("No Report Found", "No report was obtained. Recheck device connection.")
            return None
        if not await self.send_command(TestCommand.VIEW_REPORT):
            return None
        report_values = await self._read_report_ble()
        sample_period, graph_values = await self._read_graph_ble()
        return {
            "report_values": report_values,
            "graph_values": graph_values,
            "sample_period": sample_period,
        }
    
    async def request_test_report_wss(self):
        if self.wss_client is None:
            self.messagebox.emit("No Report Found", "No report was obtained. Recheck device connection.")
            return None
        previous_report_version = self._report_version
        previous_graph_version = self._graph_version
        self.latest_report = None
        self.latest_graph = []
        self.latest_graph_sample_period = None
        self._graph_complete = False
        self.graph_samples = []
        try:
            await self.wss_client.send("CMD|REPORT")
        except Exception as error:
            print(f"Failed to request WSS report: {error}")
            return None
        deadline = asyncio.get_running_loop().time() + 5.0
        while True:
            report_received = self._report_version > previous_report_version
            graph_received = (
                self._graph_version > previous_graph_version
                and self._graph_complete)
            if report_received and graph_received:
                return {
                    "report_values": self.latest_report,
                    "graph_values": self.latest_graph,
                    "sample_period": self.latest_graph_sample_period
                }
            if asyncio.get_running_loop().time() >= deadline:
                print("Timed out waiting for the WSS report and completed graph.")
                return None
            await asyncio.sleep(0.05)

    async def _read_report_ble(self):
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
        header, sample_count = struct.unpack_from("<II", raw_value, 0)
        if header != GRAPH_HEADER:
            print(f"Invalid graph header, 0x{header:08X}")
            return None
        sample_bytes = raw_value[8:]
        sample_length = len(sample_bytes) // 4
        if sample_length == 0:
            return None
        sample_bytes = sample_bytes[:sample_length * 4]
        if sample_count == 0:
            return []
        samples = struct.unpack(f"<{sample_length}f", sample_bytes)
        print(f"Graph header samples: {samples}")
        return list(samples)

    def _decode_test_report_wss(self, payload):
        parts = payload.split("|")
        if not parts or parts[0] != "REPORT":
            return None
        values = parts[1:]
        return dict(zip(REPORT_WSS_PAYLOAD_FIELDS, values))
    
    def _decode_graph_wss(self, message):
        if message.startswith("GRAPH_BEGIN|"):
            sample_count, sample_period, overflow_count = message[12:].split("|")
            print(f"\nsample count: {sample_count}, sample period: {sample_period}, overflow count: {overflow_count}")
            self.graph_sample_count = int(sample_count)
            self.graph_sample_period = int(sample_period)
            self.graph_overflow_count = int(overflow_count)
            self.graph_samples: list[float | None] = [None] * self.graph_sample_count
        if message.startswith("GRAPH_DATA|"):
            sample_index, *sample_values = message[11:].split("|")
            sample_index = int(sample_index)
            if self.graph_sample_count == 0:
                return (self.graph_sample_period, 0), []
            for offset, sample in enumerate(sample_values):
                index = sample_index + offset
                if 0 <= index < self.graph_sample_count:
                    self.graph_samples[index] = float(sample)
        elif message.startswith("GRAPH_END"):
            print(f"graph received and returned!")
            return self.graph_sample_period, self.graph_samples.copy()
        return self.graph_sample_period, None
            
    async def _read_graph_ble(self):
        char_entry = self.find_char_entry(GRAPH_UUID)
        if char_entry is None:
            print("Graph characteristic 6e31 was not found.")
            return None, []
        try:
            async with ble_lock:
                raw_value = await self.ble_client.read_gatt_char(char_entry["raw_uuid"])
        except Exception as error:
            print(f"Failed to read graph characteristic 6e31: {error}")
            return None, []
        if not raw_value:
            return None, []
        samples = self._decode_header(raw_value)
        if samples is None:
            return None, []
        sample_period = None
        self.graph_samples = samples
        self.latest_graph = samples
        self.graph_updated.emit(samples)
        return sample_period, samples

    async def close(self):
        self._waiting_for_wss = False
        self._test_running = False
        self.latest_report = None
        if self._live_test_task is not None:
            if not self._live_test_task.done():
                self._live_test_task.cancel()
                try:
                    await self._live_test_task
                except asyncio.CancelledError:
                    pass
            self._live_test_task = None
        if self.ble_client is not None:
            try:
                await self.stop_ble_notifications()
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
