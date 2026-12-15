from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

import pyqtgraph as pg


class GraphPage(QWidget):
    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setObjectName("graphPage")

        self.session = session
        self.val_01_values = []
        self.val_02_values = []
        self.test_running = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        title = QWidget()
        title.setObjectName("panelTitleBar")

        title_layout = QHBoxLayout(title)
        title_layout.setContentsMargins(12, 8, 12, 8)
        title_layout.setSpacing(8)

        title_label = QLabel("Graph")
        title_label.setObjectName("panelTitleLabel")

        title_layout.addWidget(title_label)
        title_layout.addStretch()

        layout.addWidget(title)

        content = QWidget()
        content.setObjectName("panelContent")

        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 12, 12, 12)
        content_layout.setSpacing(8)

        self.graph_widget = pg.PlotWidget()
        self.graph_widget.setObjectName("valueGraph")
        self.graph_widget.setBackground("#163C41")

        self.graph_widget.setLabel("left", "Val 01")
        self.graph_widget.setLabel("bottom", "Val 02")

        self.graph_widget.showGrid(x=True, y=True, alpha=0.25)
        self.graph_widget.setMouseEnabled(x=True, y=True)
        self.graph_widget.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)

        for axis_name in ("left", "bottom"):
            axis = self.graph_widget.getAxis(axis_name)
            axis.setPen("#DFF9FB")
            axis.setTextPen("#DFF9FB")

        self.graph_curve = self.graph_widget.plot(pen=pg.mkPen("#46C4D2", width=2))

        content_layout.addWidget(self.graph_widget)
        layout.addWidget(content, 1)

        self.session.test_data_updated.connect(self._on_test_data_updated)
        self.session.test_started.connect(self._on_test_started)
        self.session.test_aborted.connect(self._on_test_aborted)

    def _on_test_started(self):
        self.clear_graph()
        self.test_running = True

    def _on_test_aborted(self):
        self.test_running = False

    def _on_test_data_updated(self, data):
        if not self.test_running:
            return

        value_01 = data.get("val_04")
        value_02 = data.get("val_14")

        if value_01 in (None, "") or value_02 in (None, ""):
            return

        try:
            value_01 = float(value_01)
            value_02 = float(value_02)
        except (TypeError, ValueError):
            return

        self.val_01_values.append(value_01)
        self.val_02_values.append(value_02)

        self.graph_curve.setData(self.val_02_values, self.val_01_values)

        if len(self.val_02_values) > 1:
            self.graph_widget.setXRange(self.val_02_values[0], self.val_02_values[-1])

    def clear_graph(self):
        self.val_01_values.clear()
        self.val_02_values.clear()
        self.graph_curve.setData([], [])
        self.graph_widget.enableAutoRange(axis=pg.ViewBox.XYAxes, enable=True)
        self.graph_curve.clear()
