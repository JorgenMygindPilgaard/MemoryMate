from view.windows.file_panel import FilePanel

def onLogViewerOpened(log_id):
    if log_id == 'metadata_operations_log':
        FilePanel.saveMetadata()  # Saves metadata for file currently in file-panel (if any)
