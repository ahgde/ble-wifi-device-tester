import asyncio
import sys

from qasync import QEventLoop
from PySide6.QtWidgets import QApplication

from app_paths import APP_NAME, resource_path
from ui.main_window import MainWindow

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    stylesheet_path = resource_path("ui", "app.qss")
    app.setStyleSheet(stylesheet_path.read_text(encoding="utf-8"))
    loop = QEventLoop(app)
    asyncio.set_event_loop(loop)

    window = MainWindow()
    window.show()
    with loop:
        loop.run_forever()
