# A log has a unique log-id, (e.g. "metadata_changes"). A log contains a dictionary of operations, each with a unique operation-id. Each operation can contain data (self.data) of any kind. It is up to the program doing the logging to be able tu write and understand the data.
import copy
import datetime
import json
import os
import tempfile
from services.utility_services.deep_update_dictionary import deepUpdateDictionary
from PyQt6.QtCore import QRecursiveMutex, QMutexLocker, QMutex, QObject, pyqtSignal

class JsonLogFile(QObject):
    operations_changed = pyqtSignal()
    get_instance_mutex = QMutex()
    getInstance_active = False  # To be able to give error when instantiated directly, outside getInstance
    instance_index = {}

    class _Operation():
        def __init__(self,log,type=None,data=None,operation_id=None,date_time=None,status=''):
            self.log = log
            self.type = type
            self.data = copy.deepcopy(data)
            self.date_time = date_time or datetime.datetime.now(datetime.timezone.utc)
            self.status = status    # '': normal status for performed operation, 'deleted': Temp status written to file for operation deleted in memory, 'rolled_back': Status when rolled back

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
                if "status" in record:
                    self.status = record["status"]

        def __writeRecordToLogFile(self,record):
            # Write record-change to log-file
            with QMutexLocker(self.log.data_mutex):
                with open(self.log.log_file_path, 'a') as file:
                    file.write(json.dumps(record) + '\n')

        def mergeInfo(self,record:dict):
            with QMutexLocker(self.log.data_mutex):  # Exclusive access to file
                record = self.__prepareMergeRecord(record)
                self._updateInfoInMemory(record)
                self.__writeRecordToLogFile(record)
            self.log.operations_changed.emit()

        def getInfo(self):
            with QMutexLocker(self.log.data_mutex):
                record = {
                    'id': self.id,
                    'date_time': self.date_time,
                    'type': self.type,
                    'data': self.data,
                    'status': self.status
                }
                return record

    def __init__(self,log_file_path):
        super().__init__()

        # Check that instantiation is called from getInstance-method
        if not JsonLogFile.getInstance_active:
            raise Exception('Please use getInstance method')

        # Statuses to ensure correct multithread-access to data
        JsonLogFile.instance_index[log_file_path] = self
        self.log_file_path = log_file_path
        self.data_mutex = QRecursiveMutex()  # A Mutex preventing access to instance-data from multiple threads at once
        self.operations = {}
        self.latest_operation = None
        self.next_operation_id = 1

        with QMutexLocker(self.data_mutex):   # Exclusive access to file
            if not os.path.isfile(log_file_path):
                with open(log_file_path, 'w'):
                    pass
            else:
                with open(log_file_path, 'r') as file:
                    for line in file:
                        record = json.loads(line)
                        operation = self.operations.get(record.get('id'))
                        if operation is None:    # First line for operation not yet read
                            if isinstance(record, dict) and {'id', 'date_time', 'type', 'data'}.issubset(record):
                                operation = self._Operation(
                                    log=self,
                                    type=record.get('type'),
                                    data=record.get('data'),
                                    operation_id=record.get('id'),
                                    date_time=datetime.datetime.fromisoformat(record.get('date_time')),
                                    status=record.get('status', ''),
                                )
                            else:
                                operation = self._Operation(self, data=record)
                            self.latest_operation = operation
                            self.operations[operation.id] = operation
                        else:
                            if record.get('status')=='deleted':
                                self.__deleteOperationInMemory(record.get('id'))
                            else:
                                operation._updateInfoInMemory(record)    # Merge additional data into operation
                self.__deleteOldOperations()
                self.__rewriteLogFile()

    @staticmethod
    def getInstance(log_file_path):
        with QMutexLocker(JsonLogFile.get_instance_mutex):
            log = JsonLogFile.instance_index.get(log_file_path)
            if log is None:
                JsonLogFile.getInstance_active = True
                log = JsonLogFile(log_file_path)
                JsonLogFile.getInstance_active = False
            return log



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
            with open(self.log_file_path, 'a') as file:
                file.write(json.dumps(record) + '\n')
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
        removed_operation = None
        with QMutexLocker(self.data_mutex):
            removed_operation = self.__deleteOperationInMemory(operation_id)
            if removed_operation is not None:
                record = {
                    'id': operation_id,
                    'status': 'deleted'
                }
                with open(self.log_file_path, 'a') as file:
                    file.write(json.dumps(record) + '\n')
        if removed_operation is not None:
            self.operations_changed.emit()

    def __deleteOperationInMemory(self, operation_id):
        with QMutexLocker(self.data_mutex):
            removed_operation = self.operations.pop(operation_id,None)
            return removed_operation

    def __deleteOldOperations(self,max_days_age=10):
        with QMutexLocker(self.data_mutex):
            cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=max_days_age)
            for operation_id, operation in list(self.operations.items()):
                operation_date_time = operation.date_time
                if operation_date_time.tzinfo is None:
                    operation_date_time = operation_date_time.replace(tzinfo=datetime.timezone.utc)
                if operation_date_time < cutoff:
                    del self.operations[operation_id]
            if self.latest_operation is not None and self.latest_operation.id not in self.operations:
                self.latest_operation = max(self.operations.values(), key=lambda operation: operation.id, default=None)

    def __rewriteLogFile(self):
        with QMutexLocker(self.data_mutex):
            temporary_path = None
            try:
                directory = os.path.dirname(os.path.abspath(self.log_file_path))
                with tempfile.NamedTemporaryFile(
                        mode='w', encoding='utf-8', dir=directory, delete=False) as file:
                    temporary_path = file.name
                    for operation in sorted(self.operations.values(), key=lambda item: item.id):
                        record = {
                            'id': operation.id,
                            'date_time': operation.date_time.isoformat(),
                            'type': operation.type,
                            'data': operation.data,
                            'status': operation.status,
                        }
                        file.write(json.dumps(record) + '\n')

                os.replace(temporary_path, self.log_file_path)
                temporary_path = None
            finally:
                if temporary_path is not None and os.path.exists(temporary_path):
                    os.unlink(temporary_path)




















