import sys
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QKeySequence,
    QPageLayout,  # QtCore から QtGui へ移動
    QPageSize,  # QtCore から QtGui へ移動
    QPainter,
    QUndoStack,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGraphicsPixmapItem,
    QGraphicsView,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QToolBar,
)

from canvas import PdfDrawingScene
from pdf_handler import PdfHandler


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Canvas Prototype (PySide6)")
        self.resize(1100, 800)

        self.pdf_handler = PdfHandler()
        self.current_page = 0

        self.undo_stack = QUndoStack(self)
        self.scene = PdfDrawingScene(self.undo_stack)
        self.view = QGraphicsView(self.scene)
        self.setCentralWidget(self.view)

        self._create_actions()
        self._create_menus()
        self._create_toolbar()

    def _create_actions(self):
        # --- ファイル操作アクション ---
        self.open_act = QAction("開く...", self)
        self.open_act.setShortcut(QKeySequence.Open)
        self.open_act.triggered.connect(self.open_pdf)

        self.save_act = QAction("保存", self)
        self.save_act.setShortcut(QKeySequence.Save)
        self.save_act.triggered.connect(self.save_pdf)

        self.save_as_act = QAction("名前を付けて保存...", self)
        self.save_as_act.setShortcut(QKeySequence.SaveAs)
        self.save_as_act.triggered.connect(self.save_pdf_as)

        self.merge_act = QAction("PDF結合...", self)
        self.merge_act.triggered.connect(self.merge_pdf)

        self.delete_page_act = QAction("ページ削除", self)
        self.delete_page_act.triggered.connect(self.delete_current_page)

        self.goto_page_act = QAction("ページ移動...", self)
        self.goto_page_act.setShortcut("Ctrl+G")
        self.goto_page_act.triggered.connect(self.goto_page_dialog)

        self.print_act = QAction("印刷...", self)
        self.print_act.setShortcut(QKeySequence.Print)
        self.print_act.triggered.connect(self.print_current_view)

        self.exit_act = QAction("終了", self)
        self.exit_act.setShortcut("Ctrl+Q")
        self.exit_act.triggered.connect(self.close)

        # --- 描画モード用グループ ---
        self.mode_group = QActionGroup(self)
        modes = [
            ("選択・移動", "select"),
            ("テキスト入力", "text"),
            ("四角", "rect"),
            ("丸", "ellipse"),
            ("直線", "line"),
            ("破線", "dash_line"),
            ("矢印", "arrow"),
            ("雲マーク", "cloud"),
            ("画像挿入", "image"),
        ]

        self.mode_actions = {}
        for label, mode_key in modes:
            act = QAction(label, self)
            act.setCheckable(True)
            act.triggered.connect(
                lambda checked, m=mode_key: self.set_drawing_mode(m)
            )
            self.mode_group.addAction(act)
            self.mode_actions[mode_key] = act

        self.mode_actions["select"].setChecked(True)

        # --- Undo / Redo ---
        self.undo_act = self.undo_stack.createUndoAction(self, "元に戻す")
        self.undo_act.setShortcut(QKeySequence.Undo)

        self.redo_act = self.undo_stack.createRedoAction(self, "やり直し")
        self.redo_act.setShortcut(QKeySequence.Redo)

    def _create_menus(self):
        """メニューバーの構築"""
        menu_bar = self.menuBar()

        # ファイルメニュー
        file_menu = menu_bar.addMenu("ファイル(&F)")
        file_menu.addAction(self.open_act)
        file_menu.addAction(self.save_act)
        file_menu.addAction(self.save_as_act)
        file_menu.addSeparator()
        file_menu.addAction(self.merge_act)
        file_menu.addAction(self.delete_page_act)
        file_menu.addAction(self.goto_page_act)
        file_menu.addSeparator()
        file_menu.addAction(self.print_act)
        file_menu.addSeparator()
        file_menu.addAction(self.exit_act)

        # 編集メニュー
        edit_menu = menu_bar.addMenu("編集(&E)")
        edit_menu.addAction(self.undo_act)
        edit_menu.addAction(self.redo_act)

    def _create_toolbar(self):
        """ツールバーの構築"""
        toolbar = QToolBar("メインツールバー")
        self.addToolBar(toolbar)

        toolbar.addAction(self.open_act)
        toolbar.addAction(self.save_act)
        toolbar.addSeparator()

        # ページナビゲーション
        self.prev_btn = QPushButton("◀ 前")
        self.prev_btn.clicked.connect(self.prev_page)
        self.next_btn = QPushButton("次 ▶")
        self.next_btn.clicked.connect(self.next_page)
        self.page_label = QLabel(" 0 / 0 ページ ")

        toolbar.addWidget(self.prev_btn)
        toolbar.addWidget(self.page_label)
        toolbar.addWidget(self.next_btn)
        toolbar.addSeparator()

        for act in self.mode_actions.values():
            toolbar.addAction(act)

        toolbar.addSeparator()
        toolbar.addAction(self.undo_act)
        toolbar.addAction(self.redo_act)

    # --- 機能呼び出しメソッド ---
    def set_drawing_mode(self, mode):
        self.scene.set_mode(mode)
        if mode in self.mode_actions:
            self.mode_actions[mode].setChecked(True)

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

        self.pdf_handler.open_pdf(file_path)
        self.current_page = 0
        self.load_current_page()

    def save_pdf(self):
        if not self.pdf_handler.is_open():
            return
        if self.pdf_handler.save_pdf():
            QMessageBox.information(
                self, "保存完了", "PDFファイルを保存しました。"
            )
        else:
            QMessageBox.critical(
                self, "エラー", "ファイルの保存に失敗しました。"
            )

    def save_pdf_as(self):
        if not self.pdf_handler.is_open():
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self, "名前を付けて保存", "", "PDF Files (*.pdf)"
        )
        if file_path:
            if self.pdf_handler.save_pdf(file_path):
                QMessageBox.information(
                    self, "保存完了", f"保存完了:\n{file_path}"
                )

    def merge_pdf(self):
        if not self.pdf_handler.is_open():
            QMessageBox.warning(
                self, "警告", "先に元となるPDFを開いてください。"
            )
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self, "結合するPDFを選択", "", "PDF Files (*.pdf)"
        )
        if not file_path:
            return

        if self.pdf_handler.merge_pdf(file_path):
            self.update_page_label()
            QMessageBox.information(
                self, "完了", "PDFを末尾に結合しました。"
            )

    def delete_current_page(self):
        if not self.pdf_handler.is_open():
            return

        if self.pdf_handler.get_page_count() <= 1:
            QMessageBox.warning(
                self, "警告", "これ以上ページを削除できません。"
            )
            return

        reply = QMessageBox.question(
            self,
            "確認",
            f"現在のページ（{self.current_page + 1} ページ目）を削除しますか？",
            QMessageBox.Yes | QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            if self.pdf_handler.delete_page(self.current_page):
                if self.current_page >= self.pdf_handler.get_page_count():
                    self.current_page = self.pdf_handler.get_page_count() - 1
                self.load_current_page()

    def goto_page_dialog(self):
        """ページ指定移動ダイアログ"""
        total = self.pdf_handler.get_page_count()
        if total <= 0:
            return

        page_num, ok = QInputDialog.getInt(
            self,
            "ページ移動",
            f"移動先のページ番号を入力 (1 - {total}):",
            value=self.current_page + 1,
            minValue=1,
            maxValue=total,
        )

        if ok:
            self.current_page = page_num - 1
            self.load_current_page()

    def print_current_view(self):
        """現在のキャンバス表示（PDF背景＋描画注釈）を印刷"""
        if not self.pdf_handler.is_open():
            return

        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, self)

        if dialog.exec() == QPrintDialog.Accepted:
            painter = QPainter(printer)
            # キャンバス（Scene）全体を印刷出力範囲へレンダー
            self.scene.render(painter)
            painter.end()
            QMessageBox.information(
                self, "印刷", "印刷ジョブを送信しました。"
            )

    def prev_page(self):
        if self.pdf_handler.is_open() and self.current_page > 0:
            self.current_page -= 1
            self.load_current_page()

    def next_page(self):
        if (
            self.pdf_handler.is_open()
            and self.current_page < self.pdf_handler.get_page_count() - 1
        ):
            self.current_page += 1
            self.load_current_page()

    def load_current_page(self):
        pixmap = self.pdf_handler.render_page(self.current_page)
        if pixmap is None:
            return

        self.scene.clear()
        self.undo_stack.clear()

        pdf_item = QGraphicsPixmapItem(pixmap)
        pdf_item.setZValue(-1)
        self.scene.addItem(pdf_item)
        self.scene.setSceneRect(QRectF(pixmap.rect()))

        self.update_page_label()

    def update_page_label(self):
        total = self.pdf_handler.get_page_count()
        if total > 0:
            self.page_label.setText(f" {self.current_page + 1} / {total} ページ ")
        else:
            self.page_label.setText(" 0 / 0 ページ ")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())