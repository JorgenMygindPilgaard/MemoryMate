from PyQt6.QtCore import QObject, pyqtSignal

class LogViewerOpenedEmitter(QObject):
    instance = None
    opened_signal = pyqtSignal(str)  #  log_id

    def __init__(self):
        super().__init__()
        LogViewerOpenedEmitter.instance = self

    @staticmethod
    def getInstance():
        if LogViewerOpenedEmitter.instance is None:
            LogViewerOpenedEmitter.instance = LogViewerOpenedEmitter()
        return LogViewerOpenedEmitter.instance

    def emit(self,log_id):
        self.opened_signal.emit(log_id)