from enum import Enum, auto
import struct
from PySide6.QtCore import QObject, Signal
import asyncio
from api.ble.protocol import WIFI_UUIDS, KNOWN_SERVICES, normalize, is_known
from api.ble.lock import ble_lock
from api.report_database import ReportDatabase
import logging
import uuid
logger = logging.getLogger(__name__)

class DeviceSessionLoggerAdapter(logging.LoggerAdapter):
    def __init__(self, session):
        super().__init__(logger, {})
        self.session = session

    def process(self, msg, kwargs):
        extra = dict(kwargs.get("extra", {}))
        extra["device_name"] = "Device"
        kwargs["extra"] = extra
        return msg, kwargs

TEST_BLE_PAYLOAD_FIELDS = [
    "val_03",
    "val_04",
    "val_05",
    "status_01",
    "status_02",
    "val_06",
    "val_07",
    "val_08",
    "val_10",
    "val_09",
    "val_11",
    "val_12",
    "val_13",
    "val_14",
]

TEST_WSS_PAYLOAD_FIELDS = [
    "val_01",
    "val_02",
    "val_03",
    "val_04",
    "val_05",
    "status_01",
    "status_02",
    "val_06",
    "val_07",
    "val_08",
    "val_09",
    "val_10",
    "val_11",
    "val_12",
    "val_13",
    "val_14",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_id",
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
    "6e2c"
]

WSS_CONFIGURATION_FIELDS = {
    "6e12": ("Configuration 01", "string"),
    "6e13": ("Configuration 02", "uint32"),
    "6e11": ("Configuration 03", "uint32"),
    "6e14": ("Configuration 04", "float32"),
    "6e15_mf": ("Configuration 05", "float32"),
    "6e15_cf": ("Configuration 06", "float32"),
    "6e2a": ("Configuration 07", "uint32"),
    "6e2c": ("Configuration 08", "uint8"),
}

REPORT_WSS_PAYLOAD_FIELDS = [
    "val_01",
    "val_02",
    "val_03",
    "val_04",
    "val_05",
    "status_01",
    "status_02",
    "val_06",
    "val_07",
    "val_08",
    "val_09",
    "val_10",
    "val_11",
    "val_12",
    "val_13",
    "val_14",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_id",
]

WIFI_CONFIGURATION_UUIDS = [
    "6e32",
    "6e34",
    "6e35",
    "6e36",
    "6e37",
]

PARAMETER_FIELDS = {
    "6e01": ("Parameter 01", "float32"),
    "6e02": ("Parameter 02", "float32"),
    "6e03": ("Parameter 03", "uint32"),
    "6e04": ("Parameter 04", "uint32"),
    "6e05": ("Parameter 05", "float32"),
    "6e06": ("Parameter 06", "float32"),
    "6e07": ("Parameter 07", "uint32"),
    "6e08": ("Parameter 08", "string"),
    "6e09": ("Username", "string"),
    "6e0a": ("User ID", "string"),
    "6e0b": ("Equipment ID", "string"),
    "6e0c": ("Port Number", "string"),
}

REPORT_FIELDS = [
    ("val_02", "6e16", "string"),
    ("val_03", "6e17", "uint8_t"),
    ("val_04", "6e18", "float32"),
    ("val_05", "6e19", "uint8_t"),
    ("status_01", "6e1a", "string"),
    ("status_02", "6e1b", "string"),
    ("val_06", "6e1c", "float32"),
    ("val_07", "6e1d", "float32"),
    ("val_08", "6e1e", "float32"),
    ("val_10", "6e1f", "float32"),
    ("val_11", "6e20", "uint32_t"),
    ("val_12", "6e21", "uint32_t"),
    ("val_13", "6e22", "uint32_t"),
    ("val_14", "6e23", "uint32_t"),
    ("val_15", "6e24", "string"),
    ("date_time", "6e25", "string"),
    ("username", "6e26", "string"),
    ("user_id", "6e27", "string"),
    ("equipment_id", "6e28", "string"),
    ("port_num", "6e29", "string"),
    ("val_09", "6e30", "float32"),
]

RESULT_IN_PROGRESS = "Result 04"
RESULT_PASSED = "Result 01"
RESULT_FAILED = "Result 02"
RESULT_ABORTED = "Result 03"
RESULT_IDLE = "Result 05"
RESULT_READY = "Result 06"
TEST_END = {RESULT_PASSED, RESULT_FAILED, RESULT_ABORTED}

