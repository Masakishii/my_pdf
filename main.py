import sys
from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QKeySequence,
    QUndoStack,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGraphicsPixmapItem,
    QGraphicsView,
    QGroupBox,
    QInputDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from canvas import PdfDrawingScene, ResizablePixmapItem
from layers import LayerDockWidget, LayerManager
from pdf_handler import PdfHandler
from storage import StorageManager


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Canvas Tool (AutoCAD Edition)")
        self.resize(1450, 920)

        self.pdf_handler = PdfHandler()
        self.storage_manager = StorageManager()
        self.layer_manager = LayerManager()
        self.current_page = 0

        self.undo_stack = QUndoStack(self)
        self.scene = PdfDrawingScene(self.undo_stack, self.layer_manager)
        self.view = QGraphicsView(self.scene)
        self.setCentralWidget(self.view)

        # 5分毎の自動バックアップタイマー
        self.auto_save_timer = QTimer(self)
        self.auto_save_timer.setInterval(300000)  # 5分 = 300,000 ms
        self.auto_save_timer.timeout.connect(self.on_auto_save)
        self.auto_save_timer.start()

        self._create_actions()
        self._create_menus()
        self._create_toolbars()
        self._create_docks()

    def _create_actions(self):
        self.open_act = QAction("開く...", self)
        self.open_act.setShortcut(QKeySequence.Open)
        self.open_act.triggered.connect(self.open_pdf)

        self.save_act = QAction("保存 (PDFエクスポート)", self)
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

        self.mode_group = QActionGroup(self)
        modes = [
            ("選択・移動", "select"),
            ("テキスト入力", "text"),
            ("四角", "rect"),
            ("丸", "ellipse"),
            ("直線", "line"),
            ("破線", "dash_line"),
            ("矢印", "arrow"),
            ("引出し線", "leader"),
            ("雲マーク", "cloud"),
            ("スタンプ", "stamp"),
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

        self.undo_act = self.undo_stack.createUndoAction(self, "元に戻す")
        self.undo_act.setShortcut(QKeySequence.Undo)

        self.redo_act = self.undo_stack.createRedoAction(self, "やり直し")
        self.redo_act.setShortcut(QKeySequence.Redo)

    def _create_menus(self):
        menu_bar = self.menuBar()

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

        edit_menu = menu_bar.addMenu("編集(&E)")
        edit_menu.addAction(self.undo_act)
        edit_menu.addAction(self.redo_act)

    def _create_toolbars(self):
        toolbar = QToolBar("メインツールバー")
        self.addToolBar(toolbar)

        toolbar.addAction(self.open_act)
        toolbar.addAction(self.save_act)
        toolbar.addSeparator()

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

        # スタイル・極スナップツールバー
        style_toolbar = QToolBar("CADスタイル属性")
        self.addToolBar(Qt.TopToolBarArea, style_toolbar)

        style_toolbar.addWidget(QLabel(" レイヤー: "))
        self.layer_combo = QComboBox()
        self.update_layer_combo()
        self.layer_manager.layer_changed.connect(self.update_layer_combo)
        self.layer_combo.currentTextChanged.connect(
            self.layer_manager.set_active_layer
        )
        style_toolbar.addWidget(self.layer_combo)

        style_toolbar.addSeparator()

        # 角度拘束 (極トラッキング)
        style_toolbar.addWidget(QLabel(" 角度スナップ: "))
        self.snap_combo = QComboBox()
        self.snap_combo.addItems(["オフ (0°)", "15°", "45°", "90°"])
        self.snap_combo.setCurrentIndex(1)  # デフォルト15度
        self.snap_combo.currentIndexChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.snap_combo)

        style_toolbar.addSeparator()

        # 線色・太さ
        style_toolbar.addWidget(QLabel(" 線色: "))
        self.pen_color_btn = QPushButton(" ■ ")
        self.pen_color_btn.setStyleSheet("color: red;")
        self.pen_color_btn.clicked.connect(self.choose_pen_color)
        style_toolbar.addWidget(self.pen_color_btn)

        style_toolbar.addWidget(QLabel(" 太さ: "))
        self.pen_width_spin = QSpinBox()
        self.pen_width_spin.setRange(1, 20)
        self.pen_width_spin.setValue(2)
        self.pen_width_spin.valueChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.pen_width_spin)

    def _create_docks(self):
        """右側にAutoCAD風プロパティ設定DockとレイヤーDockを配置"""
        # 1. AutoCAD風 CAD設定パネル Dock
        cad_dock = QDockWidget("CAD詳細設定", self)
        cad_dock.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )

        dock_contents = QWidget()
        layout = QVBoxLayout(dock_contents)

        # 矢印設定グループ
        arrow_box = QGroupBox("矢印プロパティ")
        f1 = QFormLayout(arrow_box)
        self.arrow_size_spin = QSpinBox()
        self.arrow_size_spin.setRange(5, 50)
        self.arrow_size_spin.setValue(14)
        self.arrow_size_spin.valueChanged.connect(self.on_style_changed)

        self.start_arrow_combo = QComboBox()
        self.start_arrow_combo.addItems(
            ["なし", "V字 (Open)", "黒塗り (Filled)", "黒丸 (Dot)", "Tick (斜線)"]
        )
        self.start_arrow_combo.currentIndexChanged.connect(self.on_style_changed)

        self.end_arrow_combo = QComboBox()
        self.end_arrow_combo.addItems(
            ["なし", "V字 (Open)", "黒塗り (Filled)", "黒丸 (Dot)", "Tick (斜線)"]
        )
        self.end_arrow_combo.setCurrentIndex(2)
        self.end_arrow_combo.currentIndexChanged.connect(self.on_style_changed)

        f1.addRow("矢印サイズ:", self.arrow_size_spin)
        f1.addRow("始点形状:", self.start_arrow_combo)
        f1.addRow("終点形状:", self.end_arrow_combo)
        layout.addWidget(arrow_box)

        # ハッチング設定グループ
        hatch_box = QGroupBox("ハッチングプロパティ")
        f2 = QFormLayout(hatch_box)
        self.hatch_check = QCheckBox("ハッチング有効")
        self.hatch_check.toggled.connect(self.on_style_changed)

        self.hatch_pattern_combo = QComboBox()
        self.hatch_pattern_combo.addItems(
            ["ANSI31 (斜線)", "ANSI37 (格子)", "DOTS (ドット)", "SOLID (ベタ塗り)"]
        )
        self.hatch_pattern_combo.currentIndexChanged.connect(self.on_style_changed)

        self.hatch_angle_spin = QSpinBox()
        self.hatch_angle_spin.setRange(0, 360)
        self.hatch_angle_spin.setValue(45)
        self.hatch_angle_spin.valueChanged.connect(self.on_style_changed)

        self.hatch_spacing_spin = QSpinBox()
        self.hatch_spacing_spin.setRange(4, 100)
        self.hatch_spacing_spin.setValue(10)
        self.hatch_spacing_spin.valueChanged.connect(self.on_style_changed)

        f2.addRow(self.hatch_check)
        f2.addRow("パターン:", self.hatch_pattern_combo)
        f2.addRow("角度:", self.hatch_angle_spin)
        f2.addRow("尺度/間隔:", self.hatch_spacing_spin)
        layout.addWidget(hatch_box)

        # 雲マーク設定グループ
        cloud_box = QGroupBox("雲マークプロパティ")
        f3 = QFormLayout(cloud_box)
        self.cloud_arc_spin = QSpinBox()
        self.cloud_arc_spin.setRange(5, 100)
        self.cloud_arc_spin.setValue(20)
        self.cloud_arc_spin.valueChanged.connect(self.on_style_changed)

        self.cloud_style_combo = QComboBox()
        self.cloud_style_combo.addItems(["標準 (Standard)", "カリグラフィ"])
        self.cloud_style_combo.currentIndexChanged.connect(self.on_style_changed)

        f3.addRow("弧の長さ:", self.cloud_arc_spin)
        f3.addRow("スタイル:", self.cloud_style_combo)
        layout.addWidget(cloud_box)

        layout.addStretch()
        cad_dock.setWidget(dock_contents)
        self.addDockWidget(Qt.RightDockWidgetArea, cad_dock)

        # 2. レイヤー Dock
        layer_dock = QDockWidget("レイヤー管理", self)
        layer_dock.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )
        self.layer_dock_widget = LayerDockWidget(
            self.layer_manager, self.scene, self
        )
        layer_dock.setWidget(self.layer_dock_widget)
        self.addDockWidget(Qt.RightDockWidgetArea, layer_dock)

    def update_layer_combo(self):
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        for name in self.layer_manager.layers.keys():
            self.layer_combo.addItem(name)
        self.layer_combo.setCurrentText(self.layer_manager.active_layer_name)
        self.layer_combo.blockSignals(False)

    def choose_pen_color(self):
        color = QColorDialog.getColor(self.scene.pen_color, self, "線色の選択")
        if color.isValid():
            self.scene.pen_color = color
            self.pen_color_btn.setStyleSheet(f"color: {color.name()};")
            self.on_style_changed()

    def on_style_changed(self):
        # 角度スナップ
        snap_map = [0, 15, 45, 90]
        self.scene.snap_angle = snap_map[self.snap_combo.currentIndex()]

        # 矢印
        self.scene.arrow_size = self.arrow_size_spin.value()
        shape_map = ["none", "open", "filled", "dot", "tick"]
        self.scene.start_arrow_shape = shape_map[
            self.start_arrow_combo.currentIndex()
        ]
        self.scene.end_arrow_shape = shape_map[
            self.end_arrow_combo.currentIndex()
        ]

        # ハッチング
        self.scene.hatch_enabled = self.hatch_check.isChecked()
        pat_map = ["ANSI31", "ANSI37", "DOTS", "SOLID"]
        self.scene.hatch_pattern = pat_map[
            self.hatch_pattern_combo.currentIndex()
        ]
        self.scene.hatch_angle = self.hatch_angle_spin.value()
        self.scene.hatch_spacing = self.hatch_spacing_spin.value()

        # 雲マーク
        self.scene.cloud_arc_length = self.cloud_arc_spin.value()
        self.scene.cloud_style = (
            "standard"
            if self.cloud_style_combo.currentIndex() == 0
            else "calligraphy"
        )

        self.scene.pen_width = self.pen_width_spin.value()
        self.scene.update_selected_items_style()

    def on_auto_save(self):
        """定期自動バックアップ処理"""
        if self.pdf_handler.is_open():
            path = self.storage_manager.create_auto_backup(self.pdf_handler)
            if path:
                self.statusBar().showMessage(
                    f"自動バックアップ作成完了: {path}", 5000
                )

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
        output_path, _ = QFileDialog.getSaveFileName(
            self, "PDFエクスポート保存", "", "PDF Files (*.pdf)"
        )
        if output_path:
            if self.storage_manager.export_pdf_with_annotations(
                self.pdf_handler, self.scene, output_path
            ):
                QMessageBox.information(
                    self, "保存完了", f"エクスポート完了:\n{output_path}"
                )
            else:
                QMessageBox.critical(
                    self, "エラー", "PDFの保存に失敗しました。"
                )

    def save_pdf_as(self):
        self.save_pdf()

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
        if not self.pdf_handler.is_open():
            return

        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, self)

        if dialog.exec() == QPrintDialog.Accepted:
            painter = QPainter(printer)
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
            self.page_label.setText(
                f" {self.current_page + 1} / {total} ページ "
            )
        else:
            self.page_label.setText(" 0 / 0 ページ ")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())