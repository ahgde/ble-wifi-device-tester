import asyncio

from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf

SERVICE_TYPE = "_device._tcp.local."
RESOLVE_TIMEOUT_MS = 3000

_scan_stopped_event = None

async def scan(on_found):
    global _scan_stopped_event
    print("Starting WSS mDNS scan for:", SERVICE_TYPE)
    async_zeroconf = AsyncZeroconf()
    _scan_stopped_event = asyncio.Event()
    discovery_tasks = set()

    def on_change(zeroconf, service_type, name, state_change):
        if state_change not in (ServiceStateChange.Added, ServiceStateChange.Updated):
            return
        task = asyncio.create_task(_resolve_service(on_found, async_zeroconf, service_type, name))
        discovery_tasks.add(task)
        task.add_done_callback(discovery_tasks.discard)

    browser = AsyncServiceBrowser(async_zeroconf.zeroconf, SERVICE_TYPE, handlers=[on_change])
    try:
        await _scan_stopped_event.wait()
    except asyncio.CancelledError:
        pass
    finally:
        await browser.async_cancel()
        if discovery_tasks:
            await asyncio.gather(*discovery_tasks, return_exceptions=True)
        await async_zeroconf.async_close()

async def stop_scan():
    if _scan_stopped_event is not None and not _scan_stopped_event.is_set():
        _scan_stopped_event.set()


async def _resolve_service(on_found, zeroconf, service_type, instance_name):

    info = AsyncServiceInfo(service_type, instance_name)
    resolved = await info.async_request(zeroconf.zeroconf, RESOLVE_TIMEOUT_MS)
    if not resolved:
        return
    addresses = info.parsed_addresses()
    if not addresses:
        return
    properties = _decode_properties(info.properties)
    device_info = {
        "name": properties.get("display_id") or instance_name.removesuffix(f".{service_type}"),
        "address": addresses[0],
        "ip": addresses[0],
        "port": info.port,
        "path": properties.get("path", ""),
        "security": properties.get("security", ""),
        "protocol": properties.get("protocol", ""),
        "server": info.server or "",
        "instance_name": instance_name,
        "properties": properties,
        "type": "WSS",  
    }
    on_found(device_info)


def _decode_properties(properties):
    decoded = {}
    for key, value in properties.items():
        decoded_key = key.decode("utf-8", errors="replace") if isinstance(key, bytes) else str(key)
        if isinstance(value, bytes):
            decoded_value = value.decode("utf-8", errors="replace")
        elif value is None:
            decoded_value = ""
        else:
            decoded_value = str(value)
        decoded[decoded_key] = decoded_value
    return decoded