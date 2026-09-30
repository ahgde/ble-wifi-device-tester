import asyncio
import websockets

PORT = 443

async def connect(address, on_disconnect=None, device_info=None):
    device = device_info or {}
    ip = device.get("ip")
    port = device.get("port", PORT)
<<<<<<< Updated upstream
    
    try:
        ws = await websockets.connect(f"wss://{ip}:{port}")
=======
    """ssl_context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile="tls/server_ca.pem")
    ssl_context.check_hostname=False
    ssl_context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    ssl_context.load_cert_chain(certfile="tls/desktop_client_cert.pem", keyfile="tls/desktop_client_key.pem") 
    try:
        ws = await websockets.connect(f"wss://{ip}:{port}/ws", ssl=ssl_context)"""
    try:
        ws = await websockets.connect(f"ws://{ip}:{port}/ws")
>>>>>>> Stashed changes
    except Exception as exc:
        raise exc

    return ws
