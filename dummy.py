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
GRAPH_SAMPLE_COUNT = 60
GRAPH_SAMPLE_PERIOD_MS = 1000
GRAPH_PACKET_SIZE = 10

# Weighted start outcomes.
START_OUTCOME_WEIGHTS = {
    "success": 97,
    "condition_01": 2,
    "condition_02": 1,
}

VALID_REPORT_STATUSES = (
    "Result 01",
    "Result 02",
    "Result 03",
)

TEST_WSS_PAYLOAD_FIELDS = [
    "Val 01",
    "Val 02",
    "Val 03",
    "Val 04",
    "Val 05",
    "Status 01",
    "Status 02",
    "Val 06",
    "Val 07",
    "Val 08",
    "Val 09",
    "Val 10",
    "Val 11",
    "Val 12",
    "Val 13",
    "Val 14",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_id",
]

REPORT_WSS_PAYLOAD_FIELDS = [
    "Val 01",
    "Val 02",
    "Val 03",
    "Val 04",
    "Val 05",
    "Status 01",
    "Status 02",
    "Val 06",
    "Val 07",
    "Val 08",
    "Val 09",
    "Val 10",
    "Val 11",
    "Val 12",
    "Val 13",
    "Val 14",
    "port_num",
    "equipment_id",
    "user_id",
    "username",
    "date_time",
    "report_id",
]

CONFIGURATION_VALUES = {
    "6e11": "60",
    "6e12": "VALUE_02",
    "6e13": "1",
    "6e14": "170.000",
    "6e15_mf": "1.00",
    "6e15_cf": "0.00",
    "6e2a": "20",
    "6e2c": "01",
}

LATEST_REPORT = None


def randomize_configuration():
    CONFIGURATION_VALUES["6e11"] = str(random.choice((30, 45, 60, 90, 120)))
    CONFIGURATION_VALUES["6e12"] = "VALUE_02"
    CONFIGURATION_VALUES["6e13"] = str(random.randint(1, 9999))
    CONFIGURATION_VALUES["6e14"] = f"{random.uniform(150.0, 180.0):.3f}"
    CONFIGURATION_VALUES["6e15_mf"] = f"{random.uniform(0.95, 1.05):.2f}"
    CONFIGURATION_VALUES["6e15_cf"] = f"{random.uniform(-2.0, 2.0):.2f}"
    CONFIGURATION_VALUES["6e2a"] = str(random.choice((15, 20, 25, 30)))


def build_configuration_messages():
    return [
        "ACK|GET|CONFIG",
        f"CONFIG|Configuration 01|{CONFIGURATION_VALUES['6e12']}",
        f"CONFIG|Configuration 02|{CONFIGURATION_VALUES['6e13']}",
        f"CONFIG|Configuration 03|{CONFIGURATION_VALUES['6e11']}",
        f"CONFIG|Configuration 04|{CONFIGURATION_VALUES['6e14']}",
        f"CONFIG|Configuration 05|{CONFIGURATION_VALUES['6e15_mf']}",
        f"CONFIG|Configuration 06|{CONFIGURATION_VALUES['6e15_cf']}",
        f"CONFIG|Configuration 07|{CONFIGURATION_VALUES['6e2a']}",
        f"CONFIG|Configuration 08|{CONFIGURATION_VALUES['6e2c']}",
        "CONFIG_END",
    ]


def build_test_parameter_messages(state):
    defaults = {
        "Parameter 01": f"{random.uniform(450.0, 700.0):.1f}",
        "Parameter 02": f"{random.uniform(20.0, 35.0):.1f}",
        "Parameter 03": str(random.choice((30, 45, 60, 90))),
        "Parameter 04": str(random.choice((20, 30, 45))),
        "Parameter 05": f"{random.uniform(100.0, 180.0):.1f}",
        "Parameter 06": f"{random.uniform(90.0, 130.0):.1f}",
        "Parameter 07": str(random.randint(90, 150)),
        "Parameter 08": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Username": random.choice(("TEST_USER_1", "OPERATOR_01", "TECH_02")),
        "User ID": random.choice(("USER_01", "USER_02", "USER_03")),
        "Equipment ID": random.choice(("EQUIP_01", "EQUIP_02", "UNIT_03")),
        "Port Number": str(random.randint(1, 4)),
    }
    values = {**defaults, **state["parameters"]}
    ordered_names = (
        "Parameter 01",
        "Parameter 02",
        "Parameter 03",
        "Parameter 04",
        "Parameter 05",
        "Parameter 06",
        "Parameter 07",
        "Parameter 08",
        "Username",
        "User ID",
        "Equipment ID",
        "Port Number",
    )
    return ["ACK|GET|TEST", *[f"TEST|{name}|{values[name]}" for name in ordered_names], "TEST|END"]


