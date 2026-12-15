from configuration.settings import Settings
from configuration.paths import Paths
from controller.events.emitters.file_metadata_pasted_emitter import FileMetadataPastedEmitter
from services.integration_services import lightroom_integration
from services.log_services.log import Log
from view.ui_components.file_preview import FilePreview
from services.file_services.file_split_name import splitFileName
from services.queue_services.queue import Queue
from services.metadata_services.metadata import FileMetadata
from view.windows.file_panel import FilePanel

def onFileRenameDone(files,operation_id=None):
# Update filenames in Lightroom Classic Catalog
    if Settings.get('lr_integration_active'):
        lightroom_integration.appendLightroomQueue(Paths.get('lr_queue'), files)
        lightroom_integration.processLightroomQueue(Settings.get('lr_db_path'), Paths.get('lr_queue'))

# Update file-names in queue
    queue_changes = []
    for file in files:
        queue_changes.append({'find': {'file': file.get('old_name')},'change': {'file': file.get('new_name')}})
    Queue.getInstance('metadata.write').changeQueue(queue_changes)

# Update filename in preview-instance
    for file in files:
        file_preview = FilePreview.instance_index.get(file.get('old_name'))
        if file_preview is not None:
            file_preview.updateFilename(file.get('new_name'))

# Update filename in metadata-instance
    for file in files:
        file_metadata = FileMetadata.instance_index.get(file.get('old_name'))
        if file_metadata is not None:
            file_metadata.updateFilename(file.get('new_name'))

# Update filename in file-panel
    renamed_file = next((item for item in files if item["old_name"] == FilePanel.file_name), None)
    if renamed_file is not None:
        FilePanel.updateFilename(renamed_file.get('new_name'))

# Update Log-entry with renamed files
    if operation_id is not None:
        operation = Log.getInstance('metadata_operations_log').getOperation(operation_id=operation_id)
        if operation is not None:
            operation.mergeInfo({"data":{"files":files}})


