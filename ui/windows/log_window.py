import logging
from datetime import datetime

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QTextEdit, QVBoxLayout, QWidget

class PersistentCheckMenu(QMenu):
    def mouseReleaseEvent(self, event):
        action = self.actionAt(event.pos())
        if action and action.isCheckable() and action.isEnabled():
            action.setChecked(not action.isChecked())
            event.accept()
            return
        super().mouseReleaseEvent(event)


class LogWindow(QDialog):
    MAX_RECORDS = 5000
    CLASSIFICATION_COLORS = {
        "LIVE": "#7ffd81",
        "INFO": "#5edfff",
        "DEV": "#fde77c",
        "ERROR": "#ff7171",
        "WARNING": "#ffad5f"}
    FILTER_CLASSIFICATIONS = (
        "INFO",
        "DEV",
        "ERROR",
        "WARNING")
    DEFAULT_COLOR = "#7fa5fd"
    LIVE_CLASSIFICATION = "LIVE"
    UNCLASSIFIED = "UNCLASSIFIED"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Logs")
        self.setObjectName("logWindow")
        self.resize(950, 550)
        self.records = []
        self.classification_filters = {}

        self.search_input = QLineEdit(self)
        self.search_input.setObjectName("logFilterLine")
        self.search_input.setPlaceholderText("Find")
        self.search_input.returnPressed.connect(self.find_next)

        self.match_case_checkbox = QCheckBox("Match case", self)
        self.match_case_checkbox.setObjectName("matchCaseCheckbox")

        self.find_previous_button = QPushButton("˄", self)
        self.find_previous_button.clicked.connect(self.find_previous)

        self.find_next_button = QPushButton("˅", self)
        self.find_next_button.clicked.connect(self.find_next)

        self.search_status = QLabel("", self)

        search_row = QHBoxLayout()
        search_row.setContentsMargins(8, 4, 8, 4)
        search_row.setSpacing(8)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.match_case_checkbox)
        search_row.addWidget(self.find_previous_button)
        search_row.addWidget(self.find_next_button)
        search_row.addWidget(self.search_status)

        self.log_output = QTextEdit(self)
        self.log_output.setReadOnly(True)
        self.log_output.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        font = QFont("Courier Prime", 10)
        font.setStyleHint(QFont.StyleHint.Monospace)
        self.log_output.setFont(font)
        self.log_output.setObjectName("logOutput")

        self.show_live_checkbox = QCheckBox("Show Live Messages", self)
        self.show_live_checkbox.setToolTip("Show live reader messages/notifications.")
        self.show_live_checkbox.setObjectName("showLiveCheckbox")
        self.show_live_checkbox.setChecked(False)
        self.show_live_checkbox.stateChanged.connect(self.refresh_logs)

        self.show_every_log_checkbox = QCheckBox("Show every log", self)
        self.show_every_log_checkbox.setToolTip("Show application specific logs (This will include background task logs aswell).")
        self.show_every_log_checkbox.setObjectName("showEveryLogCheckbox")
        self.show_every_log_checkbox.setChecked(False)
        self.show_every_log_checkbox.stateChanged.connect(self.refresh_logs)

        self.filter_button = QPushButton("Filters", self)
        self.filter_button.setObjectName("filterButton")
        self.filter_menu = PersistentCheckMenu(self.filter_button)
        self.filter_menu.setObjectName("classificationFilterMenu")

        for classification in self.FILTER_CLASSIFICATIONS:
            action = self.filter_menu.addAction(classification)
            action.setCheckable(True)
            action.setChecked(True)
            action.toggled.connect(self.refresh_logs)
            self.classification_filters[classification] = action

        self.filter_button.setMenu(self.filter_menu)

        self.save_button = QPushButton("Save", self)
        self.save_button.setObjectName("saveFilteredLogsButton")
        self.save_button.clicked.connect(self.save_filtered_logs)

        filter_widget = QWidget(self)
        filter_widget.setObjectName("logFilterWidget")
        self.filter_layout = QHBoxLayout(filter_widget)
        self.filter_layout.setContentsMargins(8, 4, 8, 4)
        self.filter_layout.setSpacing(12)
        self.filter_layout.addWidget(self.show_live_checkbox)
        self.filter_layout.addWidget(self.show_every_log_checkbox)
        self.filter_layout.addStretch()

        filter_scroll = QScrollArea(self)
        filter_scroll.setObjectName("logFilterScroll")
        filter_scroll.setWidgetResizable(True)
        filter_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        filter_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        filter_scroll.setFixedHeight(42)
        filter_scroll.setWidget(filter_widget)

        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(8, 4, 8, 4)
        filter_row.setSpacing(8)
        filter_row.addWidget(filter_scroll, 1)
        filter_row.addWidget(self.filter_button)
        filter_row.addWidget(self.save_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(filter_row)
        layout.addLayout(search_row)
        layout.addWidget(self.log_output)
        self.match_case_checkbox.stateChanged.connect(self._search_settings_changed)

    def set_emitter(self, emitter):
        emitter.record_received.connect(self.append_record)

    def _get_classification(self, record):
        return getattr(record, "classification", self.UNCLASSIFIED) or self.UNCLASSIFIED

    def _get_type(self, record):
        return getattr(record, "type", None)

    def _get_record_message(self, record):
        try:
            return record.getMessage()
        except (TypeError, ValueError):
            return f"{record.msg} {record.args}".strip()

    def _is_visible(self, record):
        classification = self._get_classification(record)
        if classification == self.LIVE_CLASSIFICATION:
            return self.show_live_checkbox.isChecked()
        if classification == self.UNCLASSIFIED:
            return self.show_every_log_checkbox.isChecked()
        action = self.classification_filters.get(classification)
        return action is None or action.isChecked()

    def _get_visible_records(self):
        return [record for record in self.records if self._is_visible(record)]

    def _format_record(self, record):
        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        device_name = getattr(record, "device_name", "Application")
        record_type = self._get_type(record)
        type_prefix = f"[{record_type}] " if record_type else ""
        prefix = f"{device_name} | {timestamp} >> {type_prefix}"
        lines = self._get_record_message(record).splitlines() or [""]
        formatted_lines = [prefix + lines[0]]
        formatted_lines.extend(" " * len(prefix) + line for line in lines[1:])
        if record.exc_info:
            formatted_lines.extend(
                " " * len(prefix) + line
                for line in logging.Formatter().formatException(record.exc_info).splitlines())
        return "\n".join(formatted_lines)

    @Slot(object)
    def append_record(self, record):
        self.records.append(record)
        if len(self.records) > self.MAX_RECORDS:
            self.records = self.records[-self.MAX_RECORDS:]
            self.refresh_logs()
            return
        if self._is_visible(record):
            self._append_record_to_view(record)

    def _append_record_to_view(self, record):
        scrollbar = self.log_output.verticalScrollBar()
        was_at_bottom = scrollbar.value() >= scrollbar.maximum() - 2

        timestamp = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        device_name = getattr(record, "device_name", "Application")
        record_type = self._get_type(record)
        type_prefix = f"[{record_type}] " if record_type else ""
        prefix = f"{device_name} | {timestamp} >> {type_prefix}"
        lines = self._get_record_message(record).splitlines() or [""]

        char_format = QTextCharFormat()
        classification = self._get_classification(record)
        color = self.CLASSIFICATION_COLORS.get(classification, self.DEFAULT_COLOR)
        char_format.setForeground(QColor(color))

        metrics = QFontMetricsF(self.log_output.font())
        prefix_width = metrics.horizontalAdvance(prefix)

        block_format = QTextBlockFormat()
        block_format.setLeftMargin(prefix_width)
        block_format.setTextIndent(-prefix_width)

        cursor = self.log_output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        if not self.log_output.document().isEmpty():
            cursor.insertBlock()

        cursor.setBlockFormat(block_format)
        cursor.insertText(prefix + lines[0], char_format)

        continuation_format = QTextBlockFormat()
        continuation_format.setLeftMargin(prefix_width)
        continuation_format.setTextIndent(0)

        for line in lines[1:]:
            cursor.insertBlock()
            cursor.setBlockFormat(continuation_format)
            cursor.insertText(line, char_format)

        if record.exc_info:
            for line in logging.Formatter().formatException(record.exc_info).splitlines():
                cursor.insertBlock()
                cursor.setBlockFormat(continuation_format)
                cursor.insertText(line, char_format)

        if was_at_bottom:
            self.log_output.setTextCursor(cursor)
            self.log_output.ensureCursorVisible()

    @Slot()
    def refresh_logs(self, *_):
        scrollbar = self.log_output.verticalScrollBar()
        old_scroll_value = scrollbar.value()
        was_at_bottom = old_scroll_value >= scrollbar.maximum() - 2
        self.log_output.clear()
        for record in self._get_visible_records():
            self._append_record_to_view(record)
        if not was_at_bottom:
            scrollbar.setValue(old_scroll_value)
        self.search_status.clear()

    def _search_settings_changed(self, *_):
        self.search_status.clear()
        if self.search_input.text():
            self.find_next()

    def _find(self, backwards=False):
        search_text = self.search_input.text()
        if not search_text:
            self.search_status.setText("")
            return
        flags = QTextDocument.FindFlag(0)
        if self.match_case_checkbox.isChecked():
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if backwards:
            flags |= QTextDocument.FindFlag.FindBackward
        cursor = self.log_output.textCursor()
        document = self.log_output.document()
        found_cursor = document.find(search_text, cursor, flags)
        if not found_cursor.isNull():
            self.log_output.setTextCursor(found_cursor)
            self.log_output.ensureCursorVisible()
            self.search_status.setText("Found")
            return
        if backwards:
            cursor.movePosition(QTextCursor.MoveOperation.End)
        else:
            cursor.movePosition(QTextCursor.MoveOperation.Start)
        found_cursor = document.find(search_text, cursor, flags)
        if not found_cursor.isNull():
            self.log_output.setTextCursor(found_cursor)
            self.log_output.ensureCursorVisible()
            self.search_status.setText("Found")
        else:
            self.search_status.setText("No match")

    @Slot()
    def find_next(self):
        self._find()

    @Slot()
    def find_previous(self):
        self._find(backwards=True)

    @Slot()
    def save_filtered_logs(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save", "application.log", "Log files (*.log);;Text files (*.txt);;All files (*)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(
                self._format_record(record)
                for record in self.records
                if self._is_visible(record)))