def apply_configuration_message(message):
    parts = message.split("|", 3)
    if len(parts) != 4 or parts[0] != "SET" or parts[1] != "CONFIG":
        return False

    parameter = parts[2]
    value = parts[3]
    parameter_map = {
        "Configuration 01": "6e12",
        "Configuration 02": "6e13",
        "Configuration 03": "6e11",
        "Configuration 04": "6e14",
        "Configuration 05": "6e15_mf",
        "Configuration 06": "6e15_cf",
        "Configuration 07": "6e2a",
        "Configuration 08": "6e2c",
    }
    uuid = parameter_map.get(parameter)
    if uuid is None:
        print("Unsupported configuration.", flush=True)
        return False

    try:
        if uuid == "6e12":
            CONFIGURATION_VALUES[uuid] = value
        elif uuid in ("6e14", "6e15_mf", "6e15_cf"):
            CONFIGURATION_VALUES[uuid] = str(float(value))
        else:
            CONFIGURATION_VALUES[uuid] = str(int(value))
    except (TypeError, ValueError):
        print("Invalid configuration value.", flush=True)
        return False

    print("Configuration value updated.", flush=True)
    return True


def get_status_values(elapsed, terminal_status=None, terminal_status_01="Status 04"):
    if terminal_status is not None:
        return terminal_status_01, terminal_status
    if elapsed < 5:
        return "Status 01", "Result 04"
    if elapsed < 10:
        return "Status 02", "Result 04"
    return "Status 03", "Result 04"


def choose_test_result():
    failure_statuses = tuple(
        status for status in VALID_REPORT_STATUSES
        if status not in ("Result 01", "Result 03"))
    return random.choices(
        ("Result 01", *failure_statuses),
        weights=(75, *([25 / len(failure_statuses)] * len(failure_statuses))),
        k=1)[0]


def build_live_message(state, elapsed, terminal_status=None, terminal_status_01="Status 04"):
    parameters = state["parameters"]
    parameter_01 = float(parameters.get("Parameter 01", 650.0))
    parameter_02 = float(parameters.get("Parameter 02", 25.0))
    equipment_id = parameters.get("Equipment ID", "EQUIP_01")
    user_id = parameters.get("User ID", "USER_01")
    username = parameters.get("Username", "TEST_USER_1")
    port_num = parameters.get("Port Number", "1")
    val_01 = CONFIGURATION_VALUES["6e12"]
    val_02 = state["val_02"]
    val_03 = state["val_03"]
    report_id = CONFIGURATION_VALUES["6e13"]
    val_04 = state["val_04"]

    status_01, status_02 = get_status_values(
        elapsed,
        terminal_status=terminal_status,
        terminal_status_01=terminal_status_01)
    state["status_01"] = status_01
    state["status_02"] = status_02

    if elapsed < 5:
        val_06 = 0.0
        val_07 = 0.0
        val_08 = 0.0
        val_09 = 0.0
        val_10 = 0.0
        val_11 = int(elapsed)
        val_12 = 0
        val_13 = 0
        val_04 += random.uniform(15.0, 30.0)
        val_04 = min(val_04, parameter_01 + 20.0)
    elif elapsed < 10:
        if state["val_07"] == 0.0:
            state["val_07"] = val_04
        val_07 = state["val_07"]
        val_08 = 0.0
        val_09 = 0.0
        val_10 = 0.0
        val_11 = 5
        val_12 = int(elapsed - 5)
        val_13 = 0
        val_04 += random.uniform(-5.0, 3.0)
        val_06 = random.uniform(145.0, 152.0)
    elif elapsed < 20:
        val_07 = state["val_07"]
        val_08 = val_04
        if state["val_09"] == 0.0:
            state["val_09"] = val_04
        val_09 = state["val_09"]
        val_10 = 0.0
        val_11 = 5
        val_12 = 5
        val_13 = int(elapsed - 10)
        val_04 -= random.uniform(2.0, 8.0)
        val_06 = random.uniform(145.0, 152.0)
    else:
        val_07 = state["val_07"]
        val_08 = val_04
        val_09 = state["val_09"]
        if state["val_10"] == 0.0:
            state["val_10"] = val_04
        val_10 = state["val_10"]
        val_11 = 5
        val_12 = 5
        val_13 = 10
        val_06 = random.uniform(145.0, 152.0)

    if elapsed < 5:
        val_06 = 0.0

    state["val_04"] = max(0.0, val_04)
    state["val_06"] = val_06
    state["val_08"] = val_08
    state["val_10"] = val_10

    values = [
        val_01,
        val_02,
        str(val_03),
        f"{state['val_04']:.2f}",
        f"{parameter_02:.2f}",
        status_01,
        status_02,
        f"{val_06:.2f}",
        f"{val_07:.2f}",
        f"{val_08:.2f}",
        f"{val_09:.2f}",
        f"{val_10:.2f}",
        str(val_11),
        str(val_12),
        str(val_13),
        str(int(elapsed)),
        port_num,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(report_id),
    ]
    return "LIVE|" + "|".join(values)


