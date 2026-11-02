import struct
from api.ble.lock import ble_lock

KNOWN_SERVICES = {
# WRITE
    "6e00": {
        "name": "Device Test Service",
        "function": "Test parameters, user information and commands",
        "characteristics": {
            "6e01": {
                "name": "Pressure",
                "data_type": "float32",
                "function": "Pressure (Pa)"
            },
            "6e02": {
                "name": "Temperature",
                "data_type": "float32",
                "function": "Temperature (°C)"
            },
            "6e03": {
                "name": "PARAMETER_03",
                "data_type": "uint32_t",
                "function": "Test parameter 03"
            },
            "6e04": {
                "name": "PARAMETER_04",
                "data_type": "uint32_t",
                "function": "Test parameter 04"
            },
            "6e05": {
                "name": "PARAMETER_05",
                "data_type": "float32",
                "function": "Test parameter 05"
            },
            "6e06": {
                "name": "PARAMETER_06",
                "data_type": "float32",
                "function": "Test parameter 06"
            },

            "6e07": {
                "name": "PARAMETER_07",
                "data_type": "uint32_t",
                "function": "Test parameter 07"
            },
            "6e08": {
                "name": "PARAMETER_08",
                "data_type": "string",
                "max_length": 32,
                "function": "Test parameter 08"
            },
            "6e09": {
                "name": "PARAMETER_09",
                "data_type": "string",
                "max_length": 32,
                "function": "Test parameter 09"
            },
            "6e0a": {
                "name": "PARAMETER_10",
                "data_type": "string",
                "max_length": 32,
                "function": "Test parameter 10"
            },
            "6e0b": {
                "name": "PARAMETER_11",
                "data_type": "string",
                "max_length": 16,
                "function": "Test parameter 11"
            },
            "6e0c": {
                "name": "PARAMETER_12",
                "data_type": "string",
                "max_length": 10,
                "function": "Test parameter 12"
            },
            "6e0d": {
                "name": "COMMAND",
                "data_type": "uint8_t",
                "function": "Device command"
            }
        }
    },
# READ-WRITE
    "6e10": {
        "name": "Device Data Service",
        "function": "Device configuration and test data",
        "characteristics": {
            "6e11": {
                "name": "CONFIGURATION_01",
                "data_type": "uint16_t",
                "function": "Configuration field 01"
            },
            "6e12": {
                "name": "CONFIGURATION_02",
                "data_type": "string",
                "function": "Configuration field 02"
            },
            "6e13": {
                "name": "CONFIGURATION_03",
                "data_type": "uint32_t",
                "function": "Configuration field 03"
            },
            "6e14": {
                "name": "CONFIGURATION_04",
                "data_type": "float32",
                "function": "Pressure configuration"
            },
            "6e15": {
                "name": "CONFIGURATION_05",
                "data_type": "2floats",
                "function": "Configuration field 05"
            },
            "6e2a": {
                "name": "CONFIGURATION_07",
                "data_type": "uint8_t",
                "function": "Configuration field 07"
            },
# READ
            "6e16": {
                "name": "RFID UUID",
                "data_type": "string"
            },
            "6e17": {
                "name": "Battery Percentage",
                "data_type": "uint8_t"
            },
            "6e18": {
                "name": "Pressure (Pa)",
                "data_type": "float32"
            },
            "6e19": {
                "name": "Temperature (°C)",
                "data_type": "uint8_t"
            },
            "6e1a": {
                "name": "Device status",
                "data_type": "string"
            },
            "6e1b": {
                "name": "Test result",
                "data_type": "string"
            },
            "6e1c": {
                "name": "Test field 01",
                "data_type": "float32"
            },
            "6e1d": {
                "name": "Test field 02",
                "data_type": "float32"
            },
            "6e1e": {
                "name": "Test field 03",
                "data_type": "float32"
            },
            "6e1f": {
                "name": "Test field 05",
                "data_type": "float32"
            },
            "6e20": {
                "name": "Test field 06",
                "data_type": "uint32_t"
            },
            "6e21": {
                "name": "Test field 07",
                "data_type": "uint32_t"
            },
            "6e22": {
                "name": "Test field 08",
                "data_type": "uint32_t"
            },
            "6e23": {
                "name": "Total elapsed time (s)",
                "data_type": "uint32_t"
            },
            "6e24": {
                "name": "User IDs",
                "data_type": "string"
            },
            "6e25": {
                "name": "Date/time",
                "data_type": "string"
            },
            "6e26": {
                "name": "Username",
                "data_type": "string"
            },
            "6e27": {
                "name": "User ID",
                "data_type": "string"
            },
            "6e28": {
                "name": "Equipment ID",
                "data_type": "string"
            },
            "6e29": {
                "name": "Test field 09",
                "data_type": "string"
            },
            "6e30": {
                "name": "Test field 04",
                "data_type": "float32"
            },
            "6e31": {
                "function": "Transfers stored pressure graph data to the app",
                "data_type": "binary"
            },

# CONFIGURABLE

            "6e32": {
                "name": "Wi-Fi SSID",
                "function": "Wi-Fi network SSID.",
                "data_type": "string"
            },
            "6e33": {
                "name": "Wi-Fi Password",
                "function": "Wi-Fi password.",
                "data_type": "string"
            },
            "6e34": {
                "name": "Network Mode",
                "function": "0x00 = DHCP, 0x01 = Static IP",
                "data_type": "uint8_t"
            },
            "6e35": {
                "name": "Static IP",
                "function": "IPv4 Address",
                "data_type": "string"
            },
            "6e36": {
                "name": "Gateway",
                "function": "IPv4 Gateway",
                "data_type": "string"
            },
            "6e37": {
                "name": "Netmask",
                "function": "IPv4 Subnet Mask",
                "data_type": "string"
            },
            "6e38": {
                "name": "Apply",
                "function": "IPv4 Subnet Mask",
                "data_type": "uint8_t"
            },
            "6e39": {
                "name": "Wi-Fi Status",
                "function": "Current provisioning/network state",
                "data_type": "string"
            },

            },
        },
# READ-NOTIFY
    "6e50": {
        "function": "Live notifications: Firmware sends this packet every 500ms",
        "characteristics": {
            "6e51": {
                "function": "Payload string",
                "format": "Battery|Pressure|Temperature|DeviceStatus|TestStatus|TestField01|TestField02|TestField03|TestField05|TestField04|TestField06|TestField07|TestField08|TotalTime"
                }
        }
    },
    "2902": {
        "function": "CCCD -> 0001 or 0000"
    },
    
}
BASE_SUFFIX = "00001000800000805f9b34fb"
WIFI_UUIDS = [
    "6e32",
    "6e33",
    "6e34",
    "6e35",
    "6e36",
    "6e37",
    "6e38",
    "6e39",
]

