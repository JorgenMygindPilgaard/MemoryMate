from view.ui_components.file_preview import FilePreview
from view.windows.file_panel import FilePanel

def onMetadataChanged(file_name,old_logical_tags,new_logical_tags):
    if old_logical_tags.get('rotation') != new_logical_tags.get('rotation'):
        file_preview = FilePreview.instance_index.get(file_name)  # Get existing preview, if exist
        if file_preview:
            file_preview.updatePixmap()
    if file_name == FilePanel.file_name:
        FilePanel.getInstance(file_name)   #Triggers update of Filepanel