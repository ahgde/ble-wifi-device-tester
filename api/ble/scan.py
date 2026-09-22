import asyncio

from bleak import BleakScanner
from api.ble.lock import ble_lock

_scan_stopped_event = None

async def scan(on_found, sleep_time=10):
    global _scan_stopped_event
    seen = set()
    discovery_tasks = set()
    _scan_stopped_event = asyncio.Event()

    async def discover_gatt(device, advertisement):
        device_info = {
            "name": advertisement.local_name or "Unknown Device",
            "address": device.address,
            "rssi": advertisement.rssi,
            "advertised_uuids": advertisement.service_uuids,
            "uuids": [],
            "type": "BLE",
        }
        on_found(device_info)

    def on_scanned(device, advertisement):
        if device.address in seen:
            return
        seen.add(device.address)
        task = asyncio.create_task(discover_gatt(device, advertisement))
        discovery_tasks.add(task)
        task.add_done_callback(discovery_tasks.discard)

    scanner = BleakScanner(on_scanned)
    await scanner.start()
    try:
        try:
            await asyncio.wait_for(_scan_stopped_event.wait(), timeout=sleep_time)
        except asyncio.TimeoutError:
            pass
    finally:
        async with ble_lock:
            await scanner.stop()

    if discovery_tasks:
        await asyncio.gather(*discovery_tasks, return_exceptions=True)

async def stop_scan():
    if _scan_stopped_event is not None and not _scan_stopped_event.is_set():
        _scan_stopped_event.set()