import base64
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app_paths import user_data_path


LEGACY_REPORT_FIELDS = {
    "sglt_id": "val_01",
    "rfid": "val_02",
    "battery": "val_03",
    "pressure": "val_04",
    "temperature": "val_05",
    "device_status": "status_01",
    "test_status": "status_02",
    "seal_pressure": "val_06",
    "stbl_start": "val_07",
    "stbl_end": "val_08",
    "hold_start": "val_09",
    "hold_end": "val_10",
    "fill_time": "val_11",
    "stbl_time": "val_12",
    "hold_time": "val_13",
    "total_time": "val_14",
    "tester_ids": "val_15",
    "report_serial": "report_id",
}

LEGACY_RESULT_VALUES = {
    "Test_Pass": "Result 01",
    "Test_Fail": "Result 02",
    "Fail 1": "Result 02",
    "Low seal pressure": "Result 02",
    "BMP Abnormal": "Result 02",
    "Fillsfty_exceed": "Result 02",
    "Stabilizing Fail": "Result 02",
    "Fail 2": "Result 02",
    "Seal timeout": "Result 02",
    "Test_Fail_p_drop": "Result 02",
    "abort": "Result 03",
    "Test in Progress": "Result 04",
    "Standby": "Result 05",
    "New_test": "Result 06",
    "Ready for testing": "Result 06",
}

LEGACY_DEVICE_STATUS_VALUES = {
    "Filling": "Status 01",
    "Stabilizing": "Status 02",
    "Hold time": "Status 03",
    "Complete": "Status 04",
    "Standby": "Status 05",
    "ABORT": "Status 05",
}


def _normalize_report_values(report_values):
    values = dict(report_values or {})
    for legacy_name, generic_name in LEGACY_REPORT_FIELDS.items():
        if generic_name not in values and legacy_name in values:
            values[generic_name] = values[legacy_name]
        values.pop(legacy_name, None)
    if values.get("status_02") not in (None, ""):
        result = values["status_02"]
        values["status_02"] = LEGACY_RESULT_VALUES.get(
            result,
            result if isinstance(result, str) and result.startswith("Result ") else "Result 02")
    if values.get("status_01") not in (None, ""):
        status = values["status_01"]
        values["status_01"] = LEGACY_DEVICE_STATUS_VALUES.get(
            status,
            status if isinstance(status, str) and status.startswith("Status ") else "Status 06")
    return values


class ReportDatabase:
    def __init__(self, db_path=None):
        if db_path is None:
            db_path = user_data_path("reports.db")
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._create_tables()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _create_tables(self):
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS reports (
                    report_id TEXT PRIMARY KEY,
                    device_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    transport TEXT NOT NULL,
                    report_values TEXT NOT NULL,
                    graph_values TEXT NOT NULL,
                    sample_period REAL,
                    signature TEXT
                )
            """)
            columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(reports)").fetchall()
            }
            if "device_name" not in columns:
                connection.execute(
                    "ALTER TABLE reports ADD COLUMN device_name TEXT NOT NULL DEFAULT 'Unknown Device'"
                )
            if "signature" not in columns:
                connection.execute("ALTER TABLE reports ADD COLUMN signature TEXT")
            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_reports_created_at
                ON reports(created_at)
            """)

    def report_exists(self, report_id):
        with self._connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM reports WHERE report_id = ?",
                (report_id,)
            ).fetchone()
        return row is not None

    def save_report(self, report, overwrite=False):
        report_id = report.get("report_id")
        if not report_id:
            raise ValueError("Report is missing report_id.")
        if not report.get("transport"):
            raise ValueError("Report is missing transport.")
        if report.get("report_values") is None or report.get("graph_values") is None:
            raise ValueError("Report is incomplete.")
        signature = report.get("signature")
        if isinstance(signature, bytes):
            signature = base64.b64encode(signature).decode("ascii")
        report_values = json.dumps(_normalize_report_values(report["report_values"]))
        graph_values = json.dumps(report["graph_values"])
        sample_period = report.get("sample_period")
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            if overwrite:
                cursor = connection.execute("""
                    UPDATE reports
                    SET device_name = ?, created_at = ?, transport = ?,
                        report_values = ?, graph_values = ?, sample_period = ?,
                        signature = ?
                    WHERE report_id = ?
                """, (
                    report.get("device_name") or "Unknown Device",
                    created_at,
                    report["transport"],
                    report_values,
                    graph_values,
                    sample_period,
                    signature,
                    report_id
                ))
                if cursor.rowcount == 0:
                    raise ValueError("Cannot overwrite a report that does not exist.")
                return True
            connection.execute("""
                INSERT INTO reports (
                    report_id, device_name, created_at, transport,
                    report_values, graph_values, sample_period, signature
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                report_id,
                report.get("device_name") or "Unknown Device",
                created_at,
                report["transport"],
                report_values,
                graph_values,
                sample_period,
                signature
            ))
        return True

    def get_reports(self):
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT report_id, device_name, created_at, report_values
                FROM reports
                ORDER BY created_at DESC
            """).fetchall()
        return [
            {
                "report_id": row[0],
                "device_name": row[1],
                "created_at": row[2],
                "report_values": _normalize_report_values(json.loads(row[3])),
            }
            for row in rows
        ]

    def get_report(self, report_id):
        with self._connect() as connection:
            row = connection.execute("""
                SELECT device_name, created_at, transport, report_values,
                       graph_values, sample_period, signature
                FROM reports
                WHERE report_id = ?
            """, (report_id,)).fetchone()
        if row is None:
            return None
        signature = base64.b64decode(row[6]) if row[6] else None
        return {
            "report_id": report_id,
            "device_name": row[0],
            "created_at": row[1],
            "transport": row[2],
            "report_values": _normalize_report_values(json.loads(row[3])),
            "graph_values": json.loads(row[4]),
            "sample_period": row[5],
            "signature": signature}

    def delete_report(self, report_id):
        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM reports WHERE report_id = ?",
                (report_id,)
            )
            return cursor.rowcount > 0