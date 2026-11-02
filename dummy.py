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


SERVER_PORT = 8765
TEST_DURATION = 30
LIVE_INTERVAL = 1.0
GRAPH_SAMPLE_COUNT = 60
GRAPH_SAMPLE_PERIOD_MS = 1000
GRAPH_PACKET_SIZE = 10

VALID_REPORT_STATUSES = (
    "Test_Pass",
    "abort",
    "Test_Fail_01",
    "Test_Fail_02",
)

TEST_WSS_PAYLOAD_FIELDS = [
    "device_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "test_field_01",
    "test_field_02",
    "test_field_03",
    "test_field_04",
    "test_field_05",
    "test_field_06",
    "test_field_07",
    "test_field_08",
    "total_time",
    "test_field_09",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
]

REPORT_WSS_PAYLOAD_FIELDS = [
    "device_id",
    "rfid",
    "battery",
    "pressure",
    "temperature",
    "device_status",
    "test_status",
    "test_field_01",
    "test_field_02",
    "test_field_03",
    "test_field_04",
    "test_field_05",
    "test_field_06",
    "test_field_07",
    "test_field_08",
    "total_time",
    "test_field_09",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_serial",
]

DEVICE_CONFIGURATION = {
    "6e11": "60",
    "6e12": "DEVICE000",
    "6e13": "1",
    "6e14": "170.000",
    "6e15_mf": "1.00",
    "6e15_cf": "0.00",
    "6e2a": "20",
}

DEVICE_LATEST_REPORT = None


def build_configuration_messages():
    return [
        f"CONFIG|CONFIG_02|{DEVICE_CONFIGURATION['6e12']}",
        f"CONFIG|CONFIG_03|{DEVICE_CONFIGURATION['6e13']}",
        f"CONFIG|CONFIG_01|{DEVICE_CONFIGURATION['6e11']}",
        f"CONFIG|CONFIG_07|{DEVICE_CONFIGURATION['6e2a']}",
        f"CONFIG|CONFIG_04|{DEVICE_CONFIGURATION['6e14']}",
        f"CONFIG|CONFIG_05|{DEVICE_CONFIGURATION['6e15_mf']}",
        f"CONFIG|CONFIG_06|{DEVICE_CONFIGURATION['6e15_cf']}",
        "CONFIG_END",
    ]


def apply_configuration_message(message):
    parts = message.split("|", 3)
    if len(parts) != 4 or parts[0] != "SET" or parts[1] != "CONFIG":
        return False

    parameter = parts[2]
    value = parts[3]
    parameter_map = {
        "CONFIG_02": "6e12",
        "CONFIG_03": "6e13",
        "CONFIG_01": "6e11",
        "CONFIG_07": "6e2a",
        "CONFIG_04": "6e14",
        "CONFIG_05": "6e15_mf",
        "CONFIG_06": "6e15_cf",
    }
    uuid = parameter_map.get(parameter)
    if uuid is None:
        print(f"Unknown configuration parameter: {parameter}", flush=True)
        return False

    try:
        if uuid == "6e12":
            DEVICE_CONFIGURATION[uuid] = value
        elif uuid in ("6e14", "6e15_mf", "6e15_cf"):
            DEVICE_CONFIGURATION[uuid] = str(float(value))
        else:
            DEVICE_CONFIGURATION[uuid] = str(int(value))
    except (TypeError, ValueError):
        print(f"Invalid configuration value: {parameter} = {value}", flush=True)
        return False

    print(f"Stored configuration: {uuid} = {DEVICE_CONFIGURATION[uuid]}", flush=True)
    return True


def get_dummy_statuses(elapsed, aborted=False):
    if aborted:
        return "Idle", "abort"
    if elapsed < TEST_DURATION:
        return "Running", "Test in Progress"
    return "Complete", "Test_Pass"


