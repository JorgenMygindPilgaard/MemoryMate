from PyQt6.QtCore import QObject, pyqtSignal

class LogUndoEmitter(QObject):
    instance = None
    undo_signal = pyqtSignal(str,int)  #  log_id,operation_id

    def __init__(self):
        super().__init__()
        LogUndoEmitter.instance = self

    @staticmethod
    def getInstance():
        if LogUndoEmitter.instance is None:
            LogUndoEmitter.instance = LogUndoEmitter()
        return LogUndoEmitter.instance

    def emit(self,log_id,operation_id):
        self.undo_signal.emit(log_id,operation_id)
        
class LogRedoEmitter(QObject):
    instance = None
    redo_signal = pyqtSignal(str,int)  #  log_id,operation_id

    def __init__(self):
        super().__init__()
        LogRedoEmitter.instance = self

    @staticmethod
    def getInstance():
        if LogRedoEmitter.instance is None:
            LogRedoEmitter.instance = LogRedoEmitter()
        return LogRedoEmitter.instance

    def emit(self,log_id,operation_id):
        self.redo_signal.emit(log_id,operation_id)