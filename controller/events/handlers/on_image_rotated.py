from view.ui_components.file_preview import FilePreview
from view.windows.file_panel import FilePanel

# This event is triggered by the click of rotation-icons in file-panel
def onImageRotated(file_name):
    if file_name == FilePanel.file_name:
        FilePanel.saveMetadata()
