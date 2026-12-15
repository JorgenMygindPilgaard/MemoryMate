
# #--> Diagnose af ImportError: Module use of python313.dll conflicts with this version of Python.
#
# import importlib.util
# import os
# import sys
#
# print("=== Python diagnostic ===", flush=True)
# print("sys.executable:", sys.executable, flush=True)
# print("sys.version:", sys.version, flush=True)
# print("sys.path:", flush=True)
# for entry in sys.path:
#     print("  ", repr(entry), flush=True)
# print("PYTHONHOME:", repr(os.environ.get("PYTHONHOME")), flush=True)
# print("PYTHONPATH:", repr(os.environ.get("PYTHONPATH")), flush=True)
#
# spec = importlib.util.find_spec("unicodedata")
# print("unicodedata spec.origin:", repr(spec.origin if spec else None), flush=True)
# # <--





import os
# os.environ["QT_DEBUG_PLUGINS"] = "1"
# os.environ["QT_FATAL_WARNINGS"] = "1"
import sys
import qdarkstyle
from configuration.paths import Paths
from PyQt6.QtWidgets import QDialog, QApplication
from controller.events.connections import initializeConnections
from configuration.settings import Settings
from view.ui_components.file_preview import FilePreview
from services.integration_services.lightroom_integration import processLightroomQueue
from services.metadata_services.metadata import FileMetadata
from services.queue_services.queue import Queue
from services.stack_services.stack import Stack
from view.windows.initial_settings_window import InitialSettingsWindow
from view.windows.main_window import MainWindow
from services.utility_services.parameter_manager import ParameterManager
from services.release_services.release_check_worker import ReleaseChecker
from services.log_services.log import Log
from configuration.language  import Texts

# Prepare application
app = QApplication(sys.argv)

# Check if language is set, if not, show the selection dialog
if Settings.get('language') is None:
    dialog = InitialSettingsWindow()
    if dialog.exec() == QDialog.DialogCode.Rejected:  # If user closes the dialog, exit app
        sys.exit()

# Set app UI-mode
if Settings.get('ui_mode') == 'LIGHT':
    app.setStyle("Fusion")
elif Settings.get('ui_mode') == 'DARK':
    app.setStyleSheet(qdarkstyle.load_stylesheet())
else:
    app.setStyle("Fusion")

# Set up connections (events to event-handlers)
initializeConnections()

# Prepare logfile for metadata-updates
Log.getInstance('metadata_operations_log',Paths.get('metadata_operations_log'),Texts.get('metadata_operations_log_description'))

# Prepare queues and stacks
Stack.getInstance('metadata.read',FileMetadata,'processReadStackEntry').start()
Stack.getInstance('preview.read',FilePreview,'processReadStackEntry').start()
metadata_write_queue = Queue.getInstance('metadata.write',FileMetadata,'processWriteQueueEntry',Paths.get('queue'))  # Queue will be started by main-window, if not paused

# Stack all files in write-queue for reading. (This will increase performance by avoiding reading and waiting one by one)
metadata_write_queue_files = list(dict.fromkeys(entry["file"] for entry in metadata_write_queue.entries()))
metadata_read_stack = Stack.getInstance('metadata.read')

reversed_metadata_write_queue_files = reversed(metadata_write_queue_files)
for file_name in reversed_metadata_write_queue_files:
    file_exist = os.path.isfile(file_name)
    if file_exist:
        metadata_read_stack.push(file_name)

ui_status = ParameterManager.getInstance(Paths.get('ui_status'))
if ui_status.getParameter('is_paused'):
    metadata_write_queue.pause()
metadata_write_queue.start()

# Rename files in Lightroom if anything in queue
if Settings.get('lr_integration_active') is True:
    processLightroomQueue(Settings.get('lr_db_path'), Paths.get('lr_queue'), True)


window = MainWindow()
window.show()

release_checker = ReleaseChecker(Settings.get('version'))
release_checker.release_available.connect(window.showNewReleaseAvailable)
app.aboutToQuit.connect(lambda: release_checker.wait(6000))
release_checker.start()

# # Start Garmin-connect synchronization
# if Settings.get("garmin_integration_active"):
#     GarminIntegration.getInstance().start()


app.exec()