def build_live_message(state, elapsed):
    parameters = state["parameters"]
    target_pressure = float(parameters.get("PARAMETER_01", 650.0))
    temperature = float(parameters.get("PARAMETER_02", 25.0))
    equipment_id = parameters.get("PARAMETER_11", "EQUIP_01")
    user_id = parameters.get("PARAMETER_10", "USER_01")
    username = parameters.get("PARAMETER_09", "TEST_USER_1")
    parameter_12 = parameters.get("PARAMETER_12", "1")
    battery = state["battery"]
    rfid = state["rfid"]
    serial_number = DEVICE_CONFIGURATION["6e12"]
    report_serial = DEVICE_CONFIGURATION["6e13"]
    pressure = state["pressure"]

    device_status, test_status = get_dummy_statuses(elapsed)
    state["device_status"] = device_status
    state["test_status"] = test_status

    progress = min(max(elapsed / TEST_DURATION, 0.0), 1.0)
    pressure += (target_pressure - pressure) * min(LIVE_INTERVAL / TEST_DURATION, 1.0)
    pressure += random.uniform(-3.0, 3.0)
    state["pressure"] = max(0.0, pressure)
    test_fields = [
        round(random.uniform(0.0, target_pressure), 2)
        for _ in range(5)
    ]
    test_fields.extend((int(elapsed), int(elapsed * progress), int(elapsed * (1.0 - progress))))
    for index, value in enumerate(test_fields, start=1):
        state[f"test_field_{index:02d}"] = value

    values = [
        serial_number,
        rfid,
        str(battery),
        f"{state['pressure']:.2f}",
        f"{temperature:.2f}",
        device_status,
        test_status,
        *(str(value) for value in test_fields),
        str(int(elapsed)),
        parameter_12,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(report_serial),
    ]
    return "LIVE|" + "|".join(values)


def build_report_message(state):
    parameters = state["parameters"]
    equipment_id = parameters.get("PARAMETER_11", "EQUIP_01")
    user_id = parameters.get("PARAMETER_10", "USER_01")
    username = parameters.get("PARAMETER_09", "TEST_USER_1")
    parameter_12 = parameters.get("PARAMETER_12", "1")
    temperature = float(parameters.get("PARAMETER_02", 25.0))

    values = [
        DEVICE_CONFIGURATION["6e12"],
        state["rfid"],
        str(state["battery"]),
        f"{state['pressure']:.2f}",
        f"{temperature:.2f}",
        state.get("device_status", "Standby"),
        state["test_status"],
        *(str(state[f"test_field_{index:02d}"]) for index in range(1, 9)),
        str(TEST_DURATION),
        parameter_12,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(DEVICE_CONFIGURATION["6e13"]),
    ]
    return "REPORT|" + "|".join(values)


def build_randomized_report_message(state):
    state["test_status"] = random.choice(VALID_REPORT_STATUSES)
    report_message = build_report_message(state)
    print(f"Selected report test status: {state['test_status']}", flush=True)
    return report_message


def generate_graph_samples():
    samples = []
    for index in range(GRAPH_SAMPLE_COUNT):
        pressure = 500.0 + index * 1.5 + random.uniform(-10.0, 10.0)
        samples.append(round(pressure, 2))
    return samples


async def send_graph(websocket, samples):
    await websocket.send(f"GRAPH_BEGIN|{len(samples)}|{GRAPH_SAMPLE_PERIOD_MS}|0")
    for start_index in range(0, len(samples), GRAPH_PACKET_SIZE):
        packet_samples = samples[start_index:start_index + GRAPH_PACKET_SIZE]
        values = "|".join(str(sample) for sample in packet_samples)
        await websocket.send(f"GRAPH_DATA|{start_index}|{values}")
    await websocket.send(f"GRAPH_END|{len(samples)}")


def build_aborted_live_message(state):
    values = build_report_message(state).split("|")
    values[0] = "LIVE"
    values[1 + REPORT_WSS_PAYLOAD_FIELDS.index("device_status")] = "Standby"
    values[1 + REPORT_WSS_PAYLOAD_FIELDS.index("test_status")] = "abort"
    return "|".join(values)


async def run_aborted_live_updates(websocket, state):
    try:
        while state["aborted"]:
            live_message = build_aborted_live_message(state)
            print(f"SENDING ABORT STATUS: {live_message}", flush=True)
            await websocket.send(live_message)
            await asyncio.sleep(LIVE_INTERVAL)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(f"Dummy live update error: {error}", flush=True)


async def run_dummy_test(websocket, state):
    global DEVICE_LATEST_REPORT

    state["testing"] = True
    state["aborted"] = False
    state["device_status"] = "Preparing"
    state["test_status"] = "Test in Progress"
    state["test_field_02"] = 0.0
    state["test_field_03"] = 0.0
    state["test_field_04"] = 0.0
    state["test_field_05"] = 0.0
    state["test_field_06"] = 0
    state["test_field_07"] = 0
    state["test_field_08"] = 0
    state["pressure"] = 500.0
    state["test_field_01"] = 0.0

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

        state["device_status"] = "Complete"
        graph_samples = generate_graph_samples()
        report_message = build_randomized_report_message(state)
        DEVICE_LATEST_REPORT = report_message

        await send_graph(websocket, graph_samples)
        print("\nTEST FINISHED", flush=True)
        print(f"SENDING REPORT: {report_message}", flush=True)
        await websocket.send(report_message)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(f"Dummy test error: {error}", flush=True)
    finally:
        state["testing"] = False


