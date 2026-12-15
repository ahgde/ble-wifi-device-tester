from PySide6.QtCore import Qt, QDateTime
from PySide6.QtGui import QDoubleValidator, QIntValidator
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QDateTimeEdit,
)

from datetime import datetime
TEST_PARAMETER_DEFAULTS = {
    "6e01": "500.0",
    "6e02": "25",
    "6e03": "60",
    "6e04": "30",
    "6e05": "150.0",
    "6e06": "100.0",
    "6e07": "120",
    "6e09": "TEST_USER_1",
    "6e0a": "USER_01",
    "6e0b": "EQUIP_01",
    "6e0c": "1",
}

class ParameterFieldWidget(QWidget):
    def __init__(self, uuid, label_text, unit_text="", parameter_uuid = None, validator=None, max_length=None, parent=None):
        super().__init__(parent)
        self.uuid = uuid
        self.setObjectName("parameterFieldWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(44)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        self.name_label = QLabel(label_text)
        self.name_label.setObjectName("parameterFieldLabel")
        self.name_label.setWordWrap(True)

        self.value_input = QLineEdit()
        self.value_input.setObjectName("parameterFieldLine")
        self.value_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_input.setFixedWidth(110)

        if validator is not None:
            self.value_input.setValidator(validator)
        if max_length is not None:
            self.value_input.setMaxLength(max_length)

        self.unit_label = QLabel(unit_text)
        self.unit_label.setObjectName("parameterFieldUnit")

        layout.addWidget(self.name_label, 1)
        layout.addWidget(self.value_input)
        if unit_text:
            layout.addWidget(self.unit_label)

    def value(self):
        return self.value_input.text().strip()

    def set_value(self, value):
        self.value_input.setText("" if value is None else str(value))

class DateTimeParameterFieldWidget(QWidget):
    def __init__(self, uuid, label_text, parent=None):
        super().__init__(parent)

        self.uuid = uuid

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(8)

        self.label = QLabel(label_text)

        self.value_input = QDateTimeEdit()
        self.value_input.setDateTime(
            QDateTime.currentDateTime()
        )
        self.value_input.setDisplayFormat(
            "yyyy-MM-dd HH:mm:ss"
        )
        self.value_input.setCalendarPopup(True)

        layout.addWidget(self.label)
        layout.addStretch()
        layout.addWidget(self.value_input)

    def value(self):
        return self.value_input.dateTime().toString(
            "yyyy-MM-dd HH:mm:ss"
        )

    def set_value(self, value):
        date_time = QDateTime.fromString(
            str(value),
            "yyyy-MM-dd HH:mm:ss",
        )

        if date_time.isValid():
            self.value_input.setDateTime(date_time)

class ParameterGroupWidget(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("parameterGroupWidget")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("parameterGroupTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)

        self.fields_layout = QVBoxLayout()
        self.fields_layout.setSpacing(6)
        layout.addLayout(self.fields_layout)

    def add_field(self, field_widget):
        self.fields_layout.addWidget(field_widget)

class ParametersWindow(QWidget):
    def __init__(self, session, anchor_button, parent=None):
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("parametersWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.session = session
        self.anchor_button = anchor_button
        self.session.session_changed.connect(self._refresh_test_parameters)
        outer_layout = QHBoxLayout(self)
        outer_layout.setContentsMargins(12, 12, 12, 12)
        outer_layout.setSpacing(16)

        left_column = QVBoxLayout()
        left_column.setSpacing(8)

        self.parameter_01_field = ParameterFieldWidget(
            "6e01", "Parameter 01",
            validator=QDoubleValidator(-500.0, 10000.0, 3),)
        self.parameter_02_field = ParameterFieldWidget(
            "6e02", "Parameter 02",
            validator=QDoubleValidator(-25.0, 50.0, 3),)
        self.parameter_03_field = ParameterFieldWidget(
            "6e03", "Parameter 03",
            validator=QIntValidator(0, 18000),)
        self.parameter_04_field = ParameterFieldWidget(
            "6e04", "Parameter 04",
            validator=QIntValidator(0, 18000),)
        self.parameter_05_field = ParameterFieldWidget(
            "6e05", "Parameter 05",
            validator=QDoubleValidator(-1000.0, 1000.0, 3),)
        self.parameter_06_field = ParameterFieldWidget(
            "6e06", "Parameter 06",
            validator=QDoubleValidator(-1000.0, 1000.0, 3),)
        self.parameter_07_field = ParameterFieldWidget(
            "6e07", "Parameter 07",
            validator=QIntValidator(0, 18000),)

        self.left_fields = [
            self.parameter_01_field,
            self.parameter_02_field,
            self.parameter_03_field,
            self.parameter_04_field,
            self.parameter_05_field,
            self.parameter_06_field,
            self.parameter_07_field,]

        for field in self.left_fields:
            left_column.addWidget(field)

        left_column.addStretch()

        right_column = QVBoxLayout()
        right_column.setSpacing(10)

        self.date_time_field = DateTimeParameterFieldWidget("6e08", "Parameter 08")

        self.user_group = ParameterGroupWidget("Parameter Group 01")
        self.username_field = ParameterFieldWidget("6e09", "Username", "", max_length=32,)
        self.user_id_field = ParameterFieldWidget("6e0a", "User ID", "", max_length=32,)
        self.user_group.add_field(self.username_field)
        self.user_group.add_field(self.user_id_field)

        self.device_group = ParameterGroupWidget("Parameter Group 02")
        self.equipment_id_field = ParameterFieldWidget("6e0b", "Equipment ID", "", max_length=16,)
        self.port_num_field = ParameterFieldWidget("6e0c", "Port Number", "", max_length=10,)
        self.device_group.add_field(self.equipment_id_field)
        self.device_group.add_field(self.port_num_field)

        self.right_fields = [
            self.date_time_field,
            self.username_field,
            self.user_id_field,
            self.equipment_id_field,
            self.port_num_field,]

        for field in self._all_fields():
            if isinstance(field, ParameterFieldWidget):
                default_value = TEST_PARAMETER_DEFAULTS.get(field.uuid, "")
                field.value_input.setPlaceholderText(default_value)

        self.save_button = QPushButton("Save Parameters")
        self.save_button.setObjectName("saveParametersButton")
        self.save_button.clicked.connect(self._save_parameters)

        right_column.addWidget(self.date_time_field)
        right_column.addWidget(self.user_group)
        right_column.addWidget(self.device_group)
        right_column.addStretch()
        right_column.addWidget(self.save_button)

        outer_layout.addLayout(left_column, 3)
        outer_layout.addLayout(right_column, 2)

        self.setFixedWidth(560)

        self._load_saved_values()

    def _all_fields(self):
        return self.left_fields + self.right_fields

    def _load_saved_values(self):
        saved = self.session.get_test_parameters()
        for field in self._all_fields():
            if field.uuid in saved:
                field.set_value(saved[field.uuid])

    def _save_parameters(self):
        values = {}
        for field in self._all_fields():
            value = field.value()
            if not value:
                value = TEST_PARAMETER_DEFAULTS.get(field.uuid, "")
            values["6e08"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            values[field.uuid] = value

        self.session.save_parameters(values)

    def _refresh_test_parameters(self):
        values = self.session.get_test_parameters()
        for field in self._all_fields():
            if field.uuid not in values:
                continue
            value = values[field.uuid]
            if isinstance(field, DateTimeParameterFieldWidget):
                field.set_value(value)
            else:
                field.value_input.setPlaceholderText(str(value))

    def toggle(self):
        if self.isVisible():
            self.hide()
            return

        self._load_saved_values()

        anchor_point = self.anchor_button.mapToGlobal(self.anchor_button.rect().bottomRight())
        self.move(anchor_point.x() - self.width(), anchor_point.y())
        self.show()