def normalize(uuid):
    if uuid is None:
        return ""
    text = str(uuid).lower().replace("0x", "").replace("-", "")
    if text.endswith(BASE_SUFFIX):
        text = text[: -len(BASE_SUFFIX)]
    return text.lstrip("0") or "0"

def is_known(uuid, characteristic_uuid = None):
    service_uuid = normalize(uuid)
    if service_uuid in KNOWN_SERVICES:
        return True
    if characteristic_uuid is None:
        return False
    return normalize(characteristic_uuid) in KNOWN_SERVICES[service_uuid]["characteristic"]

def is_generic_service(uuid):
    return normalize(uuid).startswith("180")

def is_generic_characteristic(uuid):
    return normalize(uuid).startswith("2a")

async def handle_known(client):
    results = {}
    for service in client.services:
        service_uuid = normalize(service.uuid)
        if is_known(service_uuid):
            service_entry = KNOWN_SERVICES[service_uuid]
            service_name = service_entry.get("name", "unknown")
            service_desc = service_entry.get("function", "unknown")
            service_known = True
        else:
            if is_generic_service(service_uuid):
                continue
            service_name = f"{service_uuid.upper()}"
            service_desc = "Unknown service"
            service_known = False
        characteristics = {}
        for characteristic in service.characteristics:
            char_uuid = normalize(characteristic.uuid)
            props = sorted(str(prop).lower() for prop in getattr(characteristic, "properties", []))
            if service_known and is_known(service.uuid, characteristic.uuid):
                char_entry = KNOWN_SERVICES[service_uuid]["characteristics"][char_uuid]
                raw_value = None
                if "read" in props:
                    try:
                        async with ble_lock:
                            raw_value = await client.read_gatt_char(characteristic.uuid)
                    except Exception:
                        raw_value = None
                characteristics[char_uuid] = {
                    "uuid": char_uuid,
                    "raw_uuid": str(characteristic.uuid),
                    "name": char_entry.get("name", f"{char_uuid.upper()}"),
                    "function": char_entry.get("function", "Unknown service"),
                    "data_type": char_entry.get("data_type", "string"),
                    "value": decode(raw_value, char_entry.get("data_type", "unknown")),
                    "properties": props,
                }
                continue
            if is_generic_characteristic(characteristic.uuid):
                continue
            raw_value = None
            if "read" in props:
                try:
                    async with ble_lock:
                        raw_value = await client.read_gatt_char(characteristic.uuid)
                except Exception:
                    raw_value = None
            characteristics[char_uuid] = {
                    "uuid": char_uuid,
                    "raw_uuid": str(characteristic.uuid),
                    "name": f"{char_uuid.upper()}",
                    "function": "Unknown characteristic",
                    "data_type": "unknown",
                    "value": decode(raw_value, "unknown"),
                    "properties": props,
            }
        results[service_uuid] = {
            "uuid": service_uuid,
            "raw_uuid": str(service.uuid),
            "name": service_name,
            "function": service_desc,
            "characteristics": characteristics,
        }
    return results

def decode(raw_value, data_type):
    if raw_value is None or raw_value == b"":
        return None
    if isinstance(raw_value, str):
        raw_value = raw_value.encode()

    if data_type == "float32":
        if len(raw_value) >= 4:
            value = struct.unpack("<f", raw_value[:4])[0]
            return f"{value:.3f}"
        return None

    if data_type == "uint32_t":
        if len(raw_value) >= 4:
            return struct.unpack("<I", raw_value[:4])[0]
        return None

    if data_type == "uint8_t":
        if len(raw_value) >= 1:
            return raw_value[0]
        return None

    if data_type == "string":
        try:
            return raw_value.decode('utf-8')
        except UnicodeDecodeError:
            return raw_value.hex()

    if data_type == "binary":
        return raw_value

    if data_type == "2floats":
        if len(raw_value) >= 8:
            p1 = struct.unpack("<f", raw_value[0:4])[0]
            p2 = struct.unpack("<f", raw_value[4:8])[0]
            return [p1,p2]
        return None

    if data_type == "unknown":
        return raw_value.hex()

    return None

def encode(input_value, data_type):
    if input_value is None or input_value == "":
        return None

    if data_type == "float32":
        try:
            return struct.pack("<f", float(input_value))
        except (ValueError, TypeError, struct.error):
            return None

    if data_type == "uint32_t":
        try:
            return struct.pack("<I", int(input_value))
        except (ValueError, TypeError, struct.error):
            return None

    if data_type == "uint8_t":
        try:
            return struct.pack("<B", int(input_value))
        except (ValueError, TypeError, struct.error):
            return None

    if data_type == "string":
        try:
            return str(input_value).encode("utf-8")
        except Exception:
            return None

    if data_type == "binary":
        if isinstance(input_value, bytes):
            return input_value

        if isinstance(input_value, bytearray):
            return bytes(input_value)

        return None

    if data_type == "2floats":
        try:
            if isinstance(input_value, str):
                parts = input_value.split(",")

                if len(parts) != 2:
                    return None

                p1 = float(parts[0].strip())
                p2 = float(parts[1].strip())

            elif isinstance(input_value, (list, tuple)) and len(input_value) == 2:
                p1 = float(input_value[0])
                p2 = float(input_value[1])

            else:
                return None

            return struct.pack("<ff", p1, p2)

        except (ValueError, TypeError, struct.error):
            return None

    if data_type == "unknown":
        try:
            text = str(input_value).strip()

            text = text.replace("0x", "")
            text = text.replace(" ", "")
            text = text.replace("-", "")

            return bytes.fromhex(text)

        except ValueError:
            return None

    return None