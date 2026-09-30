import os
import sys
from pathlib import Path


def _ensure_venv_python():
    venv_python = Path(__file__).resolve().parent / "env" / "Scripts" / "python.exe"
    if venv_python.exists() and Path(sys.executable).resolve() != venv_python.resolve():
        os.execv(str(venv_python), [str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]])


_ensure_venv_python()

import asyncio
import random
import socket
from datetime import datetime

import websockets
from zeroconf import ServiceInfo
from zeroconf.asyncio import AsyncZeroconf


SERVER_PORT = 3
TEST_DURATION = 30
LIVE_INTERVAL = 1.0


TEST_WSS_PAYLOAD_FIELDS = [
    "sglt_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "seal_pressure",
    "stbl_start",
    "stbl_end",
    "hold_start",
    "hold_end",
    "fill_time",
    "stbl_time",
    "hold_time",
    "total_time",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
]

REPORT_WSS_PAYLOAD_FIELDS = [
    "sglt_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "seal_pressure",
    "stbl_start",
    "stbl_end",
    "hold_start",
    "hold_end",
    "fill_time",
    "stbl_time",
    "hold_time",
    "total_time",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
]


def build_live_message(state, elapsed):
    parameters = state["parameters"]

    sv_pressure = float(parameters.get("SV_PRESSURE", 650.0))
    temperature = float(parameters.get("SV_TEMPERATURE", 25.0))
    equipment_id = parameters.get("EQUIPMENT_ID", "EQUIP_01")
    user_id = parameters.get("USER_ID", "USER_01")
    username = parameters.get("USERNAME", "TEST_USER_1")
    port_num = parameters.get("PORT_NUM", "1")

    battery = state["battery"]
    rfid = state["rfid"]
    serial_number = state["serial_number"]
    report_serial = state["report_serial"]

    pressure = state["pressure"]

    if elapsed < 5:
        device_status = "Filling"
        test_status = "Test in Progress"
        seal_pressure = 0.0
        stbl_start = 0.0
        stbl_end = 0.0
        hold_start = 0.0
        hold_end = 0.0
        fill_time = int(elapsed)
        stbl_time = 0
        hold_time = 0

        pressure += random.uniform(15.0, 30.0)
        pressure = min(pressure, sv_pressure + 20.0)

    elif elapsed < 10:
        device_status = "Stabilizing"
        test_status = "Test in Progress"

        if state["stbl_start"] == 0.0:
            state["stbl_start"] = pressure

        stbl_start = state["stbl_start"]
        stbl_end = 0.0
        hold_start = 0.0
        hold_end = 0.0
        fill_time = 5
        stbl_time = int(elapsed - 5)
        hold_time = 0

        pressure += random.uniform(-5.0, 3.0)
        seal_pressure = random.uniform(145.0, 152.0)

    elif elapsed < 20:
        device_status = "Holding"
        test_status = "Test in Progress"

        stbl_start = state["stbl_start"]
        stbl_end = pressure

        if state["hold_start"] == 0.0:
            state["hold_start"] = pressure

        hold_start = state["hold_start"]
        hold_end = 0.0
        fill_time = 5
        stbl_time = 5
        hold_time = int(elapsed - 10)

        pressure -= random.uniform(2.0, 8.0)
        seal_pressure = random.uniform(145.0, 152.0)

    else:
        device_status = "Complete"
        test_status = "PASS"

        stbl_start = state["stbl_start"]
        stbl_end = pressure
        hold_start = state["hold_start"]

        if state["hold_end"] == 0.0:
            state["hold_end"] = pressure

        hold_end = state["hold_end"]
        fill_time = 5
        stbl_time = 5
        hold_time = 10
        seal_pressure = random.uniform(145.0, 152.0)

    state["pressure"] = max(0.0, pressure)

    values = [
        serial_number,
        rfid,
        str(battery),
        f"{state['pressure']:.2f}",
        f"{temperature:.2f}",
        device_status,
        test_status,
        f"{seal_pressure:.2f}",
        f"{stbl_start:.2f}",
        f"{stbl_end:.2f}",
        f"{hold_start:.2f}",
        f"{hold_end:.2f}",
        str(fill_time),
        str(stbl_time),
        str(hold_time),
        str(int(elapsed)),
        port_num,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(report_serial),
    ]

    return "LIVE|" + "|".join(values)


def build_report_message(state):
    parameters = state["parameters"]

    equipment_id = parameters.get("EQUIPMENT_ID", "EQUIP_01")
    user_id = parameters.get("USER_ID", "USER_01")
    username = parameters.get("USERNAME", "TEST_USER_1")
    port_num = parameters.get("PORT_NUM", "1")
    temperature = float(parameters.get("SV_TEMPERATURE", 25.0))

    values = [
        state["serial_number"],
        state["rfid"],
        str(state["battery"]),
        f"{state['pressure']:.2f}",
        f"{temperature:.2f}",
        "Complete",
        "PASS",
        f"{state['seal_pressure']:.2f}",
        f"{state['stbl_start']:.2f}",
        f"{state['stbl_end']:.2f}",
        f"{state['hold_start']:.2f}",
        f"{state['hold_end']:.2f}",
        "5",
        "5",
        "10",
        str(TEST_DURATION),
        port_num,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(state["report_serial"]),
    ]

    return "REPORT|" + "|".join(values)