TEST_STATUS_ALIASES = {
    "Test_Pass": RESULT_PASSED,
    "Test_Fail": RESULT_FAILED,
    "Fail 1": RESULT_FAILED,
    "Low seal pressure": RESULT_FAILED,
    "BMP Abnormal": RESULT_FAILED,
    "Fillsfty_exceed": RESULT_FAILED,
    "Stabilizing Fail": RESULT_FAILED,
    "Fail 2": RESULT_FAILED,
    "Seal timeout": RESULT_FAILED,
    "Test_Fail_p_drop": RESULT_FAILED,
    "abort": RESULT_ABORTED,
    "Test in Progress": RESULT_IN_PROGRESS,
    "Standby": RESULT_IDLE,
    "New_test": RESULT_READY,
    "Ready for testing": RESULT_READY,
}

DEVICE_STATUS_ALIASES = {
    "Filling": "Status 01",
    "Stabilizing": "Status 02",
    "Hold time": "Status 03",
    "Complete": "Status 04",
    "Standby": "Status 05",
    "ABORT": "Status 05",
}

LEGACY_CONFIGURATION_NAMES = {
    "AUTO_SHUTOFF_TIME": "6e11",
    "DEV_SERIAL_NUMBER": "6e12",
    "REPORT_SERIAL_NUMBER": "6e13",
    "INFL_SEAL_PRES_AVG": "6e14",
    "BMP_CAL_MF": "6e15_mf",
    "BMP_CAL_CF": "6e15_cf",
    "BATTERY_LOW_LIMIT": "6e2a",
    "RFID_DISABLED": "6e2c",
}