def build_report_message(state):
    parameters = state["parameters"]
    equipment_id = parameters.get("Equipment ID", "EQUIP_01")
    user_id = parameters.get("User ID", "USER_01")
    username = parameters.get("Username", "TEST_USER_1")
    port_num = parameters.get("Port Number", "1")
    parameter_02 = float(parameters.get("Parameter 02", 25.0))

    values = [
        CONFIGURATION_VALUES["6e12"],
        state["val_02"],
        str(state["val_03"]),
        f"{state['val_04']:.2f}",
        f"{parameter_02:.2f}",
        state.get("status_01", "Status 05"),
        state["status_02"],
        f"{state['val_06']:.2f}",
        f"{state['val_07']:.2f}",
        f"{state['val_08']:.2f}",
        f"{state['val_09']:.2f}",
        f"{state['val_10']:.2f}",
        "5",
        "5",
        "10",
        str(TEST_DURATION),
        port_num,
        equipment_id,
        user_id,
        username,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(CONFIGURATION_VALUES["6e13"]),
    ]
    return "REPORT|" + "|".join(values)


def build_randomized_report_message(state):
    if state.get("status_02") not in VALID_REPORT_STATUSES:
        state["status_02"] = choose_test_result()
    if state["status_02"] == "Result 03":
        state["status_01"] = "Status 05"
    else:
        state["status_01"] = "Status 04"
    report_message = build_report_message(state)
    print("Report status updated.", flush=True)
    return report_message


def build_terminal_ack(status_02):
    if status_02 == "Result 01":
        return "ACK|CMD|PASS"
    if status_02 == "Result 03":
        return "ACK|CMD|ABORT"
    return "ACK|CMD|FAIL"


def generate_graph_samples():
    samples = []
    for index in range(GRAPH_SAMPLE_COUNT):
        elapsed = index * GRAPH_SAMPLE_PERIOD_MS / 1000.0
        if elapsed < 5:
            value_01 = 500.0 + elapsed * 30.0
        elif elapsed < 10:
            value_01 = 650.0 + random.uniform(-5.0, 5.0)
        elif elapsed < 20:
            value_01 = 650.0 - (elapsed - 10) * 2.0
        else:
            value_01 = 630.0
        samples.append(round(value_01 + random.uniform(-2.0, 2.0), 2))
    return samples


async def send_graph(websocket, samples):
    await websocket.send(f"GRAPH_BEGIN|{len(samples)}|{GRAPH_SAMPLE_PERIOD_MS}|0")
    for start_index in range(0, len(samples), GRAPH_PACKET_SIZE):
        packet_samples = samples[start_index:start_index + GRAPH_PACKET_SIZE]
        values = "|".join(str(sample) for sample in packet_samples)
        await websocket.send(f"GRAPH_DATA|{start_index}|{values}")
    await websocket.send(f"GRAPH_END|{len(samples)}")


