from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsRectItem, QGraphicsScene

from commands import AddItemCommand


class PdfDrawingScene(QGraphicsScene):
    """図形描画対応のカスタムシーン"""

    def __init__(self, undo_stack, parent=None):
        super().__init__(parent)
        self.undo_stack = undo_stack
        self.mode = "select"  # 'select' または 'rect'
        self.start_point = None
        self.temp_rect = None

    def set_mode(self, mode):
        self.mode = mode

    def mousePressEvent(self, event):
        if self.mode == "rect" and event.button() == Qt.LeftButton:
            self.start_point = event.scenePos()
            self.temp_rect = QGraphicsRectItem()
            self.temp_rect.setPen(QPen(Qt.red, 2))
            self.addItem(self.temp_rect)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.mode == "rect" and self.temp_rect and self.start_point:
            current_point = event.scenePos()
            rect = QRectF(self.start_point, current_point).normalized()
            self.temp_rect.setRect(rect)
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.mode == "rect" and self.temp_rect and event.button() == Qt.LeftButton:
            rect = self.temp_rect.rect()
            self.removeItem(self.temp_rect)
            self.temp_rect = None

            if rect.width() > 5 and rect.height() > 5:
                final_item = QGraphicsRectItem(rect)
                final_item.setPen(QPen(Qt.red, 2))
                final_item.setFlags(
                    QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsMovable
                )

                command = AddItemCommand(self, final_item, "四角形描画")
                self.undo_stack.push(command)

            self.start_point = None
        else:
            super().mouseReleaseEvent(event)