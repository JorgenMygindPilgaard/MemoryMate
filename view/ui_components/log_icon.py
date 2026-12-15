import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QLabel

from configuration.paths import Paths
from view.windows.log_viewer import LogViewer
from controller.events.emitters.log_viewer_opened_emitter import LogViewerOpenedEmitter

class LogIcon(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        pixmap = QPixmap(os.path.join(Paths.get('resources'), 'log.png')).scaled(16, 16,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)

        # pixmap = QPixmap(os.path.join(Paths.get('resources'), 'log.png')).scaled(16, 16 )
        self.setPixmap(pixmap)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mousePressEvent = self.onMousePress
        self.log_viewer = None

        # self.enterEvent = self.onEnter
        # self.leaveEvent = self.onLeave
    # def onEnter(self,event):
    #     self.setCursor(Qt.CursorShape.PointingHandCursor)  # Change cursor to pointing hand when mouse enters
    #
    # def onLeave(self,event):
    #     self.setCursor(Qt.CursorShape.ArrowCursor)  # Change cursor back tor arrow

    def onMousePress(self,event):
        log_viewer_opened_emitter = LogViewerOpenedEmitter.getInstance()
        if log_viewer_opened_emitter:
            log_viewer_opened_emitter.emit('metadata_operations_log')

        if self.log_viewer is None:
            self.log_viewer = LogViewer('metadata_operations_log', self.window())
        self.log_viewer.show()
        self.log_viewer.raise_()
        self.log_viewer.activateWindow()