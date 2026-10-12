from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QActionGroup, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDockWidget,
    QDoubleSpinBox,
    QFontComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from layers import LayerDockWidget
from transform_manager import TransformDockWidget


class CommandLineWidget(QWidget):
    """画面下部に表示されるコマンド入力用パネル"""

    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main_window = main_window
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFixedHeight(75)
        self.log_text.setStyleSheet(
            "QTextEdit { background-color: #1e1e1e; color: #dcdcdc; "
            "font-family: 'Consolas', monospace; font-size: 12px; }"
        )
        layout.addWidget(self.log_text)

        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText(
            "コマンドを入力 (例: line, rect, polyline, arrow, stamp, table)..."
        )
        self.cmd_input.setStyleSheet(
            "QLineEdit { background-color: #252526; color: #ffffff; "
            "font-family: 'Consolas', monospace; font-size: 12px; padding: 2px; }"
        )
        self.cmd_input.returnPressed.connect(self.process_command)
        layout.addWidget(self.cmd_input)

    def append_log(self, text):
        self.log_text.append(text)
        self.log_text.moveCursor(QTextCursor.End)

    def process_command(self):
        cmd = self.cmd_input.text().strip().lower()
        if not cmd:
            return
        self.append_log(f"コマンド: {cmd}")
        self.cmd_input.clear()

        command_map = {
            "select": "select",
            "pan": "pan",
            "line": "line",
            "rect": "rect",
            "circle": "ellipse",
            "ellipse": "ellipse",
            "triangle": "triangle",
            "polygon": "polygon",
            "polyline": "polyline",
            "marker": "marker",
            "arrow": "arrow",
            "leader": "leader",
            "cloud": "cloud",
            "stamp": "stamp",
            "text": "text",
            "image": "image",
            "point": "point",
            "table": "table",
            "print_area": "print_area",
        }

        if cmd in command_map:
            self.main_window.set_drawing_mode(command_map[cmd])
        elif cmd in ["zoom reset", "100%"]:
            self.main_window.reset_zoom()
        elif cmd in ["save"]:
            self.main_window.save_pdf()
        elif cmd in ["open"]:
            self.main_window.open_pdf()
        elif cmd in ["undo"]:
            self.main_window.undo_stack.undo()
        elif cmd in ["redo"]:
            self.main_window.undo_stack.redo()
        elif cmd in ["delete", "del"]:
            self.main_window.delete_selected_items()
        elif cmd in ["group", "g"]:
            self.main_window.group_items()
        elif cmd in ["ungroup", "ug"]:
            self.main_window.ungroup_items()
        else:
            self.append_log(f"不明なコマンド: '{cmd}'")


def setup_ui(main_window):
    """MainWindow のメニュー、ツールバー、ドックなどのUI部品を一括構築"""
    _create_actions(main_window)
    _create_menus(main_window)
    _create_toolbars(main_window)
    _create_docks(main_window)


def _create_actions(mw):
    mw.open_proj_act = QAction("プロジェクトを開く (.mypdf)...", mw)
    mw.open_proj_act.triggered.connect(mw.open_project)
    mw.save_proj_act = QAction("プロジェクトを保存 (.mypdf)", mw)
    mw.save_proj_act.setShortcut("Ctrl+S")
    mw.save_proj_act.triggered.connect(mw.save_project)

    mw.import_cad_act = QAction("CAD (DXF) インポート...", mw)
    mw.import_cad_act.triggered.connect(mw.import_cad)
    mw.export_cad_act = QAction("CAD (DXF) エクスポート...", mw)
    mw.export_cad_act.triggered.connect(mw.export_cad)

    mw.open_act = QAction("PDFを開く...", mw)
    mw.open_act.setShortcut("Ctrl+O")
    mw.open_act.triggered.connect(mw.open_pdf)

    mw.save_act = QAction("PDFエクスポート (部分枠対応)", mw)
    mw.save_act.triggered.connect(mw.save_pdf)

    mw.print_act = QAction("印刷 (部分枠対応)...", mw)
    mw.print_act.setShortcut("Ctrl+P")
    mw.print_act.triggered.connect(mw.print_current_view)

    mw.exit_act = QAction("終了", mw)
    mw.exit_act.setShortcut("Ctrl+Q")
    mw.exit_act.triggered.connect(mw.close)

    mw.group_act = QAction("グループ化", mw)
    mw.group_act.setShortcut("Ctrl+G")
    mw.group_act.triggered.connect(mw.group_items)
    mw.ungroup_act = QAction("グループ解除", mw)
    mw.ungroup_act.setShortcut("Ctrl+Shift+G")
    mw.ungroup_act.triggered.connect(mw.ungroup_items)

    mw.mode_group = QActionGroup(mw)
    modes = [
        ("選択・移動", "select"),
        ("印刷枠指定", "print_area"),
        ("手のひら", "pan"),
        ("点", "point"),
        ("マーカー", "marker"),
        ("テキスト", "text"),
        ("表作成", "table"),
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
        ("長さ測定", "measure_length"),
        ("面積測定", "measure_area"),
    ]
    mw.mode_actions = {}
    for label, m_key in modes:
        act = QAction(label, mw)
        act.setCheckable(True)
        act.triggered.connect(lambda checked, m=m_key: mw.set_drawing_mode(m))
        mw.mode_group.addAction(act)
        mw.mode_actions[m_key] = act
    mw.mode_actions["select"].setChecked(True)

    mw.undo_act = mw.undo_stack.createUndoAction(mw, "元に戻す")
    mw.undo_act.setShortcut("Ctrl+Z")
    mw.redo_act = mw.undo_stack.createRedoAction(mw, "やり直し")
    mw.redo_act.setShortcut("Ctrl+Y")

    mw.stamp_manager_act = QAction("スタンプ一覧...", mw)
    mw.stamp_manager_act.triggered.connect(mw.open_stamp_manager)
    mw.register_stamp_act = QAction("選択物をスタンプとして登録", mw)
    mw.register_stamp_act.triggered.connect(mw.register_selected_as_stamp)


def _create_menus(mw):
    file_menu = mw.menuBar().addMenu("ファイル(&F)")
    file_menu.addAction(mw.open_proj_act)
    file_menu.addAction(mw.save_proj_act)
    file_menu.addSeparator()
    file_menu.addAction(mw.open_act)
    file_menu.addAction(mw.import_cad_act)
    file_menu.addAction(mw.export_cad_act)
    file_menu.addAction(mw.save_act)
    file_menu.addSeparator()
    file_menu.addAction(mw.print_act)
    file_menu.addSeparator()
    file_menu.addAction(mw.exit_act)

    edit_menu = mw.menuBar().addMenu("編集(&E)")
    edit_menu.addAction(mw.undo_act)
    edit_menu.addAction(mw.redo_act)
    edit_menu.addSeparator()
    edit_menu.addAction(mw.group_act)
    edit_menu.addAction(mw.ungroup_act)

    tool_menu = mw.menuBar().addMenu("ツール(&T)")
    tool_menu.addAction(mw.stamp_manager_act)
    tool_menu.addAction(mw.register_stamp_act)


def _create_toolbars(mw):
    tb1 = QToolBar("メイン")
    mw.addToolBar(Qt.TopToolBarArea, tb1)
    tb1.addAction(mw.save_proj_act)
    tb1.addAction(mw.open_proj_act)
    tb1.addSeparator()
    tb1.addAction(mw.open_act)
    tb1.addAction(mw.save_act)
    tb1.addAction(mw.print_act)
    tb1.addSeparator()

    mw.prev_btn = QPushButton("◀ 前")
    mw.prev_btn.clicked.connect(mw.prev_page)
    mw.next_btn = QPushButton("次 ▶")
    mw.next_btn.clicked.connect(mw.next_page)
    mw.page_label = QLabel(" 0 / 0 ページ ")
    tb1.addWidget(mw.prev_btn)
    tb1.addWidget(mw.page_label)
    tb1.addWidget(mw.next_btn)
    tb1.addSeparator()

    mw.zoom_in_btn = QPushButton(" 🔍＋ ")
    mw.zoom_in_btn.clicked.connect(lambda: mw.view.scale(1.2, 1.2))
    mw.zoom_out_btn = QPushButton(" 🔍－ ")
    mw.zoom_out_btn.clicked.connect(lambda: mw.view.scale(0.833, 0.833))
    mw.zoom_reset_btn = QPushButton(" 100% ")
    mw.zoom_reset_btn.clicked.connect(mw.reset_zoom)
    tb1.addWidget(mw.zoom_in_btn)
    tb1.addWidget(mw.zoom_out_btn)
    tb1.addWidget(mw.zoom_reset_btn)
    tb1.addSeparator()
    tb1.addAction(mw.undo_act)
    tb1.addAction(mw.redo_act)

    mw.addToolBarBreak()
    tb_draw = QToolBar("描画ツール")
    mw.addToolBar(Qt.TopToolBarArea, tb_draw)
    for key in [
        "select",
        "print_area",
        "pan",
        "point",
        "marker",
        "text",
        "table",
        "line",
        "polyline",
        "rect",
        "ellipse",
        "triangle",
        "polygon",
        "cloud",
        "arrow",
        "leader",
        "stamp",
    ]:
        tb_draw.addAction(mw.mode_actions[key])

    tb_draw.addSeparator()
    tb_draw.addAction(mw.stamp_manager_act)
    tb_draw.addAction(mw.register_stamp_act)

    mw.addToolBarBreak()
    st_tb = QToolBar("文字・線種・マーカースタイル")
    mw.addToolBar(Qt.TopToolBarArea, st_tb)

    # 1. スナップ＆ガイド線設定
    mw.snap_toggle = QCheckBox("位置スナップ")
    mw.snap_toggle.setChecked(True)
    mw.snap_toggle.toggled.connect(mw.on_snap_toggled)
    st_tb.addWidget(mw.snap_toggle)

    mw.guide_toggle = QCheckBox("ガイド線表示")
    mw.guide_toggle.setChecked(True)
    mw.guide_toggle.toggled.connect(mw.on_guide_toggled)
    st_tb.addWidget(mw.guide_toggle)

    st_tb.addWidget(QLabel(" 角度: "))
    mw.snap_combo = QComboBox()
    mw.snap_combo.addItems(["オフ (0°)", "15°", "45°", "90°"])
    mw.snap_combo.setCurrentIndex(1)
    mw.snap_combo.currentIndexChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.snap_combo)

    st_tb.addSeparator()

    # 2. テキスト設定
    st_tb.addWidget(QLabel(" フォント: "))
    mw.font_combo = QFontComboBox()
    mw.font_combo.currentFontChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.font_combo)

    mw.text_size_spin = QSpinBox()
    mw.text_size_spin.setRange(8, 72)
    mw.text_size_spin.setValue(14)
    mw.text_size_spin.valueChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.text_size_spin)

    mw.bold_btn = QPushButton(" B ")
    mw.bold_btn.setCheckable(True)
    mw.bold_btn.setStyleSheet("font-weight: bold;")
    mw.bold_btn.clicked.connect(mw.on_style_changed)
    st_tb.addWidget(mw.bold_btn)

    mw.italic_btn = QPushButton(" I ")
    mw.italic_btn.setCheckable(True)
    mw.italic_btn.setStyleSheet("font-style: italic;")
    mw.italic_btn.clicked.connect(mw.on_style_changed)
    st_tb.addWidget(mw.italic_btn)

    st_tb.addWidget(QLabel(" 文字色: "))
    mw.text_color_btn = QPushButton(" ■ ")
    mw.text_color_btn.setStyleSheet("color: red;")
    mw.text_color_btn.clicked.connect(mw.choose_text_color)
    st_tb.addWidget(mw.text_color_btn)

    st_tb.addSeparator()

    # 3. 線種・線色設定
    st_tb.addWidget(QLabel(" 線色: "))
    mw.pen_color_btn = QPushButton(" ■ ")
    mw.pen_color_btn.setStyleSheet("color: red;")
    mw.pen_color_btn.clicked.connect(mw.choose_pen_color)
    st_tb.addWidget(mw.pen_color_btn)

    mw.pen_width_spin = QSpinBox()
    mw.pen_width_spin.setRange(1, 20)
    mw.pen_width_spin.setValue(2)
    mw.pen_width_spin.valueChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.pen_width_spin)

    mw.pen_style_combo = QComboBox()
    mw.pen_style_combo.addItems([
        "実線",
        "破線",
        "点線",
        "1点鎖線",
        "2点鎖線",
        "センター線",
        "隠線",
        "ファントム線",
        "トラック線",
    ])
    mw.pen_style_combo.currentIndexChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.pen_style_combo)

    st_tb.addSeparator()

    # 4. マーカー設定
    st_tb.addWidget(QLabel(" マーカー: "))
    mw.marker_color_btn = QPushButton(" ■ ")
    mw.marker_color_btn.setStyleSheet("color: yellow;")
    mw.marker_color_btn.clicked.connect(mw.choose_marker_color)
    st_tb.addWidget(mw.marker_color_btn)

    mw.marker_width_spin = QSpinBox()
    mw.marker_width_spin.setRange(1, 100)
    mw.marker_width_spin.setValue(18)
    mw.marker_width_spin.setSuffix(" px")
    mw.marker_width_spin.valueChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.marker_width_spin)

    st_tb.addWidget(QLabel(" 濃度: "))
    mw.marker_alpha_spin = QSpinBox()
    mw.marker_alpha_spin.setRange(10, 100)
    mw.marker_alpha_spin.setValue(40)
    mw.marker_alpha_spin.setSuffix("%")
    mw.marker_alpha_spin.valueChanged.connect(mw.on_style_changed)
    st_tb.addWidget(mw.marker_alpha_spin)