LEGACY_PARAMETER_NAMES = {
    "SV_PRESSURE": "6e01",
    "SV_TEMPERATURE": "6e02",
    "HOLD_TIME": "6e03",
    "STABLE_TIME": "6e04",
    "DELTA_PRESSURE": "6e05",
    "STABLE_PRESSURE": "6e06",
    "FILL_SAFETY_TIME": "6e07",
    "DATE_YEAR": "6e08",
    "USERNAME": "6e09",
    "USER_ID": "6e0a",
    "EQUIPMENT_ID": "6e0b",
    "PORT_NUM": "6e0c",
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
    status_01_changed = Signal(bool)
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
        self.session_logger = DeviceSessionLoggerAdapter(self)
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
        self.latest_test_parameters = {}
        self.graph_samples = []

        self._waiting_for_wss = False
        self._test_running = False
        self._status_01_complete = False
        self._live_updates = False
        self.test_ready = False
        self._configuration_version = 0
        self._parameter_version = 0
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
        asyncio.create_task(self._ble_initial_read())

    def attach_wss(self, client, address=None):
        old_task = self._live_test_task
        if old_task is not None and not old_task.done():
            old_task.cancel()
        self.wss_client = client
        self.wss_address = address
        self._waiting_for_wss = False
        self._live_test_task = asyncio.create_task(self._wss_read_loop(client))
        asyncio.create_task(self._wss_request_info())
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
        if self._waiting_for_wss and not self.has_ble:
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
            self.session_logger.error("BLE is not connected.", extra={"classification": "ERROR", "type": "BLE"})
            return False
        entry = self.find_char_entry(COMMAND_REQUEST_UUID)
        if entry is None:
            self.session_logger.debug("Operation channel is unavailable.", extra={"classification": "DEV", "type": "BLE"})
            return False
        payload = self._encode_by_type("uint8_t", command)
        if payload is None:
            self.session_logger.error("Failed to encode operation.", extra={"classification": "ERROR", "type": "BLE"})
            return False
        client = self.ble_client
        try:
            async with ble_lock:
                if self.ble_client is not client or not client.is_connected:
                    return False
                await client.write_gatt_char(entry["raw_uuid"], payload)
            return True
        except Exception as error:
            self.session_logger.error(f"Failed to send operation: {error}", extra={"classification": "ERROR", "type": "BLE"})
            return False

    # LIVE READER

    async def _wss_read_loop(self, client):
        try:
            async for message in client:
                self.session_logger.info("Received message.", extra={"classification": "LIVE", "type": "MESSAGE"})
                if message.startswith(("CONFIG|","CONFIG_")):
                    config = message.removeprefix("CONFIG|")
                    self._wss_read_configuration(config)
                elif message.startswith("TEST|"):
                    parameter = message.removeprefix("TEST|")
                    self._wss_read_test_parameters(parameter)
                elif message.startswith("LIVE|"):
                    decoded = self._decode_test_payload_wss(message)
                    if decoded is None:
                        continue
                    self._normalize_status_fields(decoded)
                    test_status = decoded.get("status_02")
                    device_status = decoded.get("status_01")
                    self._handle_test_status(test_status, device_status)
                    val_03 = decoded.get("val_03")
                    if val_03 is not None:
                        self.latest_values["val_03"] = val_03
                        self.session_changed.emit()
                    self.test_data_updated.emit(decoded)
                elif message.startswith("REPORT|"):
                    decoded = self._decode_test_report_wss(message)
                    if decoded is None:
                        continue
                    self._normalize_status_fields(decoded)
                    self.latest_report = decoded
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
                elif message.startswith("ACK|"):
                    ack = message.removeprefix("ACK|")
                    if ack.startswith(("STATUS|01|", "SEAL_COMPLETE|")):
                        self._status_01_complete = True
                        self.status_01_changed.emit(self._status_01_complete)
                    elif ack.startswith("CMD|START|"):
                        ack1 = ack.removeprefix("CMD|START|")
                        if ack1 in ("STATUS|01|1", "SEAL_STATUS|1"):
                            self._status_01_complete = True
                            self.status_01_changed.emit(True)
                            self.test_ready = True
                            self.test_ready_changed.emit(self.test_ready)
                        elif ack1 in ("STATUS|01|0", "SEAL_STATUS|0"):
                            self._status_01_complete = False
                            self.status_01_changed.emit(False)
                            self._test_running = False
                            self._test_active_for_report = False
                            self._report_requested_for_test = False
                            self._refresh_state()
                            self.test_ready = False
                            self.test_ready_changed.emit(False)
                        elif ack1 in ("ALREADY_RUNNING", "LOW_BATTERY|1"):
                            self._test_running = False
                            self._test_active_for_report = False
                            self._report_requested_for_test = False
                            self._refresh_state()
                            self.test_ready = False
                            self.test_ready_changed.emit(False)
                    elif ack == "CMD|ABORT":
                        self.test_aborted = True
                        self._test_running = False
                        self._handle_test_status(RESULT_ABORTED, "Status 05")
                        self._refresh_state()
                    elif ack == "CMD|FAIL":
                        self._test_running = False
                        self._handle_test_status(RESULT_FAILED, "Status 06")
                        self._refresh_state()
                    elif ack == "CMD|PASS":
                        self._test_running = False
                        self._handle_test_status(RESULT_PASSED, "Status 04")
                        self._refresh_state()
        except asyncio.CancelledError:
            raise
        except Exception as error:
            self.session_logger.error(f"Error while receiving live data: {error}", extra={"classification": "ERROR", "type": "WSS"})
        finally:
            if self._live_test_task is asyncio.current_task():
                self._live_test_task = None
            if self.wss_client is client:
                self.wss_client = None
                self.wss_address = None
                self._refresh_state()
                self.transport_changed.emit()
                self.session_changed.emit()

    async def _ble_initial_read(self):
        if self.ble_client is not None and self.ble_client.is_connected:
            await self._ble_read_configuration()
            self.session_logger.info(f"Current device configuration has been read.", extra={"classification": "INFO", "type": "CONFIG"})
            await self._ble_read_test_parameters()
            self.session_logger.info(f"Current test parameters have been read.", extra={"classification": "INFO", "type": "PARAMETER"})
            await self.start_ble_notifications()

    #Configuration handling

    async def read_wifi_configuration(self):
        return await self._ble_read_configuration()

    async def _wss_request_info(self):
        if self.wss_client is None:
            self.session_logger.error("WSS is not connected.", extra={"classification": "ERROR", "type": "WSS"})
            return
        await self.wss_client.send("GET|CONFIG")
        await self.wss_client.send("GET|TEST")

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
                    self.session_logger.warning("Configuration unavailable.", extra={"classification": "WARNING", "type": "CONFIG"})
                    continue
                try:
                    raw_value = await client.read_gatt_char(char_entry["raw_uuid"])
                except Exception as error:
                    self.session_logger.error(f"Failed to read configuration: {error}", extra={"classification": "ERROR", "type": "CONFIG"})
                    continue
                value = self._decode_by_type(char_entry["data_type"], raw_value)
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
                if uuid == "6e2c":
                    value = raw_value.hex().upper()
                values[uuid] = value
        self.latest_configuration = dict(values)
        self.session_changed.emit()
        return values

    def _wss_read_configuration(self, config):
        if config == "CONFIG_END":
            self._configuration_version += 1
            self.session_changed.emit()
            self.session_logger.info(f"Current device configuration has been read.", extra={"classification": "INFO", "type": "CONFIG"})
            return True
        try:
            name, value = config.split("|", 1)
            uuid = next(
                (key for key, (field_name, _data_type) in WSS_CONFIGURATION_FIELDS.items()
                 if field_name == name),
                None)
            if uuid is None:
                uuid = LEGACY_CONFIGURATION_NAMES.get(name)
            if uuid is None:
                self.session_logger.warning("Unknown configuration field received.", extra={"classification": "WARNING", "type": "CONFIG"})
                return False
            data_type = WSS_CONFIGURATION_FIELDS[uuid][1]
            if data_type == "string":
                decoded_value = value
            elif data_type in ("float32",):
                decoded_value = round(float(value), 3 if uuid == "6e14" else 2)
            else:
                decoded_value = int(value)
            if uuid == "6e2c":
                decoded_value = "01" if decoded_value else "00"
            self.latest_configuration[uuid] = decoded_value
        except (TypeError, ValueError):
            self.session_logger.warning("Invalid configuration value received.", extra={"classification": "WARNING", "type": "CONFIG"})
        return False

    def save_configuration(self, values):
        self.pending_configuration = dict(values) if values else {}
        self.configuration_saved.emit(self.pending_configuration)
        self.session_changed.emit()

    def get_configuration(self):
        if self.pending_configuration:
            return dict(self.pending_configuration)
        return dict(self.latest_configuration)

    async def _send_configuration(self):
        if self.active_transport == "WSS":
            await self._wss_send_configuration()
        elif self.active_transport == "BLE":
            await self._ble_send_configuration()
        else:
            self.session_logger.debug("No active transport available.", extra={"classification": "DEV", "type": "CONFIG"})

    async def _ble_send_configuration(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            self.session_logger.error("Bluetooth is not connected.", extra={"classification": "ERROR", "type": "BLE"})
            return
        if not self.pending_configuration:
            self.messagebox.emit("Empty Configuration", "Fill every configuration and try again.")
            return
        client = self.ble_client
        async with ble_lock:
            for uuid in CONFIGURATION_UUIDS:
                if self.ble_client is not client or not client.is_connected:
                    self.session_logger.error("BLE connection was lost while sending configuration.", extra={"classification": "ERROR", "type": "BLE"})
                    return
                char_entry = self.find_char_entry(uuid)
                if char_entry is None:
                    self.session_logger.warning("Configuration unavailable.", extra={"classification": "WARNING", "type": "CONFIG"})
                    continue
                if uuid == "6e15":
                    mf = self.pending_configuration.get("6e15_mf")
                    cf = self.pending_configuration.get("6e15_cf")
                    if mf in (None, "") or cf in (None, ""):
                        continue
                    value = (mf, cf)
                else:
                    value = self.pending_configuration.get(uuid)
                    if value in (None, ""):
                        continue
                payload = self._encode_by_type(char_entry["data_type"], value,)
                if payload is None:
                    self.session_logger.error("Failed to encode configuration value.", extra={"classification": "ERROR", "type": "CONFIG"})
                    continue
                try:
                    await client.write_gatt_char(char_entry["raw_uuid"], payload,)
                    self.session_logger.info("Configuration sent.", extra={"classification": "INFO", "type": "CONFIG"})
                except Exception as error:
                    self.session_logger.error(f"Failed to send configuration: {error}", extra={"classification": "ERROR", "type": "CONFIG"})
                    return
        await self.send_command(TestCommand.SEND_CONFIGURATION)
        self.session_logger.info(f"Configurations Saved.", extra={"classification": "ERROR", "type": "CONFIG"})
        self._configuration_sent = True
        self.configuration_sent_changed.emit(True)

    async def _wss_send_configuration(self):
        if self.wss_client is None:
            self.session_logger.error("WSS is not connected.", extra={"classification": "ERROR", "type": "WSS"})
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
                self.session_logger.warning("A configuration value is missing.", extra={"classification": "WARNING", "type": "CONFIG"})
                continue
            encoded_value = self._encoder_wss(data_type, value)
            if encoded_value is None:
                self.session_logger.warning("Failed to encode configuration value.", extra={"classification": "WARNING", "type": "CONFIG"})
                continue
            message = f"SET|CONFIG|{parameter}|{encoded_value}"
            try:
                await self.wss_client.send(message)
                self.session_logger.info("Configuration sent.", extra={"classification": "INFO", "type": "CONFIG"})
            except Exception as error:
                self.session_logger.error(f"Failed to send configuration: {error}", extra={"classification": "ERROR", "type": "CONFIG"})
                return
        try:
            await self.wss_client.send("CMD|SAVE")
            self.session_logger.info("Configuration saved.", extra={"classification": "INFO", "type": "CONFIG"})
        except Exception as error:
            self.session_logger.error(f"Failed to save configuration: {error}", extra={"classification": "ERROR", "type": "CONFIG"})
            return
        self._configuration_sent = True
        self.configuration_sent_changed.emit(True)

    #Parameter handling

    async def _ble_read_test_parameters(self):
        values = {}
        if self.ble_client is None or not self.ble_client.is_connected:
            return values
        client = self.ble_client
        async with ble_lock:
            for uuid in TEST_PARAMETER_UUIDS:
                if self.ble_client is not client or not client.is_connected:
                    return values
                char_entry = self.find_char_entry(uuid)
                if char_entry is None:
                    self.session_logger.warning("Parameter unavailable.", extra={"classification": "WARNING", "type": "PARAMETER"})
                    continue
                try:
                    raw_value = await client.read_gatt_char(char_entry["raw_uuid"])
                except Exception as error:
                    self.session_logger.warning(f"Failed to read parameter: {error}", extra={"classification": "WARNING", "type": "PARAMETER"})
                    continue
                value = self._decode_by_type(char_entry["data_type"], raw_value)
                if value is None:
                    continue
                if isinstance(value, str):
                    value = value.strip()
                    if not value:
                        continue
                values[uuid] = value
        self.latest_test_parameters = dict(values)
        self.session_changed.emit()
        self.session_logger.info(f"Current test parameters have been read.", extra={"classification": "INFO", "type": "PARAMETER"})
        return values

    def _wss_read_test_parameters(self, parameter):
        if parameter in ("END", "PARAMETER|END"):
            self._parameter_version += 1
            self.session_changed.emit()
            self.session_logger.info(f"Current test parameters have been read.", extra={"classification": "INFO", "type": "PARAMETER"})
            return True
        try:
            name, value = parameter.split("|", 1)
            uuid = next(
                (key for key, (field_name, _data_type) in PARAMETER_FIELDS.items()
                 if field_name == name),
                None)
            if uuid is None:
                uuid = LEGACY_PARAMETER_NAMES.get(name)
            if uuid is None:
                self.session_logger.warning("Unknown parameter field received.", extra={"classification": "WARNING", "type": "PARAMETER"})
                return False
            data_type = PARAMETER_FIELDS[uuid][1]
            if data_type == "string":
                decoded_value = value
            elif data_type == "float32":
                decoded_value = round(float(value), 3)
            else:
                decoded_value = int(value)
            self.latest_test_parameters[uuid] = decoded_value
        except (TypeError, ValueError):
            self.session_logger.warning("Invalid parameter value received.", extra={"classification": "WARNING", "type": "PARAMETER"})
        return False

    def save_parameters(self, parameters):
        self.pending_test_parameters = dict(parameters) if parameters else {}
        self._parameters_sent = False
        self.parameters_sent_changed.emit(False)
        self.parameters_saved.emit(self.pending_test_parameters)
        self.session_changed.emit()

    def has_saved_parameters(self):
        return bool(self.pending_test_parameters)

    def get_test_parameters(self):
        if self.pending_test_parameters:
            return dict(self.pending_test_parameters)
        return dict(self.latest_test_parameters)

    async def _send_test_parameters(self):
        if self.active_transport == "WSS":
            await self._send_wss_test_parameters()
        elif self.active_transport == "BLE":
            await self._send_ble_test_parameters()
        else:
            self.session_logger.error("No active transport available.", extra={"classification": "ERROR", "type": "PARAMETER"})

    async def _send_ble_test_parameters(self):
        if self.ble_client is None or not self.ble_client.is_connected:
            self.session_logger.error("BLE is not connected.", extra={"classification": "ERROR", "type": "BLE"})
            return
        if not self.pending_test_parameters:
            return
        async with ble_lock:
            for uuid in TEST_PARAMETER_UUIDS:
                if uuid not in self.pending_test_parameters:
                    self.session_logger.warning("A parameter is missing.", extra={"classification": "WARNING", "type": "PARAMETER"})
                    continue
                value = self.pending_test_parameters[uuid]
                if uuid == "6e01":
                    parameter_01 = self.pending_test_parameters.get("6e01")
                    parameter_05 = self.pending_test_parameters.get("6e05")
                    if parameter_01 is None or parameter_05 is None:
                        return
                    try:
                        value = float(parameter_01) + float(parameter_05)
                    except (TypeError, ValueError):
                        return
                if value is None or value == "":
                    self.session_logger.warning("A parameter has no value.", extra={"classification": "WARNING", "type": "PARAMETER"})
                    continue
                char_entry = self.find_char_entry(uuid)
                if char_entry is None:
                    self.session_logger.warning("Parameter unavailable.", extra={"classification": "WARNING", "type": "PARAMETER"})
                    continue
                payload = self._encode_by_type(char_entry["data_type"], value)
                if payload is None:
                    self.session_logger.error("Failed to encode parameter value.", extra={"classification": "ERROR", "type": "PARAMETER"})
                    continue
                try:
                    await self.ble_client.write_gatt_char(char_entry["raw_uuid"],payload,)
                    self.session_logger.info("Parameter sent.", extra={"classification": "INFO", "type": "PARAMETER"})
                except Exception as error:
                    self.session_logger.warning(f"Failed to send parameter: {error}", extra={"classification": "WARNING", "type": "PARAMETER"})
        self._parameters_sent = True
        self.parameters_sent_changed.emit(True)

    async def _send_wss_test_parameters(self):
        if self.wss_client is None:
            self.session_logger.error("WSS is not connected.", extra={"classification": "ERROR", "type": "WSS"})
            return
        if not self.pending_test_parameters:
            self.messagebox.emit("Empty Parameter fields",
                "Save test parameters and try again.",)
            return
        parameters = dict(self.pending_test_parameters)
        if not parameters.get("6e12"):
            parameters["6e12"] = self.name
        parameter_01 = parameters.get("6e01")
        parameter_05 = parameters.get("6e05")
        if parameter_01 in (None, "") or parameter_05 in (None, ""):
            return
        try:
            parameters["6e01"] = float(parameter_01) + float(parameter_05)
        except (TypeError, ValueError):
            return
        for key, (parameter, data_type) in PARAMETER_FIELDS.items():
            value = parameters.get(key)
            if value in (None, ""):
                self.session_logger.warning("A parameter has no value.", extra={"classification": "WARNING", "type": "PARAMETER"})
                continue
            encoded_value = self._encoder_wss(data_type, value)
            if encoded_value is None:
                self.session_logger.warning("Failed to encode parameter value.", extra={"classification": "WARNING", "type": "PARAMETER"})
                continue
            message = f"SET|TEST|{parameter}|{encoded_value}"
            try:
                await self.wss_client.send(message)
                self.session_logger.info("Parameter sent.", extra={"classification": "INFO", "type": "PARAMETER"})
            except Exception as error:
                self.session_logger.error(f"Failed to send parameter: {error}", extra={"classification": "ERROR", "type": "PARAMETER"})
                return
        self._parameters_sent = True
        self.parameters_sent_changed.emit(True)

    #services and characteristics

    def find_characteristics(self):
        if self.ble_client is None:
            return []
        if not self.ble_client.is_connected:
            return []
        characteristics = []
        service_index = 0
        for service in self.ble_client.services:
            service_uuid = normalize(service.uuid)
            if service_uuid.startswith("180"):
                continue
            service_index += 1
            service_known = is_known(service_uuid)
            characteristic_index = 0
            service_characteristics = {}
            for characteristic in service.characteristics:
                char_uuid = normalize(characteristic.uuid)
                if char_uuid.startswith("2a"):
                    continue
                characteristic_index += 1
                if service_known and is_known(service.uuid, characteristic.uuid):
                    known_entry = KNOWN_SERVICES[service_uuid]["characteristics"][char_uuid]
                    char_entry = {
                        "uuid": char_uuid,
                        "raw_uuid": str(characteristic.uuid),
                        "name": f"Characteristic {characteristic_index:02d}",
                        "data_type": known_entry.get("data_type", "string"),
                        "value": None,
                    }
                else:
                    char_entry = {
                        "uuid": char_uuid,
                        "raw_uuid": str(characteristic.uuid),
                        "name": f"Characteristic {characteristic_index:02d}",
                        "data_type": "unknown",
                        "value": None,
                    }
                service_characteristics[char_uuid] = char_entry
                characteristics.append(char_entry)
            self.results[service_uuid] = {
                "uuid": service_uuid,
                "raw_uuid": str(service.uuid),
                "name": f"Service {service_index:02d}",
                "characteristics": service_characteristics,}
        return characteristics

    def find_char_entry(self, uuid):
        uuid = normalize(uuid)
        for char_entry in self.find_characteristics():
            if char_entry.get("uuid") == uuid:
                return char_entry
            if normalize(char_entry.get("raw_uuid")) == uuid:
                return char_entry
        return None

    def set_serial_no(self, serial_no):
        self.serial_no = serial_no
        self.session_changed.emit()

    #Wifi connection handler

    async def apply_wifi_config(self, wifi_inputs):
        if self.ble_client is None or not self.ble_client.is_connected:
            self.session_logger.error("BLE is not connected", extra={"classification": "ERROR", "type": "CONFIG"})
            return False
        apply_entry = self.find_char_entry("6e38")
        if apply_entry is None:
            self.session_logger.warning("This configuration is unavailable.", extra={"classification": "WARNING", "type": "CONFIG"})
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
                    self.session_logger.warning("Configuration unavailable.", extra={"classification": "WARNING", "type": "CONFIG"})
                    continue
                payload = self._encode_wifi_value(uuid, value)
                if payload is None:
                    self.session_logger.warning("Failed to encode configuration value.", extra={"classification": "WARNING", "type": "CONFIG"})
                    continue
                await self.ble_client.write_gatt_char(entry["raw_uuid"], payload)
                self.session_logger.info("Configuration sent.", extra={"classification": "INFO", "type": "CONFIG"})
            await self.ble_client.write_gatt_char(apply_entry["raw_uuid"], b"\x01")
            self.session_logger.info("Configuration applied.", extra={"classification": "INFO", "type": "CONFIG"})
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
            if data_type == "uint8":
                return str(int(value))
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
            self.session_logger.warning("Live updates are unavailable.", extra={"classification": "WARNING", "type": "BLE"})
            return
        client = self.ble_client
        try: 
            async with ble_lock:
                if self.ble_client is not client or not client.is_connected:
                    return
                await client.start_notify(char_entry["raw_uuid"], self._on_test_notification)
                self._test_notify_active = True
                self.session_logger.info("Live notifications started.", extra={"classification": "INFO", "type": "BLE"})
        except Exception:
            self._test_notify_active = False
            
    async def start_new_test(self):
        if self.active_transport == "WSS":
            await self.start_new_test_wss()
        elif self.active_transport == "BLE":
            await self.start_new_test_ble()

    def _on_test_notification(self, sender, raw_value):
        message = raw_value.decode("utf-8", errors="ignore") if isinstance(raw_value, (bytes, bytearray)) else str(raw_value)
        self.session_logger.info("Received message.", extra = {"classification": "LIVE", "type": "MESSAGE"})
        if message.startswith(("CONFIG|", "CONFIG_")):
            self._wss_read_configuration(message.removeprefix("CONFIG|"))
        elif message.startswith("TEST|"):
            self._wss_read_test_parameters(message.removeprefix("TEST|"))
        elif message.startswith("REPORT|"):
            decoded = self._decode_test_report_wss(message)
            if decoded is not None:
                self._normalize_status_fields(decoded)
                self.latest_report = decoded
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
        elif message.startswith("ACK|"):
            ack = message.removeprefix("ACK|")
            if ack.startswith(("STATUS|01|", "SEAL_COMPLETE|")):
                self._status_01_complete = True
                self.status_01_changed.emit(True)
            elif ack.startswith("CMD|START|"):
                ack1 = ack.removeprefix("CMD|START|")
                if ack1 in ("STATUS|01|1", "SEAL_STATUS|1"):
                    self._status_01_complete = True
                    self.status_01_changed.emit(True)
                    self.test_ready = True
                    self.test_ready_changed.emit(True)
                elif ack1 in ("STATUS|01|0", "SEAL_STATUS|0"):
                    self._status_01_complete = False
                    self.status_01_changed.emit(False)
                    self._test_running = False
                    self._test_active_for_report = False
                    self._report_requested_for_test = False
                    self._refresh_state()
                    self.test_ready = False
                    self.test_ready_changed.emit(False)
                elif ack1 in ("ALREADY_RUNNING", "LOW_BATTERY|1"):
                    self._test_running = False
                    self._test_active_for_report = False
                    self._report_requested_for_test = False
                    self._refresh_state()
                    self.test_ready = False
                    self.test_ready_changed.emit(False)
            elif ack == "CMD|ABORT":
                self._test_running = False
                self._handle_test_status(RESULT_ABORTED, "Status 05")
                self._refresh_state()
                self.test_aborted = True
            elif ack == "CMD|FAIL":
                self._test_running = False
                self._handle_test_status(RESULT_FAILED, "Status 06")
                self._refresh_state()
            elif ack == "CMD|PASS":
                self._test_running = False
                self._handle_test_status(RESULT_PASSED, "Status 04")
                self._refresh_state()
        else:
            data = self._decode_test_payload_ble(raw_value)
            self.session_logger.info("Received update.", extra={"classification": "LIVE", "type": "MESSAGE"})
            self._normalize_status_fields(data)
            val_03 = data.get("val_03")
            if val_03 is not None:
                self.latest_values["val_03"] = val_03
                self.session_changed.emit()
            self._handle_test_status(data.get("status_02"), data.get("status_01"))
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
            self.session_logger.error("Device is not connected.", extra={"classification": "ERROR", "type": "BLE"})
            return
        if not self._test_notify_active:
            await self.start_ble_notifications()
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
        self.session_logger.info("\n TEST STARTED. \n", extra={"classification": "INFO", "type": "TEST"})
        self._test_running = True
        self._refresh_state()
        self.test_started.emit()
        self.current_test_id = str(uuid.uuid4())

    def _handle_test_status(self, test_status, device_status):
        test_status = TEST_STATUS_ALIASES.get(test_status, test_status)
        device_status = DEVICE_STATUS_ALIASES.get(device_status, device_status)
        self._test_running = test_status == RESULT_IN_PROGRESS
        self._refresh_state()
        self.status_updated.emit(test_status, device_status)

        if (self._test_active_for_report
            and test_status in TEST_END
            and not self._report_requested_for_test):
            self._test_active_for_report = False
            self._report_requested_for_test = True
            asyncio.create_task(self.request_test_report())

    def _normalize_status_fields(self, values):
        test_status = values.get("status_02")
        if test_status not in (None, ""):
            if test_status not in TEST_STATUS_ALIASES and not test_status.startswith("Result "):
                self.session_logger.warning("Unknown result value received.", extra={"classification": "WARNING", "type": "TEST"})
            values["status_02"] = TEST_STATUS_ALIASES.get(
                test_status,
                test_status if test_status.startswith("Result ") else RESULT_FAILED)
        device_status = values.get("status_01")
        if device_status not in (None, ""):
            if device_status not in DEVICE_STATUS_ALIASES and not device_status.startswith("Status "):
                self.session_logger.warning("Unknown status value received.", extra={"classification": "WARNING", "type": "TEST"})
            values["status_01"] = DEVICE_STATUS_ALIASES.get(
                device_status,
                device_status if device_status.startswith("Status ") else "Status 06")

    async def abort_test(self):
        if self.active_transport == "WSS":
            if self.wss_client is None:
                self.session_logger.error("WSS is not connected.", extra={"classification": "ERROR", "type": "WSS"})
                return False
            await self.wss_client.send("CMD|ABORT")
        elif self.active_transport == "BLE":
            if not await self.send_command(TestCommand.ABORT):
                return False
        else:
            self.session_logger.error("No active transport available.", extra={"classification": "ERROR", "type": "TEST"})
            return False
        self.session_logger.info("\n TEST ABORTED \n", extra={"classification": "INFO", "type": "TEST"})
        self._test_running = False
        self._refresh_state()
        self.test_aborted = True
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
        self.session_logger.info("\n TEST STARTED. \n", extra={"classification": "INFO", "type": "TEST"})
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

    def save_test_report(self, report, overwrite=False, new_report=False):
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
            self.session_logger.error(f"Error saving the report: {error}", extra={"classification": "ERROR", "type": "REPORT"})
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
            "sample_period": sample_period,}
    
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
                    "sample_period": self.latest_graph_sample_period}
            if asyncio.get_running_loop().time() >= deadline:
                self.session_logger.warning("Timed out waiting for the WSS report and completed graph.", extra={"classification": "WARNING", "type": "WSS"})
                return None
            await asyncio.sleep(0.05)

    async def _read_report_ble(self):
        report_values = {}
        for field_name, uuid, data_type in REPORT_FIELDS:
            char_entry = self.find_char_entry(uuid)
            if char_entry is None:
                self.session_logger.warning("Report value unavailable.", extra={"classification": "WARNING", "type": "REPORT"})
                continue
            try:
                async with ble_lock:
                    raw_value = await self.ble_client.read_gatt_char(char_entry["raw_uuid"])
            except Exception as error:
                self.session_logger.warning(f"Failed to read report value: {error}", extra={"classification": "WARNING", "type": "REPORT"})
                continue
            value = self._decode_by_type(data_type, raw_value)
            if value is None:
                self.session_logger.warning("Failed to decode report value.", extra={"classification": "WARNING", "type": "REPORT"})
                continue
            report_values[field_name] = value
        self._normalize_status_fields(report_values)
        self.session_logger.info("Report values received.", extra = {"classification":"INFO", "type": "REPORT"})
        return report_values

    def _decode_header(self, raw_value):
        header, sample_count = struct.unpack_from("<II", raw_value, 0)
        if header not in (GRAPH_HEADER, 0xFFFFFFFF):
            self.session_logger.info("Graph data was invalid.", extra={"classification": "LIVE", "type": "GRAPH"})
            return None
        sample_bytes = raw_value[8:]
        sample_length = len(sample_bytes) // 4
        if sample_length == 0:
            return None
        sample_bytes = sample_bytes[:sample_length * 4]
        if sample_count == 0:
            return []
        samples = struct.unpack(f"<{sample_length}f", sample_bytes)
        self.session_logger.info("Graph data received.", extra={"classification": "LIVE", "type": "GRAPH"})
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
            self.session_logger.info(f"Graph received.", extra={"classification": "INFO", "type": "GRAPH"})
            return self.graph_sample_period, self.graph_samples.copy()
        return self.graph_sample_period, None
            
    async def _read_graph_ble(self):
        char_entry = self.find_char_entry(GRAPH_UUID)
        if char_entry is None:
            self.session_logger.warning("Graph data is unavailable.", extra={"classification": "WARNING", "type": "GRAPH"})
            return None, []
        try:
            async with ble_lock:
                raw_value = await self.ble_client.read_gatt_char(char_entry["raw_uuid"])
        except Exception as error:
            self.session_logger.warning(f"Failed to read graph data: {error}", extra={"classification": "WARNING", "type": "GRAPH"})
            return None, []
        if not raw_value:
            return None, []
        samples = self._decode_header(raw_value)
        if samples is None:
            return None, []
        sample_period = 500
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
