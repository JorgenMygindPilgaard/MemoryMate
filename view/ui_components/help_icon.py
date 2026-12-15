from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel

from view.windows.readme_window import ReadmeWindow


class HelpIcon(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setText("?")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(20, 20)
        self.setStyleSheet("font-size: 18px; font-weight: bold; color: #909ba5;")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mousePressEvent = self.onMousePress
        self.readme_window = None

    def onMousePress(self, event):
        if self.readme_window is None:
            self.readme_window = ReadmeWindow(self.window())
        self.readme_window.show()
        self.readme_window.raise_()
        self.readme_window.activateWindow()