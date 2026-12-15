# Tester Application V3

## Purpose

Tester Application V3 is a Windows desktop application for discovering and testing compatible devices over **Bluetooth Low Energy (BLE)** or a **local Wi-Fi network**. It lets an operator connect to a device, view live test information, configure device settings, and save or export test reports.

## How It Works

The application provides a graphical interface built with **PySide6**. BLE devices are discovered with **Bleak**; network devices are discovered through local service discovery. The application keeps device connections and test state in a shared session layer, so the interface can show status updates and live values as they arrive.

Device messages are decoded using known service and characteristic identifiers and data types. The application uses those decoded values to display test progress and graph data, and to build reports.

## Main Features

- Discover and connect to devices over BLE or the local network.
- View device state, live test values, and graph data.
- Set test parameters and device configuration; apply supported Wi-Fi settings.
- Start or abort a test and request its report.
- Keep a local device registry and report history using SQLite.
- Search, sort, and filter reports; view them and export them as JSON or PDF.
- View application logs to help diagnose communication and test issues.

## Approach and Concepts

I approached the problem by separating device communication from the user interface. BLE and network connections use different discovery and messaging methods, while the device session layer gives the rest of the application a consistent way to work with connection state, configuration, test actions, and results.

The application brings together:

- **Asynchronous I/O:** `asyncio` and `qasync` keep device communication responsive alongside the Qt interface.
- **Device discovery and communication:** BLE scanning and GATT operations, plus local network service discovery and WebSocket messages.
- **Protocol decoding and encoding:** Known identifiers and data types are used to interpret device values and prepare supported writes.
- **Event-driven UI updates:** Qt signals communicate session, status, report, and graph changes to the interface.
- **Local persistence and reporting:** SQLite stores device and report data; reports can be exported for review.

## Device Testing and Improvements

I used an iterative connect–test–observe process with compatible devices. I checked that devices could be discovered and connected, then exercised the available configuration and parameter controls. During test runs, I observed the live values and status transitions, requested the completed report and graph, and checked that saved reports could be reopened and exported.

When behavior did not match what the device reported, the protocol decoding, session state, and logs provided places to investigate the issue. I repeated the relevant checks after adjustments, including reconnecting and testing through the available connection methods. This helped improve the handling of device responses and the clarity of the operator workflow.

## Dummy Server

The file dummy.py is a simulated device server for testing the Wi-Fi communication functionality without requiring a physical device.

## Installation

Run TesterApplicationV3-Setup-1.3.0.