async def run_dummy_test(websocket, state):
    global LATEST_REPORT

    state["testing"] = True
    state["aborted"] = False
    state["status_01"] = "Status 01"
    state["status_02"] = "Result 04"
    state["val_04"] = 500.0
    state["val_06"] = 0.0
    state["val_07"] = 0.0
    state["val_08"] = 0.0
    state["val_09"] = 0.0
    state["val_10"] = 0.0

    start_time = asyncio.get_running_loop().time()
    print("\nSimulator test started.", flush=True)

    try:
        while True:
            elapsed = asyncio.get_running_loop().time() - start_time
            if elapsed >= TEST_DURATION:
                break

            live_message = build_live_message(state, elapsed)
            print("Sending update.", flush=True)
            await websocket.send(live_message)
            await asyncio.sleep(LIVE_INTERVAL)

        state["status_02"] = choose_test_result()
        state["status_01"] = "Status 04"
        final_live_message = build_live_message(
            state,
            TEST_DURATION,
            terminal_status=state["status_02"],
            terminal_status_01=state["status_01"])
        terminal_ack = build_terminal_ack(state["status_02"])
        print("Sending completion acknowledgement.", flush=True)
        await websocket.send(terminal_ack)

        print("Sending final update.", flush=True)
        await websocket.send(final_live_message)

        graph_samples = generate_graph_samples()
        report_message = build_report_message(state)
        LATEST_REPORT = report_message
        await send_graph(websocket, graph_samples)
        print("\nTest finished.", flush=True)
        print("Sending report.", flush=True)
        await websocket.send(report_message)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        print(f"Simulator test error: {type(error).__name__}", flush=True)
    finally:
        state["testing"] = False


async def handler(websocket, shutdown_event):
    global LATEST_REPORT

    print("Client connected.", flush=True)

    state = {
        "testing": False,
        "test_task": None,
        "live_task": None,
        "parameters": {},
        "val_02": "VALUE_01",
        "val_03": 17,
        "val_04": 500.0,
        "val_06": 0.0,
        "status_01": "Status 04",
        "status_02": "Result 01",
        "aborted": False,
        "val_07": 0.0,
        "val_08": 0.0,
        "val_09": 0.0,
        "val_10": 0.0,
    }

    graph_samples = generate_graph_samples()
    LATEST_REPORT = build_randomized_report_message(state)

    if random.random() < 0.7:
        configuration_04 = float(CONFIGURATION_VALUES["6e14"])
        status_ack = f"ACK|STATUS|01|{configuration_04:.3f}"
        print("Sending initialization acknowledgement.", flush=True)
        await websocket.send(status_ack)
        print("Initialization complete.", flush=True)
    else:
        print("Initialization incomplete.", flush=True)

    try:
        async for message in websocket:
            print("Received message.", flush=True)

            if message == "HELLO":
                await websocket.send("HELLO_ACK")
                continue

            if message == "SHUTDOWN":
                await websocket.send("SHUTDOWN_ACK")
                shutdown_event.set()
                continue

            if message == "GET|CONFIG":
                randomize_configuration()
                for config_message in build_configuration_messages():
                    print("Sending configuration.", flush=True)
                    await websocket.send(config_message)
                continue

            if message == "GET|TEST":
                for parameter_message in build_test_parameter_messages(state):
                    print("Sending parameters.", flush=True)
                    await websocket.send(parameter_message)
                continue

            if message.startswith("SET|CONFIG|"):
                if apply_configuration_message(message):
                    await websocket.send("ACK|SET|CONFIG")
                else:
                    await websocket.send("NACK|SET|CONFIG")
                continue

            if message == "CMD|SAVE":
                print("Configuration saved.", flush=True)
                await websocket.send("ACK|CMD|SAVE")
                continue

            if message.startswith("SET|TEST|"):
                parts = message.split("|", 3)
                if len(parts) == 4:
                    parameter_name = parts[2]
                    parameter_value = parts[3]
                    state["parameters"][parameter_name] = parameter_value
                    print("Parameter stored.", flush=True)
                    await websocket.send(f"ACK|SET|TEST|{parameter_name}")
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

                status_01 = random.choice((0, 1))
                start_ack = f"ACK|CMD|START|STATUS|01|{status_01}"
                print("Sending start acknowledgement.", flush=True)
                await websocket.send(start_ack)

                if status_01 == 0:
                    fail_ack = "ACK|CMD|FAIL"
                    print("Start request rejected.", flush=True)
                    print("Sending failure acknowledgement.", flush=True)
                    await websocket.send(fail_ack)
                    continue

                CONFIGURATION_VALUES["6e13"] = str(int(CONFIGURATION_VALUES["6e13"]) + 1)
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
                state["status_01"] = "Status 05"
                state["status_02"] = "Result 03"

                abort_ack = "ACK|CMD|ABORT"
                print("Sending abort acknowledgement.", flush=True)
                await websocket.send(abort_ack)

                report_message = build_report_message(state)
                LATEST_REPORT = report_message
                graph_samples = generate_graph_samples()

                print("Simulator test aborted.", flush=True)
                print("Sending report.", flush=True)
                await send_graph(websocket, graph_samples)
                await websocket.send(report_message)
                continue

            if message == "CMD|REPORT":
                report_message = build_randomized_report_message(state)
                LATEST_REPORT = report_message
                graph_samples = generate_graph_samples()

                print("Sending report.", flush=True)
                await websocket.send(report_message)
                await send_graph(websocket, graph_samples)
                continue
    except websockets.exceptions.ConnectionClosed:
        print("Client disconnected.", flush=True)
    except Exception as error:
        print(f"Simulator error: {type(error).__name__}", flush=True)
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

        print("Connection closed.", flush=True)


