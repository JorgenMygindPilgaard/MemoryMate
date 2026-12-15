from view.windows.file_panel import FilePanel

def onMetadataChanged(file_name,old_logical_tags,new_logical_tags):
    if file_name == FilePanel.file_name:
        FilePanel.getInstance(file_name)   #Triggers update of Filepanel