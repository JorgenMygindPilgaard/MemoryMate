# A log has a unique log-id, (e.g. "metadata_changes"). A log contains a dictionary of operations, each with a unique operation-id. Each operation can contain data (self.data) of any kind. It is up to the program doing the logging to be able tu write and understand the data.
from PyQt6.QtCore import QMutex,QMutexLocker
from services.log_services.json_log_file import JsonLogFile
from services.log_services.memory_log import MemoryLog

class Log():
    get_instance_mutex = QMutex()
    getInstance_active = False  # To be able to give error when instantiated directly, outside getInstance
    instance_index = {}

    def __init__(self, id, log_file_path=None, description=None):
        super().__init__()

        # Check that instantiation is called from getInstance-method
        if not Log.getInstance_active:
            raise Exception('Please use getInstance method')

        # Set data for log
        Log.instance_index[id] = self
        self.id = id
        self.log_file_path = log_file_path
        self._description = description
        if self.log_file_path is not None:
            self.log_manager = JsonLogFile.getInstance(self.log_file_path)
        else:
            self.log_manager = MemoryLog()

    @property
    def description(self):
        return self._description

    @staticmethod
    def getInstance(log_id, log_file_path=None, description=None):
        with QMutexLocker(Log.get_instance_mutex):
            log = Log.instance_index.get(log_id)
            if log is None:
                Log.getInstance_active = True
                try:
                    log = Log(log_id, log_file_path, description)
                finally:
                    Log.getInstance_active = False
            elif description is not None and description != log.description:
                raise ValueError(
                    f"Log {log_id!r} already has description {log.description!r}; "
                    f"cannot change it to {description!r}"
                )
            return log

    def createOperation(self,type=None,data=None):
        return self.log_manager.createOperation(type,data)

    def getOperation(self,operation_id):
        return self.log_manager.getOperation(operation_id)

    def getLatestOperation(self):
        return self.log_manager.getLatestOperation()

    def getOperations(self):
        return self.log_manager.getOperations()

    def deleteOperation(self, operation_id):
        self.log_manager.deleteOperation(operation_id)


