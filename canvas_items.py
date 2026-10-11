from datetime import datetime
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsTextItem,
    QInputDialog,
)


def resolve_stamp_text(text: str) -> str:
    """スタンプ文字列内のプレースホルダー（{date}等）を現在日時に置換"""
    now = datetime.now()
    text = text.replace("{date}", now.strftime("%Y/%m/%d"))
    text = text.replace("{time}", now.strftime("%H:%M"))
    text = text.replace("{datetime}", now.strftime("%Y/%m/%d %H:%M"))
    text = text.replace("{YYYY/MM/DD}", now.strftime("%Y/%m/%d"))
    text = text.replace("{YYYY-MM-DD}", now.strftime("%Y-%m-%d"))
    return text


class EditableTextItem(QGraphicsTextItem):
    """ダブルクリックで内容を再編集できるテキストアイテム"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFlags(
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )

    def mouseDoubleClickEvent(self, event):
        text, ok = QInputDialog.getText(
            None, "テキスト編集", "文字列を変更してください:", text=self.toPlainText()
        )
        if ok and text:
            self.setPlainText(text)
        super().mouseDoubleClickEvent(event)


class ResizablePixmapItem(QGraphicsPixmapItem):
    """倍率指定で綺麗に拡大縮小できる画像アイテム"""

    def __init__(self, pixmap, parent=None):
        super().__init__(pixmap, parent)
        self.original_pixmap = pixmap
        self.scale_ratio = 100.0
        self.setFlags(
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )

    def set_by_width(self, width):
        if width > 10 and self.original_pixmap.width() > 0:
            self.scale_ratio = (
                width / float(self.original_pixmap.width())
            ) * 100.0
            self._apply_scale()

    def set_by_ratio(self, ratio_percent):
        if ratio_percent > 1.0:
            self.scale_ratio = ratio_percent
            self._apply_scale()

    def _apply_scale(self):
        w = int(self.original_pixmap.width() * (self.scale_ratio / 100.0))
        h = int(self.original_pixmap.height() * (self.scale_ratio / 100.0))
        if w > 5 and h > 5:
            scaled = self.original_pixmap.scaled(
                w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            self.setPixmap(scaled)