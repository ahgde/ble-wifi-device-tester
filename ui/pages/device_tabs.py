from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QScrollArea,
)

from ui.pages.configure_page import ConfigurePage
from ui.pages.test_page import TestPage
from ui.pages.graph_page import GraphPage


class PlaceholderPage(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setObjectName("placeholderPage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title_bar = QWidget()
        title_bar.setObjectName("panelTitleBar")
        title_layout = QVBoxLayout(title_bar)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_label = QLabel(title)
        title_label.setObjectName("panelTitleLabel")
        title_layout.addWidget(title_label)
        layout.addWidget(title_bar)

        content = QWidget()
        content.setObjectName("panelContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(16, 24, 16, 24)
        content_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter
        )

        placeholder_label = QLabel("Nothing here yet.")
        placeholder_label.setObjectName("panelStatusLabel")
        placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content_layout.addWidget(placeholder_label)

        layout.addWidget(content, 1)


class DeviceTabs(QWidget):
    device_changed = Signal(str)
    no_devices = Signal()

    def __init__(self, device_page, parent=None):
        super().__init__(parent)

        self.device_page = device_page
        self.device_ids = []
        self._current_device_id = None

        self.configure_stack = QStackedWidget()
        self.test_stack = QStackedWidget()
        self.graph_stack = QStackedWidget()


        self._build_layout()

        self.device_page.device_requested.connect(
            self.show_device
        )

    def _build_layout(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.main_scroll_area = QScrollArea()
        self.main_scroll_area.setObjectName("mainScrollArea")
        self.main_scroll_area.setWidgetResizable(True)
        self.main_scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.main_scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        self.main_content = QWidget()
        self.main_content.setObjectName("panelContent")

        outer_content_layout = QVBoxLayout(self.main_content)
        outer_content_layout.setContentsMargins(0, 0, 0, 0)
        outer_content_layout.setSpacing(8)

        top_row = QWidget()
        top_layout = QHBoxLayout(top_row)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(8)

        left_column = QWidget()
        left_layout = QVBoxLayout(left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        right_column = QWidget()
        right_layout = QVBoxLayout(right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.device_page.setMinimumHeight(360)
        self.configure_stack.setMinimumHeight(360)

        self.test_stack.setMinimumHeight(400)
        self.graph_stack.setMinimumHeight(380)

        left_layout.addWidget(self.device_page, 3)
        left_layout.addWidget(self.configure_stack, 2)

        right_layout.addWidget(self.test_stack, 7)
        right_layout.addWidget(self.graph_stack, 3)

        top_layout.addWidget(left_column, 2)
        top_layout.addWidget(right_column, 3)

        outer_content_layout.addWidget(top_row)

        self.main_scroll_area.setWidget(
            self.main_content
        )

        outer_layout.addWidget(
            self.main_scroll_area
        )

    def add_device(self, session):
        device_id = session.session_id

        if device_id in self.device_ids:
            return

        configure_page = ConfigurePage(session)
        test_page = TestPage(session)
        graph_page = GraphPage(session)

        self.configure_stack.addWidget(configure_page)
        self.test_stack.addWidget(test_page)
        self.graph_stack.addWidget(graph_page)
        self.device_ids.append(device_id)
        if self._current_device_id is None:
            self.show_device(device_id)

    def remove_device(self, device_id):
        if device_id not in self.device_ids:
            return

        index = self.device_ids.index(
            device_id
        )

        was_selected = (
            self._current_device_id == device_id
        )

        configure_page = self.configure_stack.widget(
            index
        )

        test_page = self.test_stack.widget(
            index
        )

        graph_page = self.graph_stack.widget(
            index
        )

        if configure_page is not None:
            self.configure_stack.removeWidget(
                configure_page
            )
            configure_page.deleteLater()

        if test_page is not None:
            self.test_stack.removeWidget(
                test_page
            )
            test_page.deleteLater()

        if graph_page is not None:
            self.graph_stack.removeWidget(
                graph_page
            )
            graph_page.deleteLater()

        self.device_ids.pop(
            index
        )

        if not self.device_ids:
            self._current_device_id = None

            self.device_page.set_selected_device(
                None
            )

            self.no_devices.emit()
            return

        if was_selected:
            new_index = min(
                index,
                len(self.device_ids) - 1,
            )

            self.show_device(
                self.device_ids[new_index]
            )

    def show_device(self, device_id):
        if device_id not in self.device_ids:
            return

        index = self.device_ids.index(
            device_id
        )

        self.configure_stack.setCurrentIndex(
            index
        )

        self.test_stack.setCurrentIndex(
            index
        )

        self.graph_stack.setCurrentIndex(
            index
        )

        self._current_device_id = device_id

        self.device_page.set_selected_device(
            device_id
        )

        self.device_changed.emit(
            device_id
        )

    def get_current_device(self):
        return self._current_device_id

    def get_device_index(self, device_id):
        if device_id not in self.device_ids:
            return -1

        return self.device_ids.index(
            device_id
        )

    def get_configure_page(self, device_id):
        index = self.get_device_index(
            device_id
        )

        if index == -1:
            return None

        return self.configure_stack.widget(
            index
        )

    def get_test_page(self, device_id):
        index = self.get_device_index(
            device_id
        )

        if index == -1:
            return None

        return self.test_stack.widget(
            index
        )

    def get_graph_page(self, device_id):
        index = self.get_device_index(
            device_id
        )

        if index == -1:
            return None

        return self.graph_stack.widget(
            index
        )

    def cleanup(self):
        for index in range(
            self.configure_stack.count()
        ):
            configure_page = self.configure_stack.widget(
                index
            )

            if configure_page is not None:
                configure_page.deleteLater()

        for index in range(
            self.test_stack.count()
        ):
            test_page = self.test_stack.widget(
                index
            )

            if test_page is not None:
                test_page.deleteLater()

        for index in range(
            self.graph_stack.count()
        ):
            graph_page = self.graph_stack.widget(
                index
            )

            if graph_page is not None:
                graph_page.deleteLater()