def _create_docks(mw):
    cmd_dock = QDockWidget("コマンドライン", mw)
    cmd_dock.setAllowedAreas(Qt.BottomDockWidgetArea)
    mw.cmd_widget = CommandLineWidget(mw, cmd_dock)
    cmd_dock.setWidget(mw.cmd_widget)
    mw.addDockWidget(Qt.BottomDockWidgetArea, cmd_dock)

    cad_dock = QDockWidget("CAD詳細プロパティ", mw)
    contents = QWidget()
    layout = QVBoxLayout(contents)

    # 簡易スタンプ設定 ＆ リアルタイム・プレビュー パネル
    stamp_box = QGroupBox("簡易スタンプ設定 & プレビュー")
    f_stamp = QFormLayout(stamp_box)

    mw.stamp_preview_label = QLabel()
    mw.stamp_preview_label.setFixedHeight(70)
    mw.stamp_preview_label.setAlignment(Qt.AlignCenter)
    mw.stamp_preview_label.setStyleSheet(
        "QLabel { background-color: #ffffff; border: 1px dashed #a0a0a0; border-radius: 4px; padding: 4px; }"
    )
    layout.addWidget(mw.stamp_preview_label)

    mw.stamp_preset_combo = QComboBox()
    mw.stamp_preset_combo.addItems([
        "APPROVED {date}",
        "承認 {date}",
        "検印 {date}",
        "受付 {datetime}",
        "マル秘",
        "{YYYY/MM/DD}",
        "直接入力..."
    ])
    mw.stamp_preset_combo.currentIndexChanged.connect(mw.on_stamp_preset_changed)

    mw.stamp_text_input = QLineEdit("APPROVED {date}")
    mw.stamp_text_input.textChanged.connect(mw.on_style_changed)

    mw.stamp_border_shape_combo = QComboBox()
    mw.stamp_border_shape_combo.addItems(["長方形", "角丸長方形", "楕円 (丸)", "二重枠", "枠なし"])
    mw.stamp_border_shape_combo.currentIndexChanged.connect(mw.on_style_changed)

    # ★ 枠線の線種コンボボックスを追加
    mw.stamp_border_style_combo = QComboBox()
    mw.stamp_border_style_combo.addItems([
        "実線", "破線", "点線", "1点鎖線", "2点鎖線", "センター線", "隠線", "ファントム線"
    ])
    mw.stamp_border_style_combo.currentIndexChanged.connect(mw.on_style_changed)

    mw.stamp_border_width_spin = QSpinBox()
    mw.stamp_border_width_spin.setRange(1, 10)
    mw.stamp_border_width_spin.setValue(3)
    mw.stamp_border_width_spin.valueChanged.connect(mw.on_style_changed)

    btn_color_layout = QHBoxLayout()
    mw.stamp_text_color_btn = QPushButton("文字色 ■")
    mw.stamp_text_color_btn.setStyleSheet("color: red;")
    mw.stamp_text_color_btn.clicked.connect(mw.choose_stamp_text_color)

    mw.stamp_border_color_btn = QPushButton("枠色 ■")
    mw.stamp_border_color_btn.setStyleSheet("color: red;")
    mw.stamp_border_color_btn.clicked.connect(mw.choose_stamp_border_color)

    btn_color_layout.addWidget(mw.stamp_text_color_btn)
    btn_color_layout.addWidget(mw.stamp_border_color_btn)

    f_stamp.addRow("定型文言:", mw.stamp_preset_combo)
    f_stamp.addRow("文言編集:", mw.stamp_text_input)
    f_stamp.addRow("枠線形状:", mw.stamp_border_shape_combo)
    f_stamp.addRow("枠の線種:", mw.stamp_border_style_combo)  # 追加
    f_stamp.addRow("枠線の太さ:", mw.stamp_border_width_spin)
    f_stamp.addRow("スタンプ色:", btn_color_layout)

    layout.addWidget(stamp_box)

    # 1. 矢印＆引き出し線プロパティ
    arrow_box = QGroupBox("矢印・引き出し線プロパティ")
    f1 = QFormLayout(arrow_box)
    mw.arrow_size_spin = QSpinBox()
    mw.arrow_size_spin.setRange(5, 50)
    mw.arrow_size_spin.setValue(14)
    mw.arrow_size_spin.valueChanged.connect(mw.on_style_changed)

    mw.start_arrow_combo = QComboBox()
    mw.start_arrow_combo.addItems(
        ["なし", "V字 (Open)", "黒塗り (Filled)", "黒丸 (Dot)", "Tick (斜線)"]
    )
    mw.start_arrow_combo.currentIndexChanged.connect(mw.on_style_changed)

    mw.end_arrow_combo = QComboBox()
    mw.end_arrow_combo.addItems(
        ["なし", "V字 (Open)", "黒塗り (Filled)", "黒丸 (Dot)", "Tick (斜線)"]
    )
    mw.end_arrow_combo.setCurrentIndex(2)
    mw.end_arrow_combo.currentIndexChanged.connect(mw.on_style_changed)

    f1.addRow("矢印サイズ:", mw.arrow_size_spin)
    f1.addRow("始点形状:", mw.start_arrow_combo)
    f1.addRow("終点形状:", mw.end_arrow_combo)
    layout.addWidget(arrow_box)

    # 2. 多角形プロパティ
    poly_box = QGroupBox("多角形プロパティ")
    f4 = QFormLayout(poly_box)
    mw.poly_sides_spin = QSpinBox()
    mw.poly_sides_spin.setRange(3, 36)
    mw.poly_sides_spin.setValue(5)
    mw.poly_sides_spin.valueChanged.connect(mw.on_style_changed)
    f4.addRow("頂点の数 (N角形):", mw.poly_sides_spin)
    layout.addWidget(poly_box)

    # 3. ハッチング
    hatch_box = QGroupBox("ハッチング・塗りつぶし")
    f2 = QFormLayout(hatch_box)
    mw.hatch_check = QCheckBox("有効化")
    mw.hatch_check.toggled.connect(mw.on_style_changed)

    mw.hatch_pattern_combo = QComboBox()
    mw.hatch_pattern_combo.addItems([
        "片方向斜線",
        "両方向斜線",
        "ドット",
        "ベタ塗り",
        "水平線",
        "垂直線",
        "砂地/網目",
        "レンガ",
    ])
    mw.hatch_pattern_combo.currentIndexChanged.connect(mw.on_style_changed)

    mw.hatch_angle_spin = QSpinBox()
    mw.hatch_angle_spin.setRange(0, 360)
    mw.hatch_angle_spin.setValue(45)
    mw.hatch_angle_spin.valueChanged.connect(mw.on_style_changed)

    mw.hatch_spacing_spin = QSpinBox()
    mw.hatch_spacing_spin.setRange(4, 100)
    mw.hatch_spacing_spin.setValue(10)
    mw.hatch_spacing_spin.valueChanged.connect(mw.on_style_changed)

    f2.addRow(mw.hatch_check)
    f2.addRow("パターン:", mw.hatch_pattern_combo)
    f2.addRow("角度:", mw.hatch_angle_spin)
    f2.addRow("間隔:", mw.hatch_spacing_spin)
    layout.addWidget(hatch_box)

    # 4. 雲マーク
    cloud_box = QGroupBox("雲マークプロパティ")
    f3 = QFormLayout(cloud_box)
    mw.cloud_arc_spin = QSpinBox()
    mw.cloud_arc_spin.setRange(5, 100)
    mw.cloud_arc_spin.setValue(20)
    mw.cloud_arc_spin.valueChanged.connect(mw.on_style_changed)

    mw.cloud_invert_chk = QCheckBox("逆向きに描画")
    mw.cloud_invert_chk.toggled.connect(mw.on_style_changed)

    mw.conv_cloud_btn = QPushButton("選択図形を雲マークに変換")
    mw.conv_cloud_btn.clicked.connect(mw.scene.convert_selected_to_cloud)

    f3.addRow("弧の長さ:", mw.cloud_arc_spin)
    f3.addRow(mw.cloud_invert_chk)
    f3.addRow(mw.conv_cloud_btn)
    layout.addWidget(cloud_box)

    layout.addStretch()
    scroll = QScrollArea()
    scroll.setWidget(contents)
    scroll.setWidgetResizable(True)
    cad_dock.setWidget(scroll)

    mw.addDockWidget(Qt.RightDockWidgetArea, cad_dock)

    mw.transform_dock = TransformDockWidget(mw)
    mw.addDockWidget(Qt.RightDockWidgetArea, mw.transform_dock)

    layer_dock = QDockWidget("レイヤー管理", mw)
    mw.layer_dock_widget = LayerDockWidget(mw.layer_manager, mw.scene, mw)
    layer_dock.setWidget(mw.layer_dock_widget)
    mw.addDockWidget(Qt.RightDockWidgetArea, layer_dock)

    mw.tabifyDockWidget(cad_dock, mw.transform_dock)
    mw.tabifyDockWidget(mw.transform_dock, layer_dock)
    cad_dock.raise_()