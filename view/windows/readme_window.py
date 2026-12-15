import os
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtGui import QImage, QImageReader, QPixmap, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout


class ReadmeWindow(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Memory Mate Help")
        self.resize(800, 650)
        self._image_sizes = {}

        layout = QVBoxLayout(self)
        self.readme_browser = QTextBrowser(self)
        self.readme_browser.setOpenExternalLinks(True)
        self.readme_browser.document().setDocumentMargin(12)
        layout.addWidget(self.readme_browser)

        self.load_readme()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "readme_browser"):
            self._scale_images_to_width()
            QTimer.singleShot(0, self._scale_images_to_width)

    def load_readme(self):
        bundle_dir = getattr(sys, "_MEIPASS", None)
        if bundle_dir:
            readme_path = Path(bundle_dir) / "README.md"
        else:
            readme_path = Path(__file__).resolve().parents[2] / "README.md"

        self.readme_browser.document().setBaseUrl(
            QUrl.fromLocalFile(str(readme_path.parent) + os.sep)
        )
        try:
            readme_text = readme_path.read_text(encoding="utf-8")
        except OSError as error:
            self.readme_browser.setPlainText(f"Could not load README.md:\n{error}")
        else:
            self.readme_browser.setMarkdown(readme_text)
            QTimer.singleShot(0, self._scale_images_to_width)

    def _scale_images_to_width(self):
        document = self.readme_browser.document()
        image_width = self.readme_browser.viewport().width() - int(document.documentMargin() * 2)
        if image_width <= 0:
            return

        image_formats = []
        block = document.begin()
        while block.isValid():
            iterator = block.begin()
            while not iterator.atEnd():
                fragment = iterator.fragment()
                if fragment.isValid() and fragment.charFormat().isImageFormat():
                    image_format = fragment.charFormat().toImageFormat()
                    image_size = self._get_image_size(image_format.name())
                    if image_size.isValid() and image_size.width() > 0:
                        target_width = min(image_size.width(), image_width)
                        target_height = image_size.height() * target_width / image_size.width()
                        if image_format.width() == target_width and image_format.height() == target_height:
                            iterator += 1
                            continue
                        image_format.setWidth(target_width)
                        image_format.setHeight(target_height)
                        image_formats.append((fragment.position(), fragment.length(), image_format))
                iterator += 1
            block = block.next()

        cursor = QTextCursor(document)
        for position, length, image_format in image_formats:
            cursor.setPosition(position)
            cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.setCharFormat(image_format)

    def _get_image_size(self, image_name):
        document = self.readme_browser.document()
        image_url = document.baseUrl().resolved(QUrl(image_name))
        cache_key = image_url.toString()
        if cache_key in self._image_sizes:
            return self._image_sizes[cache_key]

        image_size = QImageReader(image_url.toLocalFile()).size() if image_url.isLocalFile() else None
        if image_size is None or not image_size.isValid():
            resource = document.resource(QTextDocument.ResourceType.ImageResource, image_url)
            if isinstance(resource, QImage):
                image_size = resource.size()
            elif isinstance(resource, QPixmap):
                image_size = resource.size()

        if image_size is not None and image_size.isValid():
            self._image_sizes[cache_key] = image_size
            return image_size

        return QImage().size()