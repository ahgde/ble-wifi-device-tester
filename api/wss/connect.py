import asyncio
import websockets

PORT = 443

async def connect(address, on_disconnect=None, device_info=None):
    device = device_info or {}
    ip = device.get("ip")
    port = device.get("port", PORT)
    
    try:
        ws = await websockets.connect(f"wss://{ip}:{port}")
    except Exception as exc:
        raise exc

    return ws