async def _start_dummy(server_state, zeroconf, info, shutdown):
    if server_state["server"] is not None:
        print("Simulator is already connected.", flush=True)
        return

    server = await websockets.serve(
        lambda websocket: handler(websocket, shutdown),
        "0.0.0.0",
        SERVER_PORT,
    )
    server_state["server"] = server
    try:
        await zeroconf.async_register_service(info)
        server_state["registered"] = True
    except Exception:
        server.close()
        await server.wait_closed()
        server_state["server"] = None
        raise

    print("Simulator connected.", flush=True)
    print("Service registered.", flush=True)


async def _stop_dummy(server_state, zeroconf, info):
    server = server_state["server"]
    if server is None:
        print("Simulator is already disconnected.", flush=True)
        return

    server.close()
    await server.wait_closed()
    server_state["server"] = None

    if server_state["registered"]:
        await zeroconf.async_unregister_service(info)
        server_state["registered"] = False

    print("Service disconnected.", flush=True)


async def _terminal_commands(command_queue):
    print("Commands: dih = disable discovery, con = enable discovery, exit = stop simulator", flush=True)
    while True:
        try:
            command = await asyncio.to_thread(input, "dummy> ")
        except (EOFError, KeyboardInterrupt):
            command = "exit"

        command = command.strip().lower()
        if command in ("dih", "con", "exit"):
            await command_queue.put(command)
            if command == "exit":
                return
        elif command:
            print("Unknown command. Use dih, con, or exit.", flush=True)


async def main(window=None, shutdown_event=None):
    shutdown = shutdown_event or asyncio.Event()
    hostname = socket.gethostname()
    ip = socket.gethostbyname(hostname)
    info = ServiceInfo(
        "_sglt._tcp.local.",
        "Test Device 01._sglt._tcp.local.",
        addresses=[socket.inet_aton(ip)],
        port=SERVER_PORT,
    )
    zeroconf = AsyncZeroconf()
    server_state = {"server": None, "registered": False}
    command_queue = asyncio.Queue()
    command_task = asyncio.create_task(_terminal_commands(command_queue))

    try:
        await _start_dummy(server_state, zeroconf, info, shutdown)
        print("Waiting for desktop app connection...", flush=True)

        while not shutdown.is_set():
            command_wait = asyncio.create_task(command_queue.get())
            shutdown_wait = asyncio.create_task(shutdown.wait())
            done, pending = await asyncio.wait(
                (command_wait, shutdown_wait),
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()

            if shutdown_wait in done and shutdown_wait.result():
                break

            command = command_wait.result()
            if command == "dih":
                await _stop_dummy(server_state, zeroconf, info)
            elif command == "con":
                try:
                    await _start_dummy(server_state, zeroconf, info, shutdown)
                except Exception as error:
                    print(f"Could not enable discovery: {type(error).__name__}", flush=True)
            elif command == "exit":
                shutdown.set()
                break
    finally:
        await _stop_dummy(server_state, zeroconf, info)
        command_task.cancel()
        await zeroconf.async_close()


async def stop_server(shutdown_event):
    print("Received shutdown command.", flush=True)
    shutdown_event.set()

if __name__ == "__main__":
    asyncio.run(main())
