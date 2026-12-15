import logging

from PySide6.QtCore import QObject, Signal

class QtLogEmitter(QObject):
    record_received = Signal(object)

class QtLogHandler(logging.Handler):
    def __init__(self, emitter):
        super().__init__()
        self.emitter = emitter

    def emit(self, record):
        try:
            self.emitter.record_received.emit(record)
        except Exception:
            self.handleError(record)

def setup_logger():
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
        handler.close()
    emitter = QtLogEmitter()
    handler = QtLogHandler(emitter)
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s >>  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"))
    root_logger.addHandler(handler)
    logging.captureWarnings(True)
    return emitter
