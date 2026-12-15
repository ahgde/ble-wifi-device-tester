import asyncio
import logging
from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo, AsyncZeroconf
logger = logging.getLogger(__name__)
SERVICE_TYPE = "_sglt._tcp.local."
RESOLVE_TIMEOUT_MS = 3000

_scan_stopped_event = None

async def scan(on_found, on_removed=None):
    global _scan_stopped_event
    logger.info("Starting network scan.")
    async_zeroconf = AsyncZeroconf()
    _scan_stopped_event = asyncio.Event()
    discovery_tasks = set()
    active_services = set()
    service_addresses = {}
    address_services = {}
    def on_change(zeroconf, service_type, name, state_change):
        if state_change in (ServiceStateChange.Added, ServiceStateChange.Updated):
            active_services.add(name)
            task = asyncio.create_task(_resolve_service(on_found,
                                                        async_zeroconf, 
                                                        service_type, 
                                                        name,
                                                        active_services,
                                                        service_addresses,
                                                        address_services))
            discovery_tasks.add(task)
            task.add_done_callback(discovery_tasks.discard)
        elif state_change in (ServiceStateChange.Removed):
            active_services.discard(name)
            ip = service_addresses.pop(name, None)
            if ip is not None:
                names = address_services.get(ip, set())
                names.discard(name)
                if not names:
                    address_services.pop(ip, None)
                    if on_removed is not None:
                        on_removed(ip)
        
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

async def _resolve_service(on_found, zeroconf, service_type, instance_name, active_services, service_addresses, address_services):
    info = AsyncServiceInfo(service_type, instance_name)
    resolved = await info.async_request(zeroconf.zeroconf, RESOLVE_TIMEOUT_MS)
    if not resolved or instance_name not in active_services:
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
        "type": "WSS",  }
    ip = addresses[0]
    previous_ip = service_addresses.get(instance_name)
    if previous_ip is not None and previous_ip != ip:
        address_services.get(previous_ip, set()).discard(instance_name)
    service_addresses[instance_name] = ip
    address_services.setdefault(ip,set()).add(instance_name)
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
