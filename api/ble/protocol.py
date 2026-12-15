import struct
from api.ble.lock import ble_lock

KNOWN_SERVICES = {
    "6e00": {
        "characteristics": {
            "6e01": {
                "data_type": "float32",
            },
            "6e02": {
                "data_type": "float32",
            },
            "6e03": {
                "data_type": "uint32_t",
            },
            "6e04": {
                "data_type": "uint32_t",
            },
            "6e05": {
                "data_type": "float32",
            },
            "6e06": {
                "data_type": "float32",
            },

            "6e07": {
                "data_type": "uint32_t",
            },
            "6e08": {
                "data_type": "string",
                "max_length": 32,
            },
            "6e09": {
                "data_type": "string",
                "max_length": 32,
            },
            "6e0a": {
                "data_type": "string",
                "max_length": 32,
            },
            "6e0b": {
                "data_type": "string",
                "max_length": 16,
            },
            "6e0c": {
                "data_type": "string",
                "max_length": 10,
            },
            "6e0d": {
                "data_type": "uint8_t",
            }
        }
    },
    "6e10": {
        "characteristics": {
            "6e11": {
                "data_type": "uint16_t",
            },
            "6e12": {
                "data_type": "string",
            },
            "6e13": {
                "data_type": "uint32_t",
            },
            "6e14": {
                "data_type": "float32",
            },
            "6e15": {
                "data_type": "2floats",
            },
            "6e2a": {
                "data_type": "uint8_t",
            },
            "6e16": {
                "data_type": "string"
            },
            "6e17": {
                "data_type": "uint8_t"
            },
            "6e18": {
                "data_type": "float32"
            },
            "6e19": {
                "data_type": "uint8_t"
            },
            "6e1a": {
                "data_type": "string"
            },
            "6e1b": {
                "data_type": "string"
            },
            "6e1c": {
                "data_type": "float32"
            },
            "6e1d": {
                "data_type": "float32"
            },
            "6e1e": {
                "data_type": "float32"
            },
            "6e1f": {
                "data_type": "float32"
            },
            "6e20": {
                "data_type": "uint32_t"
            },
            "6e21": {
                "data_type": "uint32_t"
            },
            "6e22": {
                "data_type": "uint32_t"
            },
            "6e23": {
                "data_type": "uint32_t"
            },
            "6e24": {
                "data_type": "string"
            },
            "6e25": {
                "data_type": "string"
            },
            "6e26": {
                "data_type": "string"
            },
            "6e27": {
                "data_type": "string"
            },
            "6e28": {
                "data_type": "string"
            },
            "6e29": {
                "data_type": "string"
            },
            "6e30": {
                "data_type": "float32"
            },
            "6e31": {
                "data_type": "binary"
            },

            "6e32": {
                "data_type": "string"
            },
            "6e33": {
                "data_type": "string"
            },
            "6e34": {
                "data_type": "uint8_t"
            },
            "6e35": {
                "data_type": "string"
            },
            "6e36": {
                "data_type": "string"
            },
            "6e37": {
                "data_type": "string"
            },
            "6e38": {
                "data_type": "uint8_t"
            },
            "6e39": {
                "data_type": "string"
            },

            },
        },
    "6e50": {
        "characteristics": {
            "6e51": {}
        }
    },
    "2902": {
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

def is_known(uuid, characteristic_uuid=None):
    service_uuid = normalize(uuid)
    if service_uuid in KNOWN_SERVICES:
        if characteristic_uuid is None:
            return True
        return normalize(characteristic_uuid) in KNOWN_SERVICES[service_uuid]["characteristics"]
    return False

def is_generic_service(uuid):
    return normalize(uuid).startswith("180")

def is_generic_characteristic(uuid):
    return normalize(uuid).startswith("2a")

async def handle_known(client):
    results = {}
    service_index = 0
    for service in client.services:
        service_uuid = normalize(service.uuid)
        if is_generic_service(service_uuid):
            continue
        service_index += 1
        service_known = is_known(service_uuid)
        characteristic_index = 0
        characteristics = {}
        for characteristic in service.characteristics:
            char_uuid = normalize(characteristic.uuid)
            props = sorted(str(prop).lower() for prop in getattr(characteristic, "properties", []))
            if is_generic_characteristic(characteristic.uuid):
                continue
            characteristic_index += 1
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
                    "name": f"Characteristic {characteristic_index:02d}",
                    "data_type": char_entry.get("data_type", "string"),
                    "value": decode(raw_value, char_entry.get("data_type", "unknown")),
                }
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
                    "name": f"Characteristic {characteristic_index:02d}",
                    "data_type": "unknown",
                    "value": decode(raw_value, "unknown"),
            }
        results[service_uuid] = {
            "uuid": service_uuid,
            "raw_uuid": str(service.uuid),
            "name": f"Service {service_index:02d}",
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
