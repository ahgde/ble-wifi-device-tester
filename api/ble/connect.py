from bleak import BleakClient
import asyncio
from api.ble.protocol import handle_known
from api.ble.scan import stop_scan
from api.ble.lock import ble_lock

async def connect(address, on_disconnect=None):
    def on_disconnected(client):
        if on_disconnect:
            on_disconnect(address)
    client = BleakClient(address, disconnected_callback=on_disconnected)
    await client.connect()
    results = await handle_known(client)
    return client, results