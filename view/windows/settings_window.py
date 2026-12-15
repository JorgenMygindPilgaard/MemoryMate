import sys
import subprocess

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QComboBox, QLabel, QHBoxLayout, QCheckBox,
                             QPushButton, QApplication, QTabWidget, QWidget, QScrollArea)

from configuration.language import Texts
from configuration.settings import Settings
from view.windows.file_selector import FileSelector
from view.windows.folder_selector import FolderSelector


class LocationPairRow(QWidget):
    """Én række: photo-location, originals-location og en slet-knap."""
    delete_requested = pyqtSignal(object)

    def __init__(self, photo_location="", originals_location=""):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        dialog_title = Texts.get('settings_originals_choose_folder_title')
        self.photo_selector = FolderSelector(Texts.get('settings_originals_photo_location_placeholder'),
                                             photo_location, dialog_title)
        self.originals_selector = FolderSelector(Texts.get('settings_originals_originals_location_placeholder'),
                                                 originals_location, dialog_title)
        delete_button = QPushButton(Texts.get('settings_originals_delete_pair_button'))
        delete_button.clicked.connect(lambda: self.delete_requested.emit(self))

        layout.addWidget(self.photo_selector)
        layout.addWidget(self.originals_selector)
        layout.addWidget(delete_button)

    def getPair(self):
        return {
            'photo_location': self.photo_selector.getFolderPath(),
            'originals_location': self.originals_selector.getFolderPath(),
        }

class SettingsWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Prepare window
        window_title = Texts.get("settings_window_title")
        self.setWindowTitle(window_title)
        self.setGeometry(100, 100, 300, 400)
        settings_layout = QVBoxLayout()
        self.setLayout(settings_layout)

        # Tab widget ---
        self.tabs = QTabWidget()
        settings_layout.addWidget(self.tabs)

        # General tab ---
        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)

        # Add language selection box
        self.language_combobox = QComboBox(self)
        for index, (key, value) in enumerate(Settings.get('languages').items()):
            self.language_combobox.addItem(key+" - "+value)
            if key == Settings.get('language'):
                self.language_combobox.setCurrentIndex(index)
        language_label = QLabel(Texts.get("settings_labels_application_language"), self)
        language_layout = QHBoxLayout()
        language_layout.addWidget(language_label)
        language_layout.addWidget(self.language_combobox)
        general_layout.addLayout(language_layout)

        # Add ui_mode-selection
        self.ui_mode_combobox = QComboBox(self)
        for index, ui_mode in enumerate(Settings.get('ui_modes')):
            self.ui_mode_combobox.addItem(Texts.get("settings_ui_mode."+ui_mode))
            if ui_mode == Settings.get('ui_mode'):
                self.ui_mode_combobox.setCurrentIndex(index)
        if self.ui_mode_combobox.currentIndex() is None:
            self.ui_mode_combobox.setCurrentIndex(0)
        ui_mode_label = QLabel(Texts.get("settings_labels_ui_mode"), self)
        ui_mode_layout = QHBoxLayout()
        ui_mode_layout.addWidget(ui_mode_label)
        ui_mode_layout.addWidget(self.ui_mode_combobox)
        general_layout.addLayout(ui_mode_layout)

        self.tabs.addTab(general_tab, Texts.get("settings_general_tab_title"))

        # Add auto-consolidate checkbox
        # General tab ---
        consolidate_tab = QWidget()
        consolidate_layout = QVBoxLayout(consolidate_tab)

        self.auto_consolidate_active_checkbox = QCheckBox(Texts.get('settings_labels_auto_consolidate_active'))
        self.auto_consolidate_active_checkbox.setChecked(Settings.get('auto_consolidate_active'))
        consolidate_layout.addWidget(self.auto_consolidate_active_checkbox)
        auto_consolidate_explanation_label = QLabel(Texts.get('settings_auto_consolidate_explanation'))
        auto_consolidate_explanation_label.setStyleSheet("color: #868686;")
        consolidate_layout.addWidget(auto_consolidate_explanation_label)

        self.tabs.addTab(consolidate_tab, Texts.get("settings_consolidate_tab_title"))


        # Add Lightroom integration fields
        lightroom_tab = QWidget()
        lightroom_layout = QVBoxLayout(lightroom_tab)

        lr_integration_headline = QLabel(Texts.get('settings_lr_integration_headline'))
        lightroom_layout.addWidget(lr_integration_headline)
        self.lr_integration_active_checkbox = QCheckBox(Texts.get('settings_labels_lr_integration_active'))
        self.lr_integration_active_checkbox.setChecked(Settings.get('lr_integration_active'))
        lightroom_layout.addWidget(self.lr_integration_active_checkbox)
        lr_integration_explanation_label = QLabel(Texts.get('settings_lr_integration_explanation'))
        lr_integration_explanation_label.setStyleSheet("color: #868686;")
        lightroom_layout.addWidget(lr_integration_explanation_label)
        self.lr_cat_file_selector = FileSelector(Texts.get('settings_lr_file_selector_placeholder_text'),
                                                           Settings.get('lr_db_path'),
                                                           Texts.get('settings_lr_file_selector_title'))
        lr_cat_file_selector_label = QLabel(Texts.get('settings_labels_lr_db_file'))
        lr_cat_file_selector_layout = QHBoxLayout()
        lr_cat_file_selector_layout.addWidget(lr_cat_file_selector_label)
        lr_cat_file_selector_layout.addWidget(self.lr_cat_file_selector)
        lightroom_layout.addLayout(lr_cat_file_selector_layout)

        self.tabs.addTab(lightroom_tab, Texts.get("settings_lightroom_tab_title"))

        # Add Garmin integration fields
        garmin_tab = QWidget()
        garmin_layout = QVBoxLayout(garmin_tab)

        garmin_integration_headline = QLabel(Texts.get('settings_garmin_integration_headline'))
        garmin_layout.addWidget(garmin_integration_headline)
        self.garmin_integration_active_checkbox = QCheckBox(Texts.get('settings_labels_garmin_integration_active'))
        self.garmin_integration_active_checkbox.setChecked(Settings.get('garmin_integration_active'))
        garmin_layout.addWidget(self.garmin_integration_active_checkbox)
        garmin_integration_explanation_label = QLabel(Texts.get('settings_garmin_integration_explanation'))
        garmin_integration_explanation_label.setStyleSheet("color: #868686;")
        garmin_layout.addWidget(garmin_integration_explanation_label)

        self.tabs.addTab(garmin_tab, Texts.get("settings_garmin_tab_title"))

        # Add originals-location tab
        originals_tab = QWidget()
        originals_layout = QVBoxLayout(originals_tab)

        originals_explanation_label = QLabel(Texts.get('settings_originals_explanation'))
        originals_explanation_label.setStyleSheet("color: #868686;")
        originals_explanation_label.setWordWrap(True)
        originals_layout.addWidget(originals_explanation_label)

        header_layout = QHBoxLayout()
        header_layout.addWidget(QLabel(Texts.get('settings_originals_photo_location_label')))
        header_layout.addWidget(QLabel(Texts.get('settings_originals_originals_location_label')))
        header_layout.addSpacing(80)  # plads svarende til slet-knappen
        originals_layout.addLayout(header_layout)

        self.location_rows = []
        rows_container = QWidget()
        self.location_rows_layout = QVBoxLayout(rows_container)
        self.location_rows_layout.addStretch()
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(rows_container)
        originals_layout.addWidget(scroll_area)

        for pair in Settings.get('originals_locations') or []:
            self.addLocationRow(pair.get('photo_location', ''), pair.get('originals_location', ''))

        add_pair_button = QPushButton(Texts.get('settings_originals_add_pair_button'))
        add_pair_button.clicked.connect(lambda: self.addLocationRow())
        originals_layout.addWidget(add_pair_button)

        self.tabs.addTab(originals_tab, Texts.get("settings_originals_locations_tab_title"))

        settings_layout.addSpacing(20)
        self.ok_button = QPushButton("OK")
        settings_layout.addWidget(self.ok_button)
        self.ok_button.clicked.connect(self.saveSettings)

    def addLocationRow(self, photo_location="", originals_location=""):
        row = LocationPairRow(photo_location, originals_location)
        row.delete_requested.connect(self.removeLocationRow)
        # Indsæt før stretch-elementet, så rækkerne ligger øverst
        self.location_rows_layout.insertWidget(self.location_rows_layout.count() - 1, row)
        self.location_rows.append(row)

    def removeLocationRow(self, row):
        self.location_rows.remove(row)
        self.location_rows_layout.removeWidget(row)
        row.setParent(None)
        row.deleteLater()

    def saveSettings(self):
        Settings.set("language",self.language_combobox.currentText()[:2])
        ui_mode = Settings.get('ui_modes')[self.ui_mode_combobox.currentIndex()]
        Settings.set('ui_mode',ui_mode)
        Settings.set('auto_consolidate_active', self.auto_consolidate_active_checkbox.isChecked())
        Settings.set('lr_integration_active',self.lr_integration_active_checkbox.isChecked())
        Settings.set('lr_db_path',self.lr_cat_file_selector.getFilePath())
        Settings.set('garmin_integration_active',self.garmin_integration_active_checkbox.isChecked())
        # Gem kun par hvor begge stier er udfyldt
        location_pairs = [row.getPair() for row in self.location_rows]
        location_pairs = [p for p in location_pairs if p['photo_location'] and p['originals_location']]
        Settings.set('originals_locations', location_pairs)
        Settings.writeSettingsFile()
        python = sys.executable  # Get Python executable path
        script = sys.argv[0]  # Get the current script file
        subprocess.Popen([python, script])  # Start a new instance
        QApplication.quit()  # Close current instance
        self.accept()
