import datetime

from PyQt6.QtCore import QDate, QDateTime, QLocale, QTime, pyqtSignal, Qt
from PyQt6.QtWidgets import QAbstractItemView, QDialog, QHeaderView, QPushButton, QTableWidget, QTableWidgetItem, \
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QMessageBox

from configuration.language import Texts
from services.log_services.log import Log
from services.log_rollback_services.log_rollback import LogRollback


class LogViewer(QDialog):
    details_requested = pyqtSignal(object)

    def __init__(self, log_id, parent=None):
        super().__init__(parent)
        self.setWindowTitle(Texts.get('metadata_operations_log_description'))
        self.resize(800, 400)
        self.log_id = log_id
        self.log = Log.getInstance(self.log_id)
        self.details_requested.connect(self._show_details)

        self.operations_table = QTableWidget(self)
        self.operations_table.setColumnCount(6)
        self.operations_table.setHorizontalHeaderLabels([
            "ID", Texts.get('general_date_time'), Texts.get('general_type'), Texts.get('general_details'),
            Texts.get('general_status'), ""
        ])
        self.operations_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.operations_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.operations_table.setAlternatingRowColors(True)
        self.operations_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.operations_table.horizontalHeader().setStretchLastSection(False)
        self.operations_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        layout = QVBoxLayout()
        layout.addWidget(self.operations_table)
        self.setLayout(layout)

        log_manager = getattr(self.log, "log_manager", None)
        operations_changed = getattr(log_manager, "operations_changed", None)
        if operations_changed is not None:
            operations_changed.connect(self._populate_operations)

        self._populate_operations()

    def _show_details(self, operation):
        self.details_viewer = self.LogDetailsViewer(operation, self)
        self.details_viewer.open()

    def _run_rollback_action(self, action, operation_id):
        try:
            getattr(LogRollback(self.log_id), action)(operation_id)
        except Exception as error:
            msg_box = QMessageBox(self)
            msg_box.setWindowTitle("Error")
            msg_box.setIcon(QMessageBox.Icon.Critical)
            msg_box.setText(str(error))
            msg_box.exec()

    def _populate_operations(self):
        operations = self.log.getOperations()
        if isinstance(operations, dict):
            operation_items = list(operations.items())
        else:
            operation_items = [(None, operation) for operation in (operations or [])]

        operation_items.sort(key=self._operation_sort_key)
        operation_statuses = [
            self._get_operation_value(operation, "status")
            for _, operation in operation_items
        ]
        last_not_rolled_back = next(
            (index for index in range(len(operation_statuses) - 1, -1, -1)
             if operation_statuses[index] != "rolled_back"),
            None,
        )
        redo_row = None
        if operation_statuses and operation_statuses[-1] == "rolled_back":
            redo_row = last_not_rolled_back + 1 if last_not_rolled_back is not None else 0
        self.operations_table.setRowCount(0)
        self.operations_table.setRowCount(len(operation_items))

        for row, (operation_key, operation) in enumerate(operation_items):
            operation_id = self._get_operation_value(operation, "id", operation_key)
            operation_status = operation_statuses[row]
            date_time = self._get_operation_value(operation, "date_time")
            operation_type = self._get_operation_value(operation, "type")
            data = self._get_operation_value(operation, "data")

            self.operations_table.setItem(row, 0, QTableWidgetItem(self._display_value(operation_id)))
            self.operations_table.setItem(row, 1, QTableWidgetItem(self._format_date_time(date_time)))
            self.operations_table.setItem(row, 2, QTableWidgetItem(self._format_type(operation_type)))
            self.operations_table.setItem(row, 4, QTableWidgetItem(self._format_status(operation_status)))

            if data is not None:
                details_button = QPushButton(Texts.get('general_details'), self.operations_table)
                details_button.setCursor(Qt.CursorShape.PointingHandCursor)
                details_button.clicked.connect(
                    lambda checked=False, item=operation: self.details_requested.emit(item)
                )
                self.operations_table.setCellWidget(row, 3, details_button)
            else:
                self.operations_table.setItem(row, 3, QTableWidgetItem(""))

            if operation_status == "rolled_back":
                if row == redo_row:
                    action_button = QPushButton(Texts.get('general_redo'), self.operations_table)
                    action_button.clicked.connect(
                        lambda checked=False, item_id=operation_id: self._run_rollback_action("redoOperation", item_id)
                    )
                    self.operations_table.setCellWidget(row, 5, action_button)
            else:
                if row == last_not_rolled_back:
                    action_button = QPushButton(Texts.get('general_undo'), self.operations_table)
                    action_button.clicked.connect(
                        lambda checked=False, item_id=operation_id: self._run_rollback_action("rollbackOperation", item_id)
                    )
                    self.operations_table.setCellWidget(row, 5, action_button)

    @staticmethod
    def _get_operation_value(operation, key, default=None):
        if isinstance(operation, dict):
            return operation.get(key, default)
        return getattr(operation, key, default)

    @classmethod
    def _operation_sort_key(cls, operation_item):
        operation_key, operation = operation_item
        operation_id = cls._get_operation_value(operation, "id", operation_key)
        try:
            return 0, int(operation_id)
        except (TypeError, ValueError):
            return 1, str(operation_id)

    @staticmethod
    def _display_value(value):
        return "" if value is None else str(value)

    @staticmethod
    def _format_date_time(date_time):
        if date_time is None:
            return ""
        if isinstance(date_time, str):
            try:
                date_time = datetime.datetime.fromisoformat(date_time)
            except ValueError:
                return date_time
        if not isinstance(date_time, datetime.datetime):
            return str(date_time)

        if date_time.tzinfo is not None:
            date_time = date_time.astimezone()

        qt_date_time = QDateTime(
            QDate(date_time.year, date_time.month, date_time.day),
            QTime(date_time.hour, date_time.minute, date_time.second),
        )
        locale = QLocale.system()
        format_string = "{} {}".format(
            locale.dateFormat(QLocale.FormatType.ShortFormat),
            locale.timeFormat(QLocale.FormatType.LongFormat),
        )
        return locale.toString(qt_date_time, format_string)

    @staticmethod
    def _format_type(operation_type):
        if operation_type is None:
            return ""
        operation_type = str(operation_type)
        return Texts.get(operation_type) or operation_type

    @staticmethod
    def _format_status(operation_status):
        if operation_status in (None, "", "done"):
            return Texts.get('log_status_done') or "Done"
        if operation_status == "rolled_back":
            return Texts.get('log_status_rolled_back') or "Rolled back"
        return str(operation_status)

    class LogDetailsViewer(QDialog):
        def __init__(self, operation, parent=None):
            super().__init__(parent)
            self.setWindowTitle(Texts.get('general_details'))
            self.resize(1200, 400)

            self.details_tree = QTreeWidget(self)
            self.details_tree.setColumnCount(2)
            self.details_tree.setHeaderLabels(["Key", "Value"])
            self.details_tree.setAlternatingRowColors(True)
            self.details_tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

            layout = QVBoxLayout()
            layout.addWidget(self.details_tree)
            self.setLayout(layout)

            get_info = getattr(operation, "getInfo", None)
            if callable(get_info):
                operation_info = get_info()
                operation_data = operation_info.get("data") if isinstance(operation_info, dict) else None
            else:
                operation_data = LogViewer._get_operation_value(operation, "data")

            self._populate_details(operation_data)

        def _populate_details(self, value):
            if isinstance(value, dict):
                if value:
                    self._add_mapping_items(value)
                else:
                    self.details_tree.addTopLevelItem(QTreeWidgetItem(["data", "{}"]))
            elif isinstance(value, list):
                if value:
                    self._add_sequence_items(value)
                else:
                    self.details_tree.addTopLevelItem(QTreeWidgetItem(["data", "[]"]))
            else:
                self.details_tree.addTopLevelItem(
                    QTreeWidgetItem(["data", self._display_value(value)])
                )

        def _add_mapping_items(self, mapping, parent=None):
            for key, value in mapping.items():
                if key == "target_logical_tags":
                    if isinstance(value, list):
                        value = [self._translate_key(tag) for tag in value]
                    elif not isinstance(value, dict) and value is not None:
                        value = self._translate_key(value)
                item = self._create_item(self._translate_key(key), value, parent)
                self._populate_item(item, value)

        def _add_sequence_items(self, sequence, parent=None):
            for index, value in enumerate(sequence):
                item = self._create_item(f"[{index}]", value, parent)
                self._populate_item(item, value)

        def _create_item(self, label, value, parent):
            display_value = "" if isinstance(value, (dict, list)) and value else self._display_value(value)
            item = QTreeWidgetItem([label, display_value])
            item.setToolTip(0, label)
            item.setToolTip(1, display_value)
            if parent is None:
                self.details_tree.addTopLevelItem(item)
            else:
                parent.addChild(item)
            return item

        def _populate_item(self, item, value):
            if isinstance(value, dict):
                self._add_mapping_items(value, item)
            elif isinstance(value, list):
                self._add_sequence_items(value, item)

        @staticmethod
        def _translate_key(key):
            key = str(key)
            for text_key in (f"log_data_{key}", f"tag_label_{key}", key):
                translation = Texts.get(text_key)
                if translation:
                    return translation
            return key

        @staticmethod
        def _display_value(value):
            return str(value)