# # A log has a unique log-id, (e.g. "metadata_changes"). A log contains a dictionary of operations, each with a unique operation-id. Each operation can contain data (self.data) of any kind. It is up to the program doing the logging to be able tu write and understand the data.
# from PyQt6.QtCore import QMutex,QRecursiveMutex,QMutexLocker
#
#
# class JsonLogFile():
#     get_instance_mutex = QMutex()
#     getInstance_active = False  # To be able to give error when instantiated directly, outside getInstance
#     instance_index = {}
#
#
#     class _Operation():
#         def __init__(self,log):
#             self.log = log
#             self.id = log.next_operation_id
#             log.operations[log.next_operation_id] = self
#             log.next_operation_id += 1
#             self.description = None
#             self.data = None
#
#         def setDescription(self,description):
#             with QMutexLocker(self.log.data_mutex):
#                 self.description = description
#
#         def getDescription(self):
#             with QMutexLocker(self.log.data_mutex):
#                 return self.description
#
#         def setData(self,data):
#             with QMutexLocker(self.log.data_mutex):
#                 self.data = data
#
#         def getData(self):
#             with QMutexLocker(self.log.data_mutex):
#                 return self.data
#
#         def getId(self):
#             with QMutexLocker(self.log.data_mutex):
#                 return self.id
#
#
#     def __init__(self, log_id=""):
#         super().__init__()
#
#         # Check that instantiation is called from getInstance-method
#         if not Log.getInstance_active:
#             raise Exception('Please use getInstance method')
#
#         # Set data for log
#         Log.instance_index[log_id] = self
#
#         # Statuses to ensure correct multithread-access to data
#         self.data_mutex = QRecursiveMutex()  # A Mutex preventing access to instance-data from multiple threads at once
#         self.operations = {}
#         self.latest_operation = None
#         self.next_operation_id = 1
#
#     @staticmethod
#     def getInstance(log_id):
#         with QMutexLocker(Log.get_instance_mutex):
#             log = Log.instance_index.get(log_id)
#             if log is None:
#                 Log.getInstance_active = True
#                 log = Log(log_id)
#                 Log.getInstance_active = False
#             return log
#
#     def createOperation(self,description=None,data=None):
#         with QMutexLocker(self.data_mutex):
#             operation = self._Operation(self)
#             operation.setDescription(description)
#             operation.setData(data)
#             self.latest_operation = operation
#             return operation
#
#     def getOperation(self,operation_id):
#         with QMutexLocker(self.data_mutex):
#             return self.operations.get(operation_id,None)
#
#     def getLatestOperation(self):
#         with QMutexLocker(self.data_mutex):
#             return self.latest_operation
#
#     def getOperations(self):
#         with QMutexLocker(self.data_mutex):
#             return self.operations
#
#
#
