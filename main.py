import os
import sys
from PySide6.QtCore import QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QKeySequence,
    QPixmap,
    QTextCursor,
    QUndoStack,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDockWidget,
    QDoubleSpinBox,
    QFileDialog,
    QFontComboBox,
    QFormLayout,
    QGraphicsPixmapItem,
    QGraphicsView,
    QGroupBox,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from canvas import PdfDrawingScene, ResizablePixmapItem
from layers import LayerDockWidget, LayerManager
from pdf_handler import PdfHandler
from print_handler import PrintHandler
from stamp_manager import StampManagerDialog
from storage import StorageManager

from cad_converter import CadConverter
from project_manager import ProjectManager
from transform_manager import TransformDockWidget, TransformManager


class ZoomableGraphicsView(QGraphicsView):

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)

        self._is_panning = False
        self._pan_start_pos = QPoint()
        self._prev_drag_mode = QGraphicsView.NoDrag

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            zoom_factor = 1.15 if event.angleDelta().y() > 0 else 0.85
            self.scale(zoom_factor, zoom_factor)
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._prev_drag_mode = self.dragMode()
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.setCursor(Qt.OpenHandCursor)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.setDragMode(self._prev_drag_mode)
            self.unsetCursor()
        else:
            super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton:
            self._is_panning = True
            self._pan_start_pos = event.position().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_panning:
            curr_pos = event.position().toPoint()
            delta = curr_pos - self._pan_start_pos
            self._pan_start_pos = curr_pos
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MiddleButton and self._is_panning:
            self._is_panning = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class CommandLineWidget(QWidget):

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFixedHeight(75)
        self.log_text.setStyleSheet(
            "QTextEdit { background-color: #1e1e1e; color: #dcdcdc; "
            "font-family: 'Consolas', 'Courier New', monospace; font-size: 12px; border: 1px solid #444; }"
        )
        layout.addWidget(self.log_text)

        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText(
            "コマンドを入力 (例: line, rect, marker, pan, zoom)..."
        )
        self.cmd_input.setStyleSheet(
            "QLineEdit { background-color: #252526; color: #ffffff; "
            "font-family: 'Consolas', 'Courier New', monospace; font-size: 12px; border: 1px solid #555; padding: 2px; }"
        )
        self.cmd_input.returnPressed.connect(self.process_command)
        layout.addWidget(self.cmd_input)

        self.append_log("コマンド: アプリケーションが起動しました。")

    def append_log(self, text):
        self.log_text.append(text)
        self.log_text.moveCursor(QTextCursor.End)

    def process_command(self):
        cmd = self.cmd_input.text().strip()
        if not cmd:
            return

        self.append_log(f"コマンド: {cmd}")
        self.cmd_input.clear()

        cmd_lower = cmd.lower()

        command_map = {
            "select": "select", "pan": "pan", "line": "line", "rect": "rect",
            "rectangle": "rect", "circle": "ellipse", "ellipse": "ellipse",
            "triangle": "triangle", "polygon": "polygon", "polyline": "polyline",
            "marker": "marker", "arrow": "arrow", "leader": "leader",
            "cloud": "cloud", "stamp": "stamp", "text": "text", "image": "image",
            "length": "measure_length", "area": "measure_area",
        }

        if cmd_lower in command_map:
            self.main_window.set_drawing_mode(command_map[cmd_lower])
        elif cmd_lower in ["zoom reset", "100%"]:
            self.main_window.reset_zoom()
        elif cmd_lower in ["save"]:
            self.main_window.save_pdf()
        elif cmd_lower in ["open"]:
            self.main_window.open_pdf()
        elif cmd_lower in ["undo"]:
            self.main_window.undo_stack.undo()
        elif cmd_lower in ["redo"]:
            self.main_window.undo_stack.redo()
        elif cmd_lower in ["delete", "del"]:
            self.main_window.delete_selected_items()
        elif cmd_lower in ["group", "g"]:
            self.main_window.group_items()
        elif cmd_lower in ["ungroup", "ug"]:
            self.main_window.ungroup_items()
        elif cmd_lower in ["copy"]:
            TransformManager.copy_selected_items(self.main_window.scene)
        elif cmd_lower in ["paste"]:
            TransformManager.paste_items(self.main_window.scene)
        elif cmd_lower in ["duplicate", "dup"]:
            TransformManager.duplicate_selected_items(self.main_window.scene)
        else:
            self.append_log(f"不明なコマンドです: '{cmd}'")


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Canvas Tool (CAD Transform & Mirror Edition)")
        self.resize(1650, 950)

        self.pdf_handler = PdfHandler()
        self.storage_manager = StorageManager()
        self.layer_manager = LayerManager()

        self.current_page = 0
        self.current_pdf_path = None

        self.undo_stack = QUndoStack(self)
        self.scene = PdfDrawingScene(self.undo_stack, self.layer_manager)
        self.view = ZoomableGraphicsView(self.scene, self)
        self.setCentralWidget(self.view)

        self.scene.selectionChanged.connect(self.on_selection_changed)

        self.auto_save_timer = QTimer(self)
        self.auto_save_timer.setInterval(300000)
        self.auto_save_timer.timeout.connect(self.on_auto_save)
        self.auto_save_timer.start()

        self._create_actions()
        self._create_menus()
        self._create_toolbars()
        self._create_docks()

    def group_items(self):
        group = self.scene.group_selected_items()
        if group:
            self.log_cmd("オブジェクトをグループ化しました")
        else:
            QMessageBox.information(
                self, "グループ化", "2つ以上のオブジェクトを選択してください。"
            )

    def ungroup_items(self):
        self.scene.ungroup_selected_items()
        self.log_cmd("グループ化を解除しました")

    def delete_selected_items(self):
        selected = self.scene.selectedItems()
        if not selected:
            QMessageBox.information(
                self, "情報", "削除する図形を選択してください。"
            )
            return
        for item in selected:
            self.scene.removeItem(item)
        self.log_cmd("選択要素を削除しました")

    def on_auto_save(self):
        if self.pdf_handler.is_open():
            path = self.storage_manager.create_auto_backup(self.pdf_handler)
            if path:
                self.log_cmd(f"自動バックアップ作成: {path}")

    def on_selection_changed(self):
        selected = self.scene.selectedItems()
        for item in selected:
            if hasattr(self, "img_ratio_spin"):
                self.img_ratio_spin.blockSignals(True)
                if isinstance(item, ResizablePixmapItem):
                    self.img_ratio_spin.setValue(int(item.scale_ratio))
                else:
                    self.img_ratio_spin.setValue(int(item.scale() * 100))
                self.img_ratio_spin.blockSignals(False)
                break

    def log_cmd(self, message):
        if hasattr(self, "cmd_widget"):
            self.cmd_widget.append_log(message)

    def open_stamp_manager(self):
        stamp_dir = os.path.join(self.storage_manager.data_dir, "stamps")
        dlg = StampManagerDialog(stamp_dir, self)

        if dlg.exec() == QDialog.Accepted and dlg.selected_stamp_path:
            pixmap = QPixmap(dlg.selected_stamp_path)
            if not pixmap.isNull():
                item = ResizablePixmapItem(pixmap)
                item.setPos(self.view.mapToScene(self.view.rect().center()))
                self.scene.apply_layer_to_item(item)
                self.scene.add_undo_command(item, "カスタムスタンプ挿入")
                self.log_cmd(
                    f"スタンプ配置: {os.path.basename(dlg.selected_stamp_path)}"
                )

    def register_selected_as_stamp(self):
        if not self.scene.selectedItems():
            QMessageBox.warning(
                self,
                "警告",
                "スタンプ化したい図形や文字をキャンバス上で選択してください。",
            )
            return

        name, ok = QInputDialog.getText(
            self, "カスタムスタンプ登録", "スタンプの名称を入力:"
        )
        if ok and name.strip():
            stamp_dir = os.path.join(self.storage_manager.data_dir, "stamps")
            os.makedirs(stamp_dir, exist_ok=True)
            save_path = os.path.join(stamp_dir, f"{name.strip()}.png")

            if self.scene.export_selected_to_stamp(save_path):
                QMessageBox.information(
                    self, "完了", f"スタンプ「{name.strip()}」を登録しました！"
                )
                self.log_cmd(f"スタンプ登録: {name.strip()}")
            else:
                QMessageBox.critical(
                    self, "エラー", "スタンプ生成に失敗しました。"
                )

    def _create_actions(self):
        self.open_proj_act = QAction("プロジェクトを開く (.mypdf)...", self)
        self.open_proj_act.triggered.connect(self.open_project)

        self.save_proj_act = QAction("プロジェクトを保存 (.mypdf)", self)
        self.save_proj_act.setShortcut("Ctrl+S")
        self.save_proj_act.triggered.connect(self.save_project)

        self.import_cad_act = QAction("CADファイル (DXF) をインポート...", self)
        self.import_cad_act.triggered.connect(self.import_cad)

        self.open_act = QAction("PDFを開く...", self)
        self.open_act.setShortcut(QKeySequence.Open)
        self.open_act.triggered.connect(self.open_pdf)

        self.save_act = QAction("PDFエクスポート (画像焼付け)", self)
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

        # クリップボード・グループ化・削除アクション
        self.copy_act = QAction("コピー", self)
        self.copy_act.setShortcut(QKeySequence.Copy)
        self.copy_act.triggered.connect(
            lambda: TransformManager.copy_selected_items(self.scene)
        )

        self.paste_act = QAction("貼り付け", self)
        self.paste_act.setShortcut(QKeySequence.Paste)
        self.paste_act.triggered.connect(
            lambda: TransformManager.paste_items(self.scene)
        )

        self.dup_act = QAction("複製", self)
        self.dup_act.setShortcut("Ctrl+D")
        self.dup_act.triggered.connect(
            lambda: TransformManager.duplicate_selected_items(self.scene)
        )

        self.group_act = QAction("グループ化", self)
        self.group_act.setShortcut("Ctrl+G")
        self.group_act.triggered.connect(self.group_items)

        self.ungroup_act = QAction("グループ解除", self)
        self.ungroup_act.setShortcut("Ctrl+Shift+G")
        self.ungroup_act.triggered.connect(self.ungroup_items)

        self.delete_item_act = QAction("選択削除", self)
        self.delete_item_act.setShortcut(QKeySequence.Delete)
        self.delete_item_act.triggered.connect(self.delete_selected_items)

        self.stamp_manager_act = QAction("スタンプ一覧", self)
        self.stamp_manager_act.triggered.connect(self.open_stamp_manager)

        self.register_stamp_act = QAction("選択物をスタンプ化", self)
        self.register_stamp_act.triggered.connect(
            self.register_selected_as_stamp
        )

        self.mode_group = QActionGroup(self)
        modes = [
            ("選択・移動", "select"),
            ("手のひら", "pan"),
            ("長さ測定", "measure_length"),
            ("面積測定", "measure_area"),
            ("マーカー", "marker"),
            ("テキスト", "text"),
            ("四角", "rect"),
            ("丸", "ellipse"),
            ("三角", "triangle"),
            ("多角形", "polygon"),
            ("直線", "line"),
            ("破線", "dash_line"),
            ("連続線", "polyline"),
            ("矢印", "arrow"),
            ("引出し線", "leader"),
            ("雲マーク", "cloud"),
            ("簡易スタンプ", "stamp"),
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
        file_menu.addAction(self.open_proj_act)
        file_menu.addAction(self.save_proj_act)
        file_menu.addSeparator()
        file_menu.addAction(self.open_act)
        file_menu.addAction(self.import_cad_act)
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
        edit_menu.addSeparator()
        edit_menu.addAction(self.copy_act)
        edit_menu.addAction(self.paste_act)
        edit_menu.addAction(self.dup_act)
        edit_menu.addSeparator()
        edit_menu.addAction(self.group_act)
        edit_menu.addAction(self.ungroup_act)
        edit_menu.addSeparator()
        edit_menu.addAction(self.delete_item_act)

    def _create_toolbars(self):
        toolbar1 = QToolBar("メインツールバー")
        self.addToolBar(Qt.TopToolBarArea, toolbar1)

        toolbar1.addAction(self.save_proj_act)
        toolbar1.addAction(self.open_proj_act)
        toolbar1.addSeparator()
        toolbar1.addAction(self.open_act)
        toolbar1.addAction(self.save_act)
        toolbar1.addSeparator()

        self.prev_btn = QPushButton("◀ 前")
        self.prev_btn.clicked.connect(self.prev_page)
        self.next_btn = QPushButton("次 ▶")
        self.next_btn.clicked.connect(self.next_page)
        self.page_label = QLabel(" 0 / 0 ページ ")

        toolbar1.addWidget(self.prev_btn)
        toolbar1.addWidget(self.page_label)
        toolbar1.addWidget(self.next_btn)
        toolbar1.addSeparator()

        self.zoom_in_btn = QPushButton(" 🔍＋ ")
        self.zoom_in_btn.clicked.connect(lambda: self.view.scale(1.2, 1.2))
        self.zoom_out_btn = QPushButton(" 🔍－ ")
        self.zoom_out_btn.clicked.connect(lambda: self.view.scale(0.833, 0.833))
        self.zoom_reset_btn = QPushButton(" 100% ")
        self.zoom_reset_btn.clicked.connect(self.reset_zoom)

        toolbar1.addWidget(self.zoom_in_btn)
        toolbar1.addWidget(self.zoom_out_btn)
        toolbar1.addWidget(self.zoom_reset_btn)
        toolbar1.addSeparator()

        for key in ["select", "pan", "measure_length", "measure_area"]:
            if key in self.mode_actions:
                toolbar1.addAction(self.mode_actions[key])

        toolbar1.addSeparator()
        toolbar1.addAction(self.group_act)
        toolbar1.addAction(self.ungroup_act)
        toolbar1.addAction(self.delete_item_act)
        toolbar1.addAction(self.undo_act)
        toolbar1.addAction(self.redo_act)

        self.addToolBarBreak(Qt.TopToolBarArea)
        draw_toolbar = QToolBar("描画ツールバー")
        self.addToolBar(Qt.TopToolBarArea, draw_toolbar)

        draw_mode_keys = [
            "marker",
            "text",
            "rect",
            "ellipse",
            "triangle",
            "polygon",
            "line",
            "dash_line",
            "polyline",
            "arrow",
            "leader",
            "cloud",
            "stamp",
            "image",
        ]
        for key in draw_mode_keys:
            if key in self.mode_actions:
                draw_toolbar.addAction(self.mode_actions[key])

        draw_toolbar.addSeparator()
        draw_toolbar.addAction(self.stamp_manager_act)
        draw_toolbar.addAction(self.register_stamp_act)

        self.addToolBarBreak(Qt.TopToolBarArea)
        style_toolbar = QToolBar("文字・線種スタイル")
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

        style_toolbar.addWidget(QLabel(" 角度スナップ: "))
        self.snap_combo = QComboBox()
        self.snap_combo.addItems(["オフ (0°)", "15°", "45°", "90°"])
        self.snap_combo.setCurrentIndex(1)
        self.snap_combo.currentIndexChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.snap_combo)

        style_toolbar.addSeparator()

        style_toolbar.addWidget(QLabel(" フォント: "))
        self.font_combo = QFontComboBox()
        self.font_combo.currentFontChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.font_combo)

        style_toolbar.addWidget(QLabel(" サイズ: "))
        self.text_size_spin = QSpinBox()
        self.text_size_spin.setRange(8, 72)
        self.text_size_spin.setValue(14)
        self.text_size_spin.valueChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.text_size_spin)

        self.bold_btn = QPushButton(" B ")
        self.bold_btn.setCheckable(True)
        self.bold_btn.setStyleSheet("font-weight: bold;")
        self.bold_btn.clicked.connect(self.on_style_changed)
        style_toolbar.addWidget(self.bold_btn)

        self.italic_btn = QPushButton(" I ")
        self.italic_btn.setCheckable(True)
        self.italic_btn.setStyleSheet("font-style: italic;")
        self.italic_btn.clicked.connect(self.on_style_changed)
        style_toolbar.addWidget(self.italic_btn)

        style_toolbar.addWidget(QLabel(" 文字色: "))
        self.text_color_btn = QPushButton(" ■ ")
        self.text_color_btn.setStyleSheet("color: red;")
        self.text_color_btn.clicked.connect(self.choose_text_color)
        style_toolbar.addWidget(self.text_color_btn)

        style_toolbar.addSeparator()

        style_toolbar.addWidget(QLabel(" 線色/マーカー色: "))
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

        style_toolbar.addWidget(QLabel(" 線種: "))
        self.pen_style_combo = QComboBox()
        self.pen_style_combo.addItems(["実線", "破線", "点線", "1点鎖線"])
        self.pen_style_combo.currentIndexChanged.connect(self.on_style_changed)
        style_toolbar.addWidget(self.pen_style_combo)

    def _create_docks(self):
        cmd_dock = QDockWidget("コマンドライン", self)
        cmd_dock.setAllowedAreas(
            Qt.BottomDockWidgetArea | Qt.TopDockWidgetArea
        )
        cmd_dock.setFeatures(
            QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable
        )
        self.cmd_widget = CommandLineWidget(self, cmd_dock)
        cmd_dock.setWidget(self.cmd_widget)
        self.addDockWidget(Qt.BottomDockWidgetArea, cmd_dock)

        cad_dock = QDockWidget("CAD・詳細プロパティ設定", self)
        cad_dock.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )
        dock_contents = QWidget()
        layout = QVBoxLayout(dock_contents)

        # 1. 計測プロパティ
        measure_box = QGroupBox("計測プロパティ・スケール設定")
        f_m = QFormLayout(measure_box)
        self.scale_px_spin = QSpinBox()
        self.scale_px_spin.setRange(1, 10000)
        self.scale_px_spin.setValue(100)
        self.scale_px_spin.setSuffix(" px")
        self.scale_px_spin.valueChanged.connect(self.on_scale_changed)

        self.scale_val_spin = QDoubleSpinBox()
        self.scale_val_spin.setRange(0.01, 10000.0)
        self.scale_val_spin.setValue(1.0)
        self.scale_val_spin.setSuffix(" m")
        self.scale_val_spin.valueChanged.connect(self.on_scale_changed)

        f_m.addRow("画面距離:", self.scale_px_spin)
        f_m.addRow("実寸法:", self.scale_val_spin)
        layout.addWidget(measure_box)

        # 2. スタンプ / 画像 / グループ コントロール
        stamp_box = QGroupBox("スタンプ / 画像 / グループ等")
        f0 = QFormLayout(stamp_box)
        self.stamp_combo = QComboBox()
        self.stamp_combo.addItems(
            [
                "承認 {date}",
                "検印 {date}",
                "受付 {datetime}",
                "APPROVED {date}",
                "マル秘",
                "{YYYY/MM/DD}",
                "{YYYY-MM-DD HH:mm}",
                "＋ 新規スタンプ追加...",
            ]
        )
        self.stamp_combo.currentIndexChanged.connect(self.on_stamp_changed)
        self.img_ratio_spin = QSpinBox()
        self.img_ratio_spin.setRange(10, 500)
        self.img_ratio_spin.setValue(100)
        self.img_ratio_spin.setSuffix(" %")
        self.img_ratio_spin.valueChanged.connect(self.on_image_ratio_changed)
        f0.addRow("簡易文字:", self.stamp_combo)
        f0.addRow("選択要素倍率:", self.img_ratio_spin)
        layout.addWidget(stamp_box)

        # 3. 矢印プロパティ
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

        # 4. 多角形プロパティ
        poly_box = QGroupBox("多角形プロパティ")
        f4 = QFormLayout(poly_box)
        self.poly_sides_spin = QSpinBox()
        self.poly_sides_spin.setRange(3, 36)
        self.poly_sides_spin.setValue(5)
        self.poly_sides_spin.valueChanged.connect(self.on_style_changed)
        f4.addRow("頂点の数 (N角形):", self.poly_sides_spin)
        layout.addWidget(poly_box)

        # 5. ハッチングプロパティ
        hatch_box = QGroupBox("ハッチングプロパティ")
        f2 = QFormLayout(hatch_box)
        self.hatch_check = QCheckBox("ハッチングを有効にする")
        self.hatch_check.toggled.connect(self.on_style_changed)
        self.hatch_pattern_combo = QComboBox()
        self.hatch_pattern_combo.addItems(
            [
                "片方向斜線 (Single)",
                "両方向斜線 (Cross)",
                "ドット (Dots)",
                "ベタ塗り (Solid)",
            ]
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
        f2.addRow("間隔:", self.hatch_spacing_spin)
        layout.addWidget(hatch_box)

        # 6. 雲マークプロパティ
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

        scroll_area = QScrollArea()
        scroll_area.setWidget(dock_contents)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        cad_dock.setWidget(scroll_area)

        # 変形操作ドック（新規追加）
        self.transform_dock = TransformDockWidget(self)

        # レイヤー管理ドック
        layer_dock = QDockWidget("レイヤー管理", self)
        layer_dock.setAllowedAreas(
            Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea
        )
        self.layer_dock_widget = LayerDockWidget(
            self.layer_manager, self.scene, self
        )
        layer_dock.setWidget(self.layer_dock_widget)

        # 画面右側にタブ形式でまとめる
        self.addDockWidget(Qt.RightDockWidgetArea, cad_dock)
        self.addDockWidget(Qt.RightDockWidgetArea, self.transform_dock)
        self.addDockWidget(Qt.RightDockWidgetArea, layer_dock)

        self.tabifyDockWidget(cad_dock, self.transform_dock)
        self.tabifyDockWidget(self.transform_dock, layer_dock)
        cad_dock.raise_()

    def save_project(self):
        if getattr(self, "current_pdf_path", None) is None:
            QMessageBox.warning(
                self, "警告", "保存するPDFが読み込まれていません。"
            )
            return

        output_path, _ = QFileDialog.getSaveFileName(
            self, "プロジェクトを保存", "", "MyPDF Project Files (*.mypdf)"
        )
        if output_path:
            if ProjectManager.save_project(
                self.scene, self.current_pdf_path, output_path
            ):
                QMessageBox.information(
                    self,
                    "完了",
                    "プロジェクトを保存しました。\n次回このファイルを開くことで再編集可能です。",
                )
                self.log_cmd(f"プロジェクト保存: {output_path}")
            else:
                QMessageBox.critical(
                    self, "エラー", "保存に失敗しました。"
                )

    def open_project(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "プロジェクトを開く", "", "MyPDF Project Files (*.mypdf)"
        )
        if not file_path:
            return

        result = ProjectManager.load_project(file_path)
        if not result:
            QMessageBox.critical(
                self, "エラー", "プロジェクトの読み込みに失敗しました。"
            )
            return

        pdf_path, items = result
        if not os.path.exists(pdf_path):
            QMessageBox.warning(
                self,
                "警告",
                f"元の背景PDFファイルが見つかりません:\n{pdf_path}",
            )
            return

        self.pdf_handler.open_pdf(pdf_path)
        self.current_page = 0
        self.current_pdf_path = pdf_path
        self.load_current_page()

        for item in items:
            self.scene.addItem(item)
            self.scene.apply_layer_to_item(item)

        self.log_cmd(f"プロジェクトを開きました: {file_path}")

    def import_cad(self):
        if not CadConverter.is_available():
            QMessageBox.warning(
                self,
                "ライブラリ不足",
                "CAD変換には外部ライブラリが必要です。\nコマンドプロンプトで以下を実行してください:\npip install ezdxf matplotlib",
            )
            return

        file_path, _ = QFileDialog.getOpenFileName(
            self, "DXFファイルを選択", "", "CAD Files (*.dxf)"
        )
        if not file_path:
            return

        pdf_path = file_path + ".pdf"
        self.log_cmd(f"CAD変換中... しばらくお待ちください: {file_path}")
        QApplication.processEvents()

        if CadConverter.convert_dxf_to_pdf(file_path, pdf_path):
            QMessageBox.information(
                self, "完了", "CADファイルをPDFに変換しました。"
            )
            self.pdf_handler.open_pdf(pdf_path)
            self.current_page = 0
            self.current_pdf_path = pdf_path
            self.load_current_page()
            self.log_cmd(f"CAD読込完了: {pdf_path}")
        else:
            QMessageBox.critical(
                self, "エラー", "CADファイルの変換に失敗しました。"
            )

    def on_scale_changed(self):
        self.scene.scale_manager.pixels = float(self.scale_px_spin.value())
        self.scene.scale_manager.unit_value = float(self.scale_val_spin.value())
        self.log_cmd(
            f"コマンド: 縮尺を変更しました ({self.scale_px_spin.value()}px = {self.scale_val_spin.value()}m)"
        )

    def reset_zoom(self):
        self.view.resetTransform()
        self.log_cmd("コマンド: ズームリセット (100%)")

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

    def choose_text_color(self):
        color = QColorDialog.getColor(
            self.scene.text_color, self, "文字色の選択"
        )
        if color.isValid():
            self.scene.text_color = color
            self.text_color_btn.setStyleSheet(f"color: {color.name()};")
            self.on_style_changed()

    def on_stamp_changed(self):
        text = self.stamp_combo.currentText()
        if text == "＋ 新規スタンプ追加...":
            new_stamp, ok = QInputDialog.getText(
                self, "スタンプ追加", "新規スタンプの文字列を入力:"
            )
            if ok and new_stamp.strip():
                idx = self.stamp_combo.count() - 1
                self.stamp_combo.insertItem(idx, new_stamp.strip())
                self.stamp_combo.setCurrentIndex(idx)
                self.scene.stamp_type = new_stamp.strip()
            else:
                self.stamp_combo.setCurrentIndex(0)
        else:
            self.scene.stamp_type = text

    def on_image_ratio_changed(self):
        ratio = self.img_ratio_spin.value()
        self.scene.set_selected_items_scale(ratio)

    def on_style_changed(self):
        self.scene.font_family = self.font_combo.currentFont().family()
        self.scene.text_size = self.text_size_spin.value()
        self.scene.text_bold = self.bold_btn.isChecked()
        self.scene.text_italic = self.italic_btn.isChecked()

        self.scene.pen_width = self.pen_width_spin.value()
        pen_styles = [Qt.SolidLine, Qt.DashLine, Qt.DotLine, Qt.DashDotLine]
        self.scene.pen_style = pen_styles[
            self.pen_style_combo.currentIndex()
        ]

        snap_map = [0, 15, 45, 90]
        self.scene.snap_angle = snap_map[self.snap_combo.currentIndex()]

        self.scene.arrow_size = self.arrow_size_spin.value()
        shape_map = ["none", "open", "filled", "dot", "tick"]
        self.scene.start_arrow_shape = shape_map[
            self.start_arrow_combo.currentIndex()
        ]
        self.scene.end_arrow_shape = shape_map[
            self.end_arrow_combo.currentIndex()
        ]

        self.scene.hatch_enabled = self.hatch_check.isChecked()
        pat_map = ["SINGLE", "CROSS", "DOTS", "SOLID"]
        self.scene.hatch_pattern = pat_map[
            self.hatch_pattern_combo.currentIndex()
        ]
        self.scene.hatch_angle = self.hatch_angle_spin.value()
        self.scene.hatch_spacing = self.hatch_spacing_spin.value()

        self.scene.cloud_arc_length = self.cloud_arc_spin.value()
        self.scene.cloud_style = (
            "standard"
            if self.cloud_style_combo.currentIndex() == 0
            else "calligraphy"
        )

        self.scene.polygon_sides = self.poly_sides_spin.value()

        self.scene.update_selected_items_style()

    def set_drawing_mode(self, mode):
        self.scene.set_mode(mode)
        if mode in self.mode_actions:
            self.mode_actions[mode].setChecked(True)

        if mode == "select":
            self.view.setDragMode(QGraphicsView.RubberBandDrag)
        elif mode == "pan":
            self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        else:
            self.view.setDragMode(QGraphicsView.NoDrag)

        self.log_cmd(f"モード変更: {mode}")

    def open_pdf(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "PDFを選択", "", "PDF Files (*.pdf)"
        )
        if not file_path:
            return
        self.pdf_handler.open_pdf(file_path)
        self.current_page = 0
        self.current_pdf_path = file_path
        self.load_current_page()
        self.log_cmd(f"ファイル指定: {file_path}")

    def save_pdf(self):
        if not self.pdf_handler.is_open():
            return
        output_path, _ = QFileDialog.getSaveFileName(
            self, "PDFエクスポート保存", "", "PDF Files (*.pdf)"
        )
        if output_path:
            if self.storage_manager.export_pdf_with_annotations(
                self.pdf_handler, self.scene, self.current_page, output_path
            ):
                QMessageBox.information(
                    self, "保存完了", f"エクスポート完了:\n{output_path}"
                )
                self.log_cmd(f"エクスポート保存完了: {output_path}")
            else:
                QMessageBox.critical(
                    self, "エラー", "PDFの保存に失敗しました。"
                )

    def save_pdf_as(self):
        self.save_pdf()

    def print_current_view(self):
        if not self.pdf_handler.is_open():
            return
        PrintHandler.print_scene(self.scene, self)
        self.log_cmd("印刷ダイアログを呼び出しました")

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
            self.log_cmd(f"PDF結合完了: {file_path}")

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
                self.log_cmd("ページ削除実行")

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
        pdf_item.setAcceptedMouseButtons(Qt.NoButton)

        self.scene.addItem(pdf_item)
        self.scene.setSceneRect(QRectF(pixmap.rect()))

        self.reset_zoom()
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