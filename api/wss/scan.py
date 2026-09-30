import asyncio
import websockets
from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncZeroconf, AsyncServiceBrowser, AsyncServiceInfo

SERVICE_TYPE = "_sglt._tcp.local."
PORT = 443

async def scan(on_found, sleep_time=10):
    zeroconf = AsyncZeroconf()
    seen_devices = set()
    
    def on_change(zeroconf, service_type, instance_name, state_change):
        if state_change != ServiceStateChange.Added:
            return
        if instance_name in seen_devices:
            return
        seen_devices.add(instance_name)
        asyncio.create_task(_resolve_service(on_found, zeroconf, service_type, instance_name))
    
    browser = AsyncServiceBrowser(
        zeroconf.zeroconf,
        SERVICE_TYPE,
        handlers=[on_change],
    )
    
    try:
        await asyncio.sleep(sleep_time)
    except asyncio.CancelledError:
        pass
    finally:
        await browser.async_cancel()
        await zeroconf.async_close()

async def _resolve_service(on_found, zeroconf, service_type, instance_name):
    info = AsyncServiceInfo(service_type, instance_name)
    ok = await info.async_request(zeroconf, PORT)
    if not ok:
        return
    addresses = info.parsed_addresses()
    if not addresses:
        return
    ip = addresses[0]
    port = info.port
    device_id = _extract_string(info, b"device_id")
    if device_id is None:
        return
    
    device_info = {
<<<<<<< Updated upstream
        "name": device_id,
        "address": device_id,
        "ip": ip,
        "port": port,
        "type": "WS",
=======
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
>>>>>>> Stashed changes
    }
    on_found(device_info)

def _extract_string(info: AsyncServiceInfo, key: bytes) -> str | None:
    raw = info.properties.get(key)
    if raw is None:
        return None
    try:
        return raw.decode("utf-8")
    except (UnicodeDecodeError, AttributeError):
        return None