async def handler(websocket, shutdown_event):
    global DEVICE_LATEST_REPORT

    address = websocket.remote_address
    print(f"Client connected: {address}", flush=True)

    state = {
        "testing": False,
        "test_task": None,
        "live_task": None,
        "parameters": {},
        "rfid": "C7 60 C8 05",
        "battery": 17,
        "pressure": 500.0,
        "test_field_01": 0.0,
        "device_status": "Standby",
        "test_status": "Test_Pass",
        "aborted": False,
        "test_field_02": 0.0,
        "test_field_03": 0.0,
        "test_field_04": 0.0,
        "test_field_05": 0.0,
        "test_field_06": 0,
        "test_field_07": 0,
        "test_field_08": 0,
    }

    graph_samples = generate_graph_samples()
    DEVICE_LATEST_REPORT = build_randomized_report_message(state)

    try:
        async for message in websocket:
            print(f"RECEIVED: {message}", flush=True)

            if message == "HELLO_FROM_DEVICE":
                await websocket.send("HELLO_ACK")
                continue

            if message == "SHUTDOWN":
                await websocket.send("SHUTDOWN_ACK")
                shutdown_event.set()
                continue

            if message == "GET|CONFIG":
                for config_message in build_configuration_messages():
                    print(f"SENDING: {config_message}", flush=True)
                    await websocket.send(config_message)
                continue

            if message.startswith("SET|CONFIG|"):
                apply_configuration_message(message)
                continue

            if message == "CMD|SAVE":
                print("Configuration saved.", flush=True)
                continue

            if message.startswith("SET|TEST|"):
                parts = message.split("|", 3)
                if len(parts) == 4:
                    parameter_name = parts[2]
                    parameter_value = parts[3]
                    state["parameters"][parameter_name] = parameter_value
                    print(f"Stored parameter: {parameter_name} = {parameter_value}", flush=True)
                continue

            if message == "CMD|START":
                if state["test_task"] is not None and not state["test_task"].done():
                    print("Test is already running.", flush=True)
                    continue

                live_task = state["live_task"]
                if live_task is not None and not live_task.done():
                    live_task.cancel()
                    try:
                        await live_task
                    except asyncio.CancelledError:
                        pass

                state["live_task"] = None
                DEVICE_CONFIGURATION["6e13"] = str(int(DEVICE_CONFIGURATION["6e13"]) + 1)
                state["aborted"] = False
                state["test_task"] = asyncio.create_task(run_dummy_test(websocket, state))
                continue

            if message == "CMD|ABORT":
                task = state["test_task"]
                if task is not None and not task.done():
                    task.cancel()
                    try:
                        await task
                    except asyncio.CancelledError:
                        pass

                state["test_task"] = None
                state["testing"] = False
                state["aborted"] = True
                state["device_status"] = "Standby"

                report_message = build_randomized_report_message(state)
                DEVICE_LATEST_REPORT = report_message
                graph_samples = generate_graph_samples()

                print("Dummy test aborted.", flush=True)
                print(f"SENDING ABORT REPORT: {report_message}", flush=True)
                await send_graph(websocket, graph_samples)
                await websocket.send(report_message)

                state["live_task"] = asyncio.create_task(run_aborted_live_updates(websocket, state))
                continue

            if message == "CMD|REPORT":
                report_message = build_randomized_report_message(state)
                DEVICE_LATEST_REPORT = report_message
                graph_samples = generate_graph_samples()

                print(f"SENDING STORED REPORT: {report_message}", flush=True)
                await websocket.send(report_message)
                await send_graph(websocket, graph_samples)
                continue
    except websockets.exceptions.ConnectionClosed:
        print(f"Client disconnected: {address}", flush=True)
    except Exception as error:
        print(f"Handler error: {error}", flush=True)
    finally:
        task = state["test_task"]
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        live_task = state["live_task"]
        if live_task is not None and not live_task.done():
            live_task.cancel()
            try:
                await live_task
            except asyncio.CancelledError:
                pass

        print(f"Connection closed: {address}", flush=True)


async def main(window=None, shutdown_event=None):
    shutdown = shutdown_event or asyncio.Event()
    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)

    info = ServiceInfo(
        "_device._tcp.local.",
        "Dummy Device._device._tcp.local.",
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
            print(f"Dummy WSS device started at ws://{ip}:{SERVER_PORT}", flush=True)
            print("mDNS service: Dummy Device", flush=True)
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