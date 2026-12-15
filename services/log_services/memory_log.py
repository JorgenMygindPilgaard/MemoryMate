# A log has a unique log-id, (e.g. "metadata_changes"). A log contains a dictionary of operations, each with a unique operation-id. Each operation can contain data (self.data) of any kind. It is up to the program doing the logging to be able tu write and understand the data.
import copy
import datetime
from services.utility_services.deep_update_dictionary import deepUpdateDictionary
from PyQt6.QtCore import QRecursiveMutex, QMutexLocker, QMutex, QObject, pyqtSignal

class MemoryLog(QObject):
    operations_changed = pyqtSignal()
    get_instance_mutex = QMutex()
    getInstance_active = False  # To be able to give error when instantiated directly, outside getInstance
    instance_index = {}

    class _Operation():
        def __init__(self,log,type=None,data=None,operation_id=None,date_time=None):
            self.log = log
            self.type = type
            self.data = copy.deepcopy(data)
            self.date_time = date_time or datetime.datetime.now(datetime.timezone.utc)

            with QMutexLocker(log.data_mutex):
                if operation_id is None:
                    self.id = log.next_operation_id
                    log.next_operation_id += 1
                else:
                    self.id = int(operation_id)
                    log.next_operation_id = max(log.next_operation_id, self.id + 1)
                log.operations[self.id] = self

        def __prepareMergeRecord(self,record:dict):
            with QMutexLocker(self.log.data_mutex):  # Exclusive access to file
                record = copy.deepcopy(record)
                record["id"] = self.id
                record.pop('date_time',None)                 # Never update date/time
                record = {"id": record.pop("id"), **record}  # id as first entry
            return record

        def _updateInfoInMemory(self,record:dict):
            with QMutexLocker(self.log.data_mutex):
                if record.get("type") is not None:
                    self.type = record["type"]
                if record.get("data") is not None:
                    deepUpdateDictionary(self.data, record["data"])

        def mergeInfo(self,record:dict):
            with QMutexLocker(self.log.data_mutex):  # Exclusive access to file
                record = self.__prepareMergeRecord(record)
                self._updateInfoInMemory(record)
            self.log.operations_changed.emit()

        def getInfo(self):
            with QMutexLocker(self.log.data_mutex):
                record = {
                    'id': self.id,
                    'date_time': self.date_time,
                    'type': self.type,
                    'data': self.data
                }
                return record

    def __init__(self):
        super().__init__()

        # Check that instantiation is called from getInstance-method
        self.data_mutex = QRecursiveMutex()  # A Mutex preventing access to instance-data from multiple threads at once
        self.operations = {}
        self.latest_operation = None
        self.next_operation_id = 1

    def createOperation(self, type=None, data=None):
        operation = self._Operation(self, type, data)
        with QMutexLocker(self.data_mutex):
            self.latest_operation = operation
            record = {
                'id': operation.id,
                'date_time': operation.date_time.isoformat(),
                'type': operation.type,
                'data': operation.data,
            }
            self.operations[operation.id] = operation
        self.operations_changed.emit()
        return operation

    def getOperation(self,operation_id):
        with QMutexLocker(self.data_mutex):
            return self.operations.get(operation_id,None)

    def getLatestOperation(self):
        with QMutexLocker(self.data_mutex):
            return self.latest_operation

    def getOperations(self):
        with QMutexLocker(self.data_mutex):
            return dict(self.operations)   # dict takes a snapshot of the entries currently in self.operations. This prevents crash if outside program reads while self.operations is appended.

    def deleteOperation(self, operation_id):
        with QMutexLocker(self.data_mutex):
            removed_operation = self.operations.pop(operation_id,None)
        if removed_operation is not None:
            self.operations_changed.emit()
