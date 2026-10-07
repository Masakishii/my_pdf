import os
import sys
import pymupdf  # fitz から pymupdf に変更
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QAction,
    QColor,
    QImage,
    QKeySequence,
    QPen,
    QPixmap,
    QUndoCommand,  # QtGui に移動
    QUndoStack,  # QtGui に移動
)
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QMainWindow,
    QToolBar,
)


# --- Undo / Redo 用のコマンドクラス ---
class AddItemCommand(QUndoCommand):
    def __init__(self, scene, item, text="オブジェクト追加"):
        super().__init__(text)
        self.scene = scene
        self.item = item

    def redo(self):
        self.scene.addItem(self.item)

    def undo(self):
        self.scene.removeItem(self.item)


# --- 描画対応のカスタムシーン ---
class PdfDrawingScene(QGraphicsScene):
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

            # 一定サイズ以上の描画のみ確定
            if rect.width() > 5 and rect.height() > 5:
                final_item = QGraphicsRectItem(rect)
                final_item.setPen(QPen(Qt.red, 2))
                # 選択・移動を可能にするフラグを設定
                final_item.setFlags(
                    QGraphicsItem.ItemIsSelectable | QGraphicsItem.ItemIsMovable
                )

                command = AddItemCommand(self, final_item, "四角形描画")
                self.undo_stack.push(command)

            self.start_point = None
        else:
            super().mouseReleaseEvent(event)


# --- メインウィンドウ ---
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Canvas Prototype (PySide6)")
        self.resize(1000, 750)

        self.undo_stack = QUndoStack(self)
        self.scene = PdfDrawingScene(self.undo_stack)
        self.view = QGraphicsView(self.scene)
        self.setCentralWidget(self.view)

        self.pdf_doc = None
        self.pdf_item = None

        self._create_actions()
        self._create_toolbar()

    def _create_actions(self):
        # ファイル開く
        self.open_act = QAction("PDFを開く", self)
        self.open_act.triggered.connect(self.open_pdf)

        # モード切り替え
        self.select_mode_act = QAction("選択・移動", self)
        self.select_mode_act.setCheckable(True)
        self.select_mode_act.setChecked(True)
        self.select_mode_act.triggered.connect(
            lambda: self.set_drawing_mode("select")
        )

        self.rect_mode_act = QAction("四角形描画", self)
        self.rect_mode_act.setCheckable(True)
        self.rect_mode_act.triggered.connect(lambda: self.set_drawing_mode("rect"))

        # Undo / Redo
        self.undo_act = self.undo_stack.createUndoAction(self, "元に戻す")
        self.undo_act.setShortcut(QKeySequence.Undo)

        self.redo_act = self.undo_stack.createRedoAction(self, "やり直し")
        self.redo_act.setShortcut(QKeySequence.Redo)

    def _create_toolbar(self):
        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)

        toolbar.addAction(self.open_act)
        toolbar.addSeparator()
        toolbar.addAction(self.select_mode_act)
        toolbar.addAction(self.rect_mode_act)
        toolbar.addSeparator()
        toolbar.addAction(self.undo_act)
        toolbar.addAction(self.redo_act)

    def set_drawing_mode(self, mode):
        self.scene.set_mode(mode)
        self.select_mode_act.setChecked(mode == "select")
        self.rect_mode_act.setChecked(mode == "rect")

        if mode == "select":
            self.view.setDragMode(QGraphicsView.RubberBandDrag)
        else:
            self.view.setDragMode(QGraphicsView.NoDrag)

    def open_pdf(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "PDFを選択", "", "PDF Files (*.pdf)"
        )
        if not file_path:
            return

        self.pdf_doc = pymupdf.open(file_path)
        page = self.pdf_doc.load_page(0)

        # PDFページを画像に変換 (150 DPI)
        pix = page.get_pixmap(dpi=150)
        qimg = QImage(
            pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
        )
        pixmap = QPixmap.fromImage(qimg)

        # シーンのリセットと再セット
        self.scene.clear()
        self.undo_stack.clear()

        self.pdf_item = QGraphicsPixmapItem(pixmap)
        self.pdf_item.setZValue(-1)
        self.scene.addItem(self.pdf_item)
        self.scene.setSceneRect(QRectF(pixmap.rect()))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())