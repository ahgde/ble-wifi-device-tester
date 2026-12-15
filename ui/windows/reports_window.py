
import json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDateTimeEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

from ui.windows.test_report import TestReportWindow, REPORT_DISPLAY_FIELDS

class ReportsWindow(QWidget):
    def __init__(self, report_database, device_sessions=None, parent=None):
        super().__init__(parent)
        self.report_database = report_database
        self.device_sessions = device_sessions or []
        self._open_report_windows = []
        self._sort_mode = "date"
        self._sort_ascending = False
        self._result_priority = ["pass", "aborted", "fail"]
        self._active_filter = None
        self.setObjectName("reportsWindow")
        self.setWindowTitle("Test Reports")
        self.resize(550, 750)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(12)
        search_widget = QWidget()
        search_widget.setObjectName("testFieldWidget")
        search_layout = QVBoxLayout(search_widget)
        search_layout.setContentsMargins(8,8,8,8)
        search_layout.setSpacing(6)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search")
        self.search_input.textChanged.connect(self.load_reports)
        search_layout.addWidget(self.search_input)
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(20)

        sort_widget = QWidget()
        sort_widget.setObjectName("testFieldWidget")
        sort_section = QVBoxLayout(sort_widget)
        sort_section.setContentsMargins(6,6,6,6)
        sort_section.setSpacing(4)

        sort_label = QLabel("Sort by")
        sort_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        sort_section.addWidget(sort_label)

        sort_buttons_layout = QHBoxLayout()
        sort_buttons_layout.setSpacing(4)

        self.sort_name_button = QPushButton("Name")
        self.sort_name_button.setObjectName("sortResultButton")
        self.sort_date_button = QPushButton("Date")
        self.sort_date_button.setObjectName("sortResultButton")
        self.sort_result_button = QPushButton("Result")
        self.sort_result_button.setObjectName("sortResultButton")

        self.sort_buttons = [
            self.sort_name_button,
            self.sort_date_button,
            self.sort_result_button,]

        for button in self.sort_buttons:
            button.setCheckable(False)
            button.setFixedHeight(27)
            sort_buttons_layout.addWidget(button)

        self.sort_name_button.clicked.connect(self._sort_by_name)
        self.sort_date_button.clicked.connect(self._sort_by_date)
        self.sort_result_button.clicked.connect(self._sort_by_result)

        sort_section.addLayout(sort_buttons_layout)

        filter_widget = QWidget()
        filter_widget.setObjectName("testFieldWidget")
        filter_section = QVBoxLayout(filter_widget)
        filter_section.setContentsMargins(6,6,6,6)
        filter_section.setSpacing(4)

        filter_label = QLabel("Filter by")
        filter_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        filter_section.addWidget(filter_label)

        filter_buttons_layout = QHBoxLayout()
        filter_buttons_layout.setSpacing(4)

        self.filter_pass_button = QPushButton("Pass")
        self.filter_pass_button.setObjectName("sortResultButton")
        self.filter_abort_button = QPushButton("Abort")
        self.filter_abort_button.setObjectName("sortResultButton")
        self.filter_fail_button = QPushButton("Fail")
        self.filter_fail_button.setObjectName("sortResultButton")

        self.filter_buttons = {
            "pass": self.filter_pass_button,
            "aborted": self.filter_abort_button,
            "fail": self.filter_fail_button,}

        for category, button in self.filter_buttons.items():
            button.setCheckable(True)
            button.setFixedHeight(27)
            button.clicked.connect(
                lambda checked=False, value=category: self._set_filter(value))
            filter_buttons_layout.addWidget(button)

        filter_section.addLayout(filter_buttons_layout)

        controls_layout.addWidget(sort_widget, 1)
        controls_layout.addWidget(filter_widget, 1)
        search_layout.addLayout(controls_layout)
        layout.addWidget(search_widget)     
        self.report_list = QWidget()
        self.report_layout = QVBoxLayout(self.report_list)
        self.report_layout.setContentsMargins(8,8,8,8)
        self.report_layout.setSpacing(10)
        self.report_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setWidget(self.report_list)
        layout.addWidget(self.scroll_area)
        for device_session in self.device_sessions:
            device_session.report_database_changed.connect(self.load_reports)
        self.load_reports()

    def load_reports(self):
        while self.report_layout.count():
            item = self.report_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        search_text = self.search_input.text().strip().casefold()
        reports = self.report_database.get_reports()
        reports = [
            report for report in reports
            if search_text in str(report.get("created_at") or "").casefold()
            or search_text in str(report.get("device_name") or "").casefold()]
        if self._active_filter is not None:
            reports = [
                report for report in reports
                if self._get_result_category(report) == self._active_filter]
        if self._sort_mode == "name":
            reports.sort(
                key=lambda report: str(report.get("device_name") or "Unknown device").casefold(),
                reverse=not self._sort_ascending)
        elif self._sort_mode == "date":
            reports.sort(
                key=self._get_report_timestamp,
                reverse=not self._sort_ascending)
        elif self._sort_mode == "result":
            priority = {
                category: index
                for index, category in enumerate(self._result_priority)}
            reports.sort(
                key=lambda report: (
                    priority.get(self._get_result_category(report), len(priority)),
                    self._get_report_result(report).casefold()))
        if not reports:
            self.report_layout.addWidget(QLabel("No reports match your search or filters."))
            return
        for report in reports:
            report_card = QFrame()
            report_card.setObjectName("reportCard")
            report_card.setFrameShape(QFrame.Shape.StyledPanel)
            report_card.setFrameShadow(QFrame.Shadow.Plain)
            card_layout = QHBoxLayout(report_card)
            card_layout.setContentsMargins(10,5,10,5)
            card_layout.setSpacing(10)
            details_layout = QHBoxLayout()
            device_label = QLabel("Device")
            device_label.setObjectName("reportDeviceName")
            created_at = QLabel(self._format_timestamp(report["created_at"]))
            created_at.setObjectName("reportCreatedAt")
            details_layout.addWidget(device_label)
            details_layout.addWidget(created_at)
            view_button = QPushButton("View Report")
            view_button.clicked.connect(lambda checked=False, report_id=report["report_id"]: self.view_report(report_id))
            options_button = QToolButton()
            options_button.setText("⋮")
            options_button.setFixedSize(24, 28)
            options_button.setObjectName("reportOptionsButton")
            options_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            options_menu = QMenu(options_button)
            options_menu.setObjectName("reportOptionsMenu")
            json_action = options_menu.addAction("Export to JSON")
            pdf_action = options_menu.addAction("Export to PDF")
            delete_action = options_menu.addAction("Delete")
            json_action.triggered.connect(lambda checked=False, report_id=report["report_id"]: self.export_json(report_id))
            pdf_action.triggered.connect(lambda checked=False, report_id=report["report_id"]: self.export_pdf(report_id))
            delete_action.triggered.connect(lambda checked=False, report_id=report["report_id"]: self.confirm_delete_report(report_id))
            options_button.setMenu(options_menu)
            card_layout.addLayout(details_layout, 1)
            card_layout.addWidget(view_button)
            card_layout.addWidget(options_button, alignment=Qt.AlignmentFlag.AlignCenter)
            self.report_layout.addWidget(report_card)

    def _sort_by_name(self):
        if self._sort_mode == "name":
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_mode = "name"
            self._sort_ascending = True
        self.load_reports()

    def _sort_by_date(self):
        if self._sort_mode == "date":
            self._sort_ascending = not self._sort_ascending
        else:
            self._sort_mode = "date"
            self._sort_ascending = False
        self.load_reports()

    def _sort_by_result(self):
        if self._sort_mode == "result":
            self._result_priority.append(self._result_priority.pop(0))
        else:
            self._sort_mode = "result"
            self._result_priority = ["pass", "aborted", "fail"]
        self.load_reports()

    def _set_filter(self, category):
        self._active_filter = None if self._active_filter == category else category
        for other_category, button in self.filter_buttons.items():
            button.setChecked(other_category == self._active_filter)
        self.load_reports()

    def _get_report_result(self, report):
        report_values = report.get("report_values") or {}
        return str(report_values.get("status_02") or "").strip()

    def _get_result_category(self, report):
        result = self._get_report_result(report).strip().casefold()
        if result == "result 01":
            return "pass"
        if result == "result 03":
            return "aborted"
        if result == "result 02":
            return "fail"
        return "unknown"

    def _get_report_timestamp(self, report):
        try:
            return datetime.fromisoformat(str(report.get("created_at") or ""))
        except (TypeError, ValueError):
            return datetime.min

    def _format_timestamp(self, created_at):
        try:
            timestamp = datetime.fromisoformat(created_at)
            return timestamp.strftime("%Y/%m/%d %I:%M%p").lstrip("0").replace(" 0", " ").lower()
        except (TypeError, ValueError):
            return str(created_at)

    def view_report(self, report_id):
        report_data = self.report_database.get_report(report_id)
        if report_data is None:
            QMessageBox.warning(self, "Report Unavailable", "This report could not be found.")
            self.load_reports()
            return
        report_window = TestReportWindow(report_data, read_only=True)
        self._open_report_windows.append(report_window)
        report_window.show()

    def confirm_delete_report(self, report_id):
        answer = QMessageBox.question(
            self,
            "Delete Report",
            "Are you sure you want to delete this report? This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.report_database.delete_report(report_id):
            self.load_reports()
        else:
            QMessageBox.warning(self, "Delete Failed", "The report could not be deleted.")

    def export_json(self, report_id):
        report_data = self.report_database.get_report(report_id)
        if report_data is None:
            QMessageBox.warning(self, "Export Failed", "This report could not be found.")
            self.load_reports()
            return
        default_name = f"Report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Report",
            str(Path.home() / default_name),
            "JSON Files (*.json)"
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".json"):
            file_path += ".json"
        try:
            report_data["device_name"] = "Device"
            report_values = report_data.get("report_values", {})
            display_names = {
                field_name: label_text
                for field_name, label_text, _unit in REPORT_DISPLAY_FIELDS}
            export_values = {}
            next_value_number = len(REPORT_DISPLAY_FIELDS) + 1
            for field_name, value in report_values.items():
                label = display_names.get(field_name)
                if label is None:
                    label = f"Val {next_value_number:02d}"
                    next_value_number += 1
                if field_name == "status_02" and value not in (None, ""):
                    value = (
                        "Passed" if value == "Result 01"
                        else "Aborted" if value == "Result 03"
                        else "Failed")
                elif field_name == "status_01" and value not in (None, ""):
                    value = (
                        "Idle" if value == "Status 05"
                        else "Complete" if value == "Status 04"
                        else "Failed" if value == "Status 06"
                        else "Active")
                export_values[label] = value
            report_data["report_values"] = export_values
            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(report_data, file, indent=4, ensure_ascii=False)
        except (OSError, TypeError, ValueError) as error:
            QMessageBox.critical(self, "Export Failed", f"Could not export the report:\n{error}")
            return

    def export_pdf(self, report_id):
        import io
        import matplotlib.pyplot as plt
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, KeepTogether, Table, TableStyle
        report_data = self.report_database.get_report(report_id)
        if report_data is None:
            QMessageBox.warning(self, "Export Failed", "This report could not be found.")
            self.load_reports()
            return
        device_name = "Report"
        report_values = report_data.get("report_values", {})
        graph_samples = report_data.get("graph_values", [])
        sample_period = report_data.get("sample_period", 500)
        test_date = report_values.get("date_time") or "Not available"
        test_status = report_values.get("status_02", "")
        if test_status == "Result 01":
            result_text = "Test Pass"
        elif test_status == "Result 03":
            result_text = "Test Aborted"
        elif test_status == "Result 02":
            result_text = "Test Failed"
        else:
            result_text = "..."
        default_name = f"{device_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        file_path, _ = QFileDialog.getSaveFileName(self, "Export Report as PDF", str(Path.home() / "Documents" / default_name), "PDF Files (*.pdf)")
        if not file_path:
            return
        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"
        page_background = "#85E6F1"
        dark_border_text = "#2B656B"
        header_border = "#163C41"
        header_background = "#2B656B"
        body_text = "#103A40"
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("ReportTitle", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=18, leading=22, alignment=TA_CENTER, textColor=colors.HexColor(header_border), spaceAfter=10)
        heading_style = ParagraphStyle("ReportHeading", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=14, leading=17, alignment=TA_CENTER, textColor=colors.HexColor(dark_border_text), spaceBefore=8, spaceAfter=6)
        field_style = ParagraphStyle("ReportField", parent=styles["Normal"], fontName="Helvetica", fontSize=11, leading=15, alignment=TA_LEFT, textColor=colors.HexColor(body_text), spaceAfter=0)
        meta_style = ParagraphStyle("ReportMeta", parent=styles["Normal"], fontName="Helvetica", fontSize=12, leading=16, alignment=TA_CENTER, textColor=colors.HexColor(body_text), spaceAfter=6)
        story = []
        story.append(Paragraph(device_name, title_style))
        story.append(Paragraph(f"<b>Test Date:</b> {test_date}", meta_style))
        story.append(Paragraph(f"<b>Test Status:</b> {result_text}", meta_style))
        story.append(Spacer(1, 18))
        report_rows = []
        for field_name, label_text, unit_text in REPORT_DISPLAY_FIELDS:
            value = report_values.get(field_name)
            if field_name == "status_02" and value not in (None, ""):
                value = (
                    "Passed" if value == "Result 01"
                    else "Aborted" if value == "Result 03"
                    else "Failed")
            elif field_name == "status_01" and value not in (None, ""):
                value = (
                    "Idle" if value == "Status 05"
                    else "Complete" if value == "Status 04"
                    else "Failed" if value == "Status 06"
                    else "Active")
            value_text = "--" if value in (None, "") else str(value)
            unit_text = f" {unit_text}" if unit_text else ""
            label_paragraph = Paragraph(f"<b>{label_text}:</b>", field_style)
            value_paragraph = Paragraph(f"{value_text}{unit_text}", field_style)
            report_rows.append([label_paragraph, value_paragraph])
        report_table = Table(report_rows, colWidths=[95 * mm, 45 * mm], hAlign="CENTER")
        report_table.setStyle(TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ("LINEBELOW", (0, 0), (-1, -1), 0, colors.transparent),
            ("BOX", (0, 0), (-1, -1), 0, colors.transparent)
        ]))
        story.append(report_table)
        story.append(Spacer(1, 16))
        graph_buffer = io.BytesIO()
        figure, axis = plt.subplots(figsize=(7.0, 3.8))
        x_values = [index * (sample_period / 1000.0) for index in range(len(graph_samples))]
        axis.plot(x_values, graph_samples, linewidth=2)
        axis.set_xlabel("Val 02")
        axis.set_ylabel("Val 01")
        axis.grid(True, alpha=0.25)
        if len(graph_samples) > 1:
            axis.set_xlim(0, (len(graph_samples) - 1) * (sample_period / 1000.0))
        figure.tight_layout()
        figure.savefig(graph_buffer, format="png", dpi=180)
        plt.close(figure)
        graph_buffer.seek(0)
        graph_image = Image(graph_buffer, width=170 * mm, height=92 * mm, kind="proportional")
        graph_image.hAlign = "CENTER"
        graph_frame = Table([[graph_image]], colWidths=[172 * mm], hAlign="CENTER")
        graph_frame.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 1.5, colors.HexColor(header_border)),
            ("LEFTPADDING", (0, 0), (-1, -1), 1 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 1 * mm),
            ("TOPPADDING", (0, 0), (-1, -1), 1 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1 * mm)
        ]))
        story.append(KeepTogether([
            Paragraph("Graph", heading_style),
            graph_frame
        ]))
        story.append(Spacer(1, 12))
        signature_data = report_data.get("signature")
        if signature_data:
            try:
                signature_buffer = io.BytesIO(signature_data)
                signature_image = Image(signature_buffer, width=55 * mm, height=22 * mm, kind="proportional")
                signature_image.hAlign = "CENTER"
                story.append(Paragraph("Signature", heading_style))
                story.append(signature_image)
            except (OSError, ValueError, TypeError) as error:
                story.append(Paragraph(f"<b>Signature:</b> Could not load the saved signature image: {error}", field_style))
        else:
            story.append(Paragraph("<b>Signature:</b> --", field_style))
        document = SimpleDocTemplate(file_path, pagesize=A4, rightMargin=15 * mm, leftMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
        def draw_page(canvas, doc):
            canvas.saveState()
            page_width, page_height = A4
            canvas.setFillColor(colors.HexColor(page_background))
            canvas.rect(0, 0, page_width, page_height, fill=1, stroke=0)
            canvas.setStrokeColor(colors.HexColor(header_border))
            canvas.setLineWidth(1.5)
            canvas.rect(8 * mm, 8 * mm, page_width - 16 * mm, page_height - 16 * mm, fill=0, stroke=1)
            canvas.restoreState()
        try:
            document.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
        except (OSError, ValueError, TypeError, RuntimeError) as error:
            QMessageBox.critical(self, "Export Failed", f"Could not export the PDF:\n{error}")
            return
        QMessageBox.information(self, "Export Complete", "The report was exported successfully.")
