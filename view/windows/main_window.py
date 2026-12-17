import os

from configuration.language import Texts
from configuration.paths import Paths

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QComboBox, QHBoxLayout, QPushButton, QMainWindow, QWidget, \
    QApplication, QMessageBox

from configuration.settings import Settings
from services.integration_services.garmin_integration import GarminIntegration
from services.release_services.release_installer import releaseInstaller
from view.ui_components.file_preview import FilePreview
from services.metadata_services.exiftool_wrapper import ExifTool
from services.metadata_services.metadata import FileMetadata
from services.queue_services.queue import Queue
from view.ui_components.file_metadata_update_queue_status import QueueStatusMonitor
from view.ui_components.garmin_integration_status import GarminIntegrationStatusMonitor
from view.ui_components.help_icon import HelpIcon
from view.ui_components.log_icon import LogIcon
from view.windows.file_list import FileList
from view.windows.file_panel import FilePanel
from view.ui_components.settings_wheel import SettingsWheeel
from services.utility_services.parameter_manager import ParameterManager
from controller.events.handlers.on_current_file_changed import StackCoordinator


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        # Get UI-status from last run from UI-status file
        self.ui_status = ParameterManager.getInstance(Paths.get('ui_status'))

        # Window title
        self.setWindowTitle("Memory Mate " + Settings.get('version'))
        self.setWindowIcon(QIcon(os.path.join(Paths.get('resources'), 'memory_mate.ico')))

        # Get metadata write queue instance (prepared in memory_mate.py)
        self.metadata_write_queue = Queue.getInstance('metadata.write', FileMetadata, 'processWriteQueueEntry',
                                                      Paths.get('queue'))  # Instanciate Queue for updating metadata

        # Status of file-processing (Top line of main-window)
        self.metadata_write_queue_status_monitor = QueueStatusMonitor(self.metadata_write_queue)  # This is a QHBoxLayout

        # Status of garmin integration
        # Start Garmin-connect synchronization
        self.garmin_integration_status_monitor = GarminIntegrationStatusMonitor.getInstance()   # This is a QHBoxLayout
        if Settings.get("garmin_integration_active"):
            GarminIntegration.getInstance().start()


        # Read current file or default image into file-panel
        current_file = self.ui_status.getParameter('current_file')
        show_sample_photo = False

        file_exist = False
        if not current_file:
            show_sample_photo = True
        else:
            if isinstance(current_file, str):
                file_exist = os.path.isfile(current_file)

        if not file_exist:
            show_sample_photo = True

        if show_sample_photo:
            current_file = os.path.join(Paths.get('resources'),
                                        "Memory Mate Sample Photo.jpg")  # Show sample-photo at first launch
            file_metadata = FileMetadata.getInstance(current_file)
            FileMetadata.getInstance(current_file).readLogicalTagValues()
            FilePreview.getInstance(current_file).readImage()
        else:
            file_metadata = FileMetadata.getInstance(current_file)
            FileMetadata.getInstance(current_file).readLogicalTagValues()
            FilePreview.getInstance(current_file).readImage()
            StackCoordinator.getInstance().doStacking(current_file)

        # CurrentFileChangedEmitter.getInstance().emit(current_file)
        # FileMetadata.getInstance(current_file).readLogicalTagValues()
        # FilePreview.getInstance(current_file).readImage()
        # Stack.getInstance('metadata.read',FileMetadata,'processReadStackEntry').push(current_file)    # Triggers other files in folder to be read

        # -------------------------------------------------------------------------------------------------------------
        # Chose settings at first launch
        # -------------------------------------------------------------------------------------------------------------
        # File (Right part of MainWindow)
        self.file_panel = FilePanel.getInstance(current_file)

        # # Get metadata write queue instance (prepared in memory_mate.py)
        # self.metadata_write_queue = Queue.getInstance('metadata.write', FileMetadata, 'processWriteQueueEntry',
        #                                               Paths.get('queue'))  # Instanciate Queue for updating metadata
        #
        # # Status of file-processing (Top line of main-window)
        # self.metadata_write_queue_status_monitor = QueueStatusMonitor(self.metadata_write_queue)  # This is a QHBoxLayout
        #
        # # Status of garmin integration
        # # Start Garmin-connect synchronization
        # self.garmin_integration_status_monitor = GarminIntegrationStatusMonitor.getInstance()   # This is a QHBoxLayout
        # if Settings.get("garmin_integration_active"):
        #     GarminIntegration.getInstance().start()

        # Log-icon layout in top line of main window
        self.log_icon_layout = QHBoxLayout()
        self.log_icon = LogIcon(self)
        self.log_icon_layout.addWidget(self.log_icon)
        self.log_icon_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)

        # Clickable settings-wheel in top line of main window
        self.settings_wheel_layout = QHBoxLayout()
        self.settings_wheel = SettingsWheeel(self)
        self.settings_wheel_layout.addWidget(self.settings_wheel)
        self.settings_wheel_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        # Help icon in top line of main window
        self.help_icon_layout = QHBoxLayout()
        self.help_icon = HelpIcon(self)
        self.help_icon_layout.addWidget(self.help_icon)
        self.help_icon_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        # File list (Left part of MainWindow)
        self.file_list = FileList(dir_path='')
        self.file_list.setOpenFolders(self.ui_status.getParameter('open_folders'))
        self.file_list.setSelectedItems(self.ui_status.getParameter('selected_items'))
        self.file_list.setCurrentItem(self.ui_status.getParameter('current_file'))
        self.file_list.setLogicalTagCheckboxStatuses(self.ui_status.getParameter('logical_tag_checkbox_statuses'))
        self.file_list.setVerticalScrollPosition(self.ui_status.getParameter('vertical_scroll_position'))

        # Main-widget (Central widget of MainWindow)
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        # -------------------------------------------------------------------------------------------------------------
        # Place Widgets in laqyout
        # -------------------------------------------------------------------------------------------------------------
        main_layout = QVBoxLayout()
        controll_line_layout = QHBoxLayout()
        main_layout.addLayout(controll_line_layout)
        file_section_layout = QHBoxLayout()
        main_layout.addLayout(file_section_layout)
        file_panel_layout = QVBoxLayout()
        file_section_layout.addWidget(self.file_list)
        file_section_layout.addLayout(file_panel_layout)
        file_panel_layout.addWidget(self.file_panel)
        controll_line_layout.addLayout(self.metadata_write_queue_status_monitor)
        controll_line_layout.addLayout(self.log_icon_layout)
        controll_line_layout.addLayout(self.garmin_integration_status_monitor)
        controll_line_layout.addLayout(self.help_icon_layout)
        controll_line_layout.addLayout(self.settings_wheel_layout)
        main_widget.setLayout(main_layout)
        self.setGeometry(100, 100, 1600, 800)
        is_maximized = self.ui_status.getParameter('is_maximized')
        if is_maximized == None:
            is_maximized = True
        if is_maximized:
            self.showMaximized()
        self.file_panel.installEventFilter(self)


    def eventFilter(self, source, event):
        if source == self.file_panel and event.type() == QEvent.Type.KeyPress:
            if event.key() in (
            Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_PageDown, Qt.Key.Key_PageUp):
                # Forward the event to FileList
                QApplication.sendEvent(self.file_list, event)
                return True
        return super().eventFilter(source, event)

    def showNewReleaseAvailable(self, version, _release_url):
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle(Texts.get("release_check_update_available"))
        msg_box.setText(Texts.get("release_check_new_release_available").replace("<new_release>", version) + ". " + Texts.get("release_check_current_release").replace("<old_release>", Settings.get("version")))
        msg_box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No )
        msg_box.setDefaultButton(QMessageBox.StandardButton.Yes)
        msg_box.button(QMessageBox.StandardButton.Yes).setText(
            Texts.get("release_check_update_now")
        )
        msg_box.button(QMessageBox.StandardButton.No).setText(
            Texts.get("release_check_update_later")
        )
        answer = msg_box.exec()

        if answer == QMessageBox.StandardButton.Yes:
            releaseInstaller(version)
            self.close()

    def closeEvent(self, event):
        log_viewer = self.log_icon.log_viewer
        if log_viewer is not None:
            details_viewer = getattr(log_viewer, "details_viewer", None)
            if details_viewer is not None:
                details_viewer.close()
            log_viewer.close()

        if self.settings_wheel.settings_window is not None:
            self.settings_wheel.settings_window.close()

        if self.help_icon.readme_window is not None:
            self.help_icon.readme_window.close()

        self.file_panel.saveMetadata()  # Saves metadata if changed
        self.ui_status.setParameters({'current_file': self.file_panel.file_name,
                                      'open_folders': self.file_list.getOpenFolders(),
                                      'selected_items': self.file_list.getSelectedItems(),
                                      'logical_tag_checkbox_statuses': self.file_list.getLogicalTagCheckboxStatuses(),
                                      'vertical_scroll_position': self.file_list.getVerticalScrollPosition(),
                                      'is_maximized': self.isMaximized(),
                                      'is_paused': self.metadata_write_queue.queue_worker_paused})
        self.ui_status.save()
        ExifTool.closeProcess()  # Close exiftool processes
        super().closeEvent(event)
