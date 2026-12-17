from services.file_services.file_rename import FileRenamer
from services.log_services.log import Log
from services.metadata_services.metadata import FileMetadata
from services.queue_services.queue import Queue

class LogRollback():
    def __init__(self,log_id):
        self.log_id = log_id
        self.log = Log.getInstance(log_id)

    def rollbackOperation(self,operation_id):
        # Rolls back all operations performed after the operation with id=operation_id, and the operation itself
        self.__pauseQueue()
        affected_files = self.__deleteOperationFromQueue(operation_id)
        for file_name in affected_files:
            FileMetadata.getInstance(file_name).updateLogicalTagValuesAfterQueueRollBack()
        operation = self.log.getOperation(operation_id)
        if operation is None:
            return
        operation_info = operation.getInfo()
        operation_type = operation_info.get("type")
        operation_status = operation_info.get("status")
        if operation_status == "rolled_back":
            return
        if operation_type in ("log_paste_metadata",
                              "log_patch_metadata",
                              "log_delete_metadata",
                              "log_paste_geo_location_from_garmin",
                              "log_patch_geo_location_from_garmin",
                              "log_paste_original_filename_from_filename",
                              "log_patch_original_filename_from_filename",
                              "log_paste_by_filename",
                              "log_patch_by_filename",
                              "log_set_metadata"):
            self.__undoMetadataChanges(operation_info)
        elif operation_type == "log_standardize_filenames":
            self.__undoRenameFiles(operation_info)
        operation.mergeInfo({'status':'rolled_back'})
        self.__resumeQueue()

    def redoOperation(self,operation_id):
        # Rolls back all operations performed after the operation with id=operation_id, and the operation itself
        operation = self.log.getOperation(operation_id)
        if operation is None:
            return
        operation_info = operation.getInfo()
        operation_type = operation_info.get("type")
        operation_status = operation_info.get("status")
        if operation_status != "rolled_back":
            return
        if operation_type in ("log_paste_metadata",
                              "log_patch_metadata",
                              "log_delete_metadata",
                              "log_paste_geo_location_from_garmin",
                              "log_patch_geo_location_from_garmin",
                              "log_paste_original_filename_from_filename",
                              "log_patch_original_filename_from_filename",
                              "log_paste_by_filename",
                              "log_patch_by_filename",
                              "log_set_metadata"):
            self.__redoMetadataChanges(operation_info)
        elif operation_type == "log_standardize_filenames":
            self.__redoRenameFiles(operation_info)
        operation.mergeInfo({'status':'done'})

    def __pauseQueue(self):
        try:
            metadata_write_queue = Queue.getInstance('metadata.write')
            self.queue_was_paused = metadata_write_queue.isPaused()  # Check if queue is already paused
            if not self.queue_was_paused:
                metadata_write_queue.pause()  # Make sure not to collide with update of metadata
        except Exception as e:
            return
    def __resumeQueue(self):
        metadata_write_queue = Queue.getInstance('metadata.write')
        if not self.queue_was_paused:   # Resume queue, if it was running before
            metadata_write_queue.resume()

    def __deleteOperationFromQueue(self,operation_id):
        metadata_write_queue = Queue.getInstance('metadata.write')
        deleted_entries = metadata_write_queue.deleteEntries({'operation_id': operation_id})
        file_list = list(dict.fromkeys(entry['file'] for entry in deleted_entries if 'file' in entry))
        return file_list


    def __undoMetadataChanges(self, operation_info):
        operation_data = operation_info.get("data")
        if operation_data is None:
            return
        changes = operation_data.get("changes")
        if changes is not None:
            for file_name,logical_tag_changes in changes.items():
                restore_values = {
                    logical_tag: change["old_value"]
                    for logical_tag, change in logical_tag_changes.items()
                    if "old_value" in change
                }
                if restore_values:
                    file_metadata = FileMetadata.getInstance(file_name)
                    if file_metadata is not None:
                        file_metadata.setLogicalTagValues(restore_values)

    def __undoRenameFiles(self, operation_info):
        files = operation_info.get("data", {}).get("files")
        if files is not None:
            files_for_rename = []
            for file in reversed(files):
                old_file_name = file.get("old_name")
                new_file_name = file.get("new_name")
                if old_file_name is not None and new_file_name is not None:
                    files_for_rename.append({'old_name': new_file_name,'new_name':old_file_name})
            if files_for_rename != []:
                FileRenamer(files_for_rename).start()

    def __redoMetadataChanges(self, operation_info):
        operation_data = operation_info.get("data")
        if operation_data is None:
            return
        changes = operation_data.get("changes")
        if changes is not None:
            for file_name,logical_tag_changes in changes.items():
                restore_values = {
                    logical_tag: change["new_value"]
                    for logical_tag, change in logical_tag_changes.items()
                    if "new_value" in change
                }
                if restore_values:
                    file_metadata = FileMetadata.getInstance(file_name)
                    if file_metadata is not None:
                        file_metadata.setLogicalTagValues(restore_values)


    def __redoRenameFiles(self, operation_info):
        files = operation_info.get("data", {}).get("files")
        if files is not None:
            files_for_rename = []
            for file in files:
                old_file_name = file.get("old_name")
                new_file_name = file.get("new_name")
                if old_file_name is not None and new_file_name is not None:
                    files_for_rename.append({'old_name':old_file_name ,'new_name':new_file_name})
            if files_for_rename != []:
                FileRenamer(files_for_rename).start()