async def run_dummy_test(websocket, state):
    state["testing"] = True
    state["stbl_start"] = 0.0
    state["hold_start"] = 0.0
    state["hold_end"] = 0.0
    state["stbl_end"] = 0.0
    state["pressure"] = 500.0
    state["seal_pressure"] = 0.0

    start_time = asyncio.get_running_loop().time()

    print("\nDummy test started.", flush=True)

    try:
        while True:
            elapsed = asyncio.get_running_loop().time() - start_time

            if elapsed >= TEST_DURATION:
                break

            live_message = build_live_message(state, elapsed)

            print(f"SENDING: {live_message}", flush=True)
            await websocket.send(live_message)

            await asyncio.sleep(LIVE_INTERVAL)

        report_message = build_report_message(state)
        state["latest_report"] = report_message

        print("\nTEST FINISHED", flush=True)
        print(f"SENDING REPORT: {report_message}", flush=True)

        await websocket.send(report_message)

    except asyncio.CancelledError:
        print("Dummy test cancelled.", flush=True)
        raise
    except Exception as error:
        print(f"Dummy test error: {error}", flush=True)
    finally:
        state["testing"] = False


async def handler(websocket, shutdown_event):
    address = websocket.remote_address
    print(f"Client connected: {address}", flush=True)

    state = {
        "testing": False,
        "test_task": None,
        "latest_report": None,
        "parameters": {},
        "serial_number": "SGLT000",
        "rfid": "C7 60 C8 05",
        "battery": 17,
        "pressure": 500.0,
        "seal_pressure": 0.0,
        "stbl_start": 0.0,
        "stbl_end": 0.0,
        "hold_start": 0.0,
        "hold_end": 0.0,
        "report_serial": 1,
    }

    try:
        async for message in websocket:
            print(f"RECEIVED: {message}", flush=True)

            if message == "HELLO_FROM_SGLT":
                await websocket.send("HELLO_ACK")
                continue

            if message == "SHUTDOWN":
                await websocket.send("SHUTDOWN_ACK")
                shutdown_event.set()
                continue

            if message.startswith("SET|TEST|"):
                parts = message.split("|", 3)

                if len(parts) == 4:
                    parameter_name = parts[2]
                    parameter_value = parts[3]
                    state["parameters"][parameter_name] = parameter_value

                    print(
                        f"Stored parameter: {parameter_name} = {parameter_value}",
                        flush=True,
                    )

                continue

            if message == "CMD|START":
                if state["test_task"] is not None and not state["test_task"].done():
                    print("Test is already running.", flush=True)
                    continue

                state["report_serial"] += 1
                state["test_task"] = asyncio.create_task(
                    run_dummy_test(websocket, state)
                )
                continue

            if message == "CMD|ABORT":
                if state["test_task"] is not None and not state["test_task"].done():
                    state["test_task"].cancel()

                    try:
                        await state["test_task"]
                    except asyncio.CancelledError:
                        pass

                    state["test_task"] = None

                state["testing"] = False
                print("Dummy test aborted.", flush=True)
                continue

            if message == "CMD|REPORT":
                if state["latest_report"] is not None:
                    print(
                        f"SENDING STORED REPORT: {state['latest_report']}",
                        flush=True,
                    )
                    await websocket.send(state["latest_report"])
                else:
                    print("No report available yet.", flush=True)
                continue

    except websockets.exceptions.ConnectionClosed:
        print(f"Client disconnected: {address}", flush=True)
    except Exception as error:
        print(f"Handler error: {error}", flush=True)
    finally:
        if state["test_task"] is not None and not state["test_task"].done():
            state["test_task"].cancel()

            try:
                await state["test_task"]
            except asyncio.CancelledError:
                pass

        print(f"Connection closed: {address}", flush=True)


async def main(window=None, shutdown_event=None):
    shutdown = shutdown_event or asyncio.Event()

    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)

    info = ServiceInfo(
        "_sglt._tcp.local.",
        "SGLT Dummy Device._sglt._tcp.local.",
        addresses=[socket.inet_aton(ip)],
        port=SERVER_PORT,
    )

    zeroconf = AsyncZeroconf()
    registered = False

    try:
        await zeroconf.async_register_service(info)
        registered = True

        async with websockets.serve(
            lambda websocket: handler(websocket, shutdown),
            "0.0.0.0",
            SERVER_PORT,
        ):
            print(
                f"Dummy WSS device started at ws://{ip}:{SERVER_PORT}",
                flush=True,
            )
            print("mDNS service: SGLT Dummy Device", flush=True)
            print("Waiting for desktop app connection...", flush=True)

            await shutdown.wait()

    finally:
        if registered:
            await zeroconf.async_unregister_service(info)

        await zeroconf.async_close()


async def stop_server(shutdown_event):
    print("Received shutdown command.", flush=True)
    shutdown_event.set()


if __name__ == "__main__":
    asyncio.run(main())