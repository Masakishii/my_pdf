from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPen, QBrush, QTextOption
from PySide6.QtWidgets import (
    QDialog, QGraphicsItem, QGraphicsItemGroup, QGraphicsRectItem,
    QGraphicsTextItem, QGraphicsLineItem, QHBoxLayout, QLabel,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QComboBox, QColorDialog
)


class TableEditorDialog(QDialog):
    """表の行数・列数、サイズ指定および各セルのスタイル（色・罫線・配置）を編集する別ウィンドウ"""

    def __init__(self, rows=3, cols=3, cell_w=100, cell_h=30, table_data=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("高度な表の作成・編集")
        self.resize(750, 500)

        layout = QVBoxLayout(self)

        # ---------------- ツールバー設定 ----------------
        toolbar_layout = QVBoxLayout()
        
        # 1段目: 配置、色、文字サイズ
        h1 = QHBoxLayout()
        self.align_combo = QComboBox()
        self.align_combo.addItems(["左揃え", "中央揃え", "右揃え"])
        self.align_combo.currentIndexChanged.connect(self._apply_align)
        
        self.bg_color_btn = QPushButton("背景色")
        self.bg_color_btn.clicked.connect(self._apply_bg_color)
        self.fg_color_btn = QPushButton("文字色")
        self.fg_color_btn.clicked.connect(self._apply_fg_color)
        
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 72)
        self.font_size_spin.setValue(11)
        self.font_size_btn = QPushButton("サイズ適用")
        self.font_size_btn.clicked.connect(self._apply_font_size)
        
        h1.addWidget(QLabel("文字配置:"))
        h1.addWidget(self.align_combo)
        h1.addWidget(QLabel("  |  色:"))
        h1.addWidget(self.bg_color_btn)
        h1.addWidget(self.fg_color_btn)
        h1.addWidget(QLabel("  |  文字サイズ:"))
        h1.addWidget(self.font_size_spin)
        h1.addWidget(self.font_size_btn)
        h1.addStretch()
        toolbar_layout.addLayout(h1)
        
        # 2段目: 罫線（枠線）設定
        h2 = QHBoxLayout()
        self.border_style_combo = QComboBox()
        self.border_style_combo.addItems(["デフォルト", "実線", "破線", "二重線", "なし"])
        
        self.border_top_btn = QPushButton("上")
        self.border_top_btn.clicked.connect(lambda: self._apply_border("top"))
        self.border_bottom_btn = QPushButton("下")
        self.border_bottom_btn.clicked.connect(lambda: self._apply_border("bottom"))
        self.border_left_btn = QPushButton("左")
        self.border_left_btn.clicked.connect(lambda: self._apply_border("left"))
        self.border_right_btn = QPushButton("右")
        self.border_right_btn.clicked.connect(lambda: self._apply_border("right"))
        self.border_all_btn = QPushButton("外枠すべて")
        self.border_all_btn.clicked.connect(lambda: self._apply_border("all"))

        h2.addWidget(QLabel("選択セルの罫線:"))
        h2.addWidget(self.border_style_combo)
        h2.addWidget(self.border_top_btn)
        h2.addWidget(self.border_bottom_btn)
        h2.addWidget(self.border_left_btn)
        h2.addWidget(self.border_right_btn)
        h2.addWidget(self.border_all_btn)
        h2.addStretch()
        toolbar_layout.addLayout(h2)

        layout.addLayout(toolbar_layout)
        # ------------------------------------------------

        # 行・列数、セルサイズの指定コントロール
        config_layout = QHBoxLayout()
        self.row_spin = QSpinBox()
        self.row_spin.setRange(1, 50)
        self.row_spin.setValue(rows)
        self.row_spin.valueChanged.connect(self._on_grid_size_changed)

        self.col_spin = QSpinBox()
        self.col_spin.setRange(1, 20)
        self.col_spin.setValue(cols)
        self.col_spin.valueChanged.connect(self._on_grid_size_changed)

        self.cell_w_spin = QSpinBox()
        self.cell_w_spin.setRange(10, 1000)
        self.cell_w_spin.setValue(cell_w)
        self.cell_w_spin.setSuffix(" px")

        self.cell_h_spin = QSpinBox()
        self.cell_h_spin.setRange(10, 1000)
        self.cell_h_spin.setValue(cell_h)
        self.cell_h_spin.setSuffix(" px")

        config_layout.addWidget(QLabel("行:"))
        config_layout.addWidget(self.row_spin)
        config_layout.addWidget(QLabel("列:"))
        config_layout.addWidget(self.col_spin)
        config_layout.addWidget(QLabel("  セル幅:"))
        config_layout.addWidget(self.cell_w_spin)
        config_layout.addWidget(QLabel("高さ:"))
        config_layout.addWidget(self.cell_h_spin)
        config_layout.addStretch()
        
        layout.addLayout(config_layout)

        # セル入力グリッドテーブル
        self.table_widget = QTableWidget(rows, cols)
        layout.addWidget(self.table_widget)

        if table_data:
            self._set_table_data(table_data)
        else:
            self._fill_empty_items()

        # OK / キャンセルボタン
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.ok_btn = QPushButton("OK (適用)")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("キャンセル")
        self.cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.ok_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)

    def _get_item_data(self, item):
        d = item.data(Qt.UserRole)
        if not d or not isinstance(d, dict):
            d = {
                "align": Qt.AlignLeft,
                "bg_color": None,
                "fg_color": None,
                "font_size": None,
                "border": {"top": "default", "bottom": "default", "left": "default", "right": "default"}
            }
        return d

    def _set_item_data(self, item, data):
        item.setData(Qt.UserRole, data)

    def _apply_align(self):
        idx = self.align_combo.currentIndex()
        alignments = [Qt.AlignLeft, Qt.AlignCenter, Qt.AlignRight]
        align = alignments[idx]
        for item in self.table_widget.selectedItems():
            data = self._get_item_data(item)
            data["align"] = align
            self._set_item_data(item, data)
            item.setTextAlignment(align | Qt.AlignVCenter)

    def _apply_bg_color(self):
        c = QColorDialog.getColor()
        if c.isValid():
            for item in self.table_widget.selectedItems():
                data = self._get_item_data(item)
                data["bg_color"] = c.name()
                self._set_item_data(item, data)
                item.setBackground(QBrush(c))
                
    def _apply_fg_color(self):
        c = QColorDialog.getColor()
        if c.isValid():
            for item in self.table_widget.selectedItems():
                data = self._get_item_data(item)
                data["fg_color"] = c.name()
                self._set_item_data(item, data)
                item.setForeground(QBrush(c))
                
    def _apply_font_size(self):
        size = self.font_size_spin.value()
        for item in self.table_widget.selectedItems():
            data = self._get_item_data(item)
            data["font_size"] = size
            self._set_item_data(item, data)
            f = item.font()
            f.setPointSize(size)
            item.setFont(f)

    def _apply_border(self, edge):
        idx = self.border_style_combo.currentIndex()
        styles = ["default", "solid", "dash", "double", "none"]
        style = styles[idx]
        for item in self.table_widget.selectedItems():
            data = self._get_item_data(item)
            if edge == "all":
                for e in ["top", "bottom", "left", "right"]:
                    data["border"][e] = style
            else:
                data["border"][edge] = style
            self._set_item_data(item, data)

    def _on_grid_size_changed(self):
        r = self.row_spin.value()
        c = self.col_spin.value()
        self.table_widget.setRowCount(r)
        self.table_widget.setColumnCount(c)
        self._fill_empty_items()

    def _fill_empty_items(self):
        for r in range(self.table_widget.rowCount()):
            for c in range(self.table_widget.columnCount()):
                if not self.table_widget.item(r, c):
                    item = QTableWidgetItem("")
                    self._set_item_data(item, self._get_item_data(item))
                    self.table_widget.setItem(r, c, item)

    def _set_table_data(self, data):
        r_cnt = len(data)
        c_cnt = len(data[0]) if r_cnt > 0 else 0
        self.row_spin.setValue(r_cnt)
        self.col_spin.setValue(c_cnt)
        self.table_widget.setRowCount(r_cnt)
        self.table_widget.setColumnCount(c_cnt)

        for r in range(r_cnt):
            for c in range(c_cnt):
                cell_val = data[r][c] if c < len(data[r]) else ""
                if isinstance(cell_val, dict):
                    item = QTableWidgetItem(cell_val.get("text", ""))
                    self._set_item_data(item, cell_val)
                    
                    item.setTextAlignment(cell_val.get("align", Qt.AlignLeft) | Qt.AlignVCenter)
                    if cell_val.get("bg_color"):
                        item.setBackground(QBrush(QColor(cell_val["bg_color"])))
                    if cell_val.get("fg_color"):
                        item.setForeground(QBrush(QColor(cell_val["fg_color"])))
                    if cell_val.get("font_size"):
                        f = item.font()
                        f.setPointSize(cell_val["font_size"])
                        item.setFont(f)
                else:
                    item = QTableWidgetItem(str(cell_val))
                    self._set_item_data(item, self._get_item_data(item))
                
                self.table_widget.setItem(r, c, item)

    def get_table_data(self):
        r_cnt = self.table_widget.rowCount()
        c_cnt = self.table_widget.columnCount()
        data = []
        for r in range(r_cnt):
            row = []
            for c in range(c_cnt):
                item = self.table_widget.item(r, c)
                if item:
                    cell_data = self._get_item_data(item)
                    cell_data["text"] = item.text()
                    row.append(cell_data)
                else:
                    row.append({"text": "", "align": Qt.AlignLeft, "bg_color": None, "fg_color": None, "font_size": None, "border": {"top": "default", "bottom": "default", "left": "default", "right": "default"}})
            data.append(row)
        return data

    def get_cell_size(self):
        return self.cell_w_spin.value(), self.cell_h_spin.value()


class CustomTableGraphicsItem(QGraphicsItemGroup):
    """キャンバス上に描画される表オブジェクト（ダブルクリックで別ウィンドウ編集可能）"""

    def __init__(
        self,
        table_data,
        cell_w=100,
        cell_h=30,
        pen=None,
        font=None,
        text_color=None,
        parent=None,
    ):
        super().__init__(parent)
        self.setFlags(
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        self.setHandlesChildEvents(False)

        self.table_data = table_data
        self.cell_w = cell_w
        self.cell_h = cell_h
        self.pen = pen if pen else QPen(QColor("black"), 1)
        self.font = font if font else QFont("Arial", 11)
        self.text_color = text_color if text_color else QColor("black")

        self.rebuild_table()

    def rebuild_table(self):
        # 既存の子要素を消去
        for child in list(self.childItems()):
            self.removeFromGroup(child)
            if self.scene():
                self.scene().removeItem(child)

        rows = len(self.table_data)
        cols = len(self.table_data[0]) if rows > 0 else 0

        for r in range(rows):
            for c in range(cols):
                cell = self.table_data[r][c] if c < len(self.table_data[r]) else {}
                if isinstance(cell, str):
                    cell = {"text": cell, "border": {}}
                    
                x = c * self.cell_w
                y = r * self.cell_h
                
                # 1. 背景色の描画
                bg_color = cell.get("bg_color")
                if bg_color:
                    bg_rect = QGraphicsRectItem(x, y, self.cell_w, self.cell_h)
                    bg_rect.setBrush(QBrush(QColor(bg_color)))
                    bg_rect.setPen(Qt.NoPen)
                    self.addToGroup(bg_rect)

                # 2. テキストの描画
                text = cell.get("text", "")
                txt_item = QGraphicsTextItem(text)
                
                f = QFont(self.font)
                font_size = cell.get("font_size")
                if font_size:
                    f.setPointSize(font_size)
                txt_item.setFont(f)
                
                fg_color = cell.get("fg_color")
                if fg_color:
                    txt_item.setDefaultTextColor(QColor(fg_color))
                else:
                    txt_item.setDefaultTextColor(self.text_color)
                
                txt_item.setTextWidth(self.cell_w)
                align = cell.get("align", Qt.AlignLeft)
                option = QTextOption()
                option.setAlignment(Qt.AlignmentFlag(align))
                txt_item.document().setDefaultTextOption(option)
                
                br = txt_item.boundingRect()
                txt_item.setPos(x, y + max(0, (self.cell_h - br.height()) / 2))
                self.addToGroup(txt_item)

                # 3. 罫線の描画
                border = cell.get("border", {})
                b_top = border.get("top", "default")
                b_bottom = border.get("bottom", "default")
                b_left = border.get("left", "default")
                b_right = border.get("right", "default")
                
                self._draw_border(x, y, x + self.cell_w, y, b_top)
                self._draw_border(x, y + self.cell_h, x + self.cell_w, y + self.cell_h, b_bottom)
                self._draw_border(x, y, x, y + self.cell_h, b_left)
                self._draw_border(x + self.cell_w, y, x + self.cell_w, y + self.cell_h, b_right)

    def _draw_border(self, x1, y1, x2, y2, style):
        if style == "none":
            return
            
        pen = QPen(self.pen)
        if style == "dash":
            pen.setStyle(Qt.DashLine)
        elif style == "solid":
            pen.setStyle(Qt.SolidLine)
            
        if style == "double":
            offset = 1.5
            p = QPen(self.pen.color(), max(1, self.pen.width() - 1))
            if y1 == y2: # 水平
                l1 = QGraphicsLineItem(x1, y1 - offset, x2, y2 - offset)
                l2 = QGraphicsLineItem(x1, y1 + offset, x2, y2 + offset)
            else: # 垂直
                l1 = QGraphicsLineItem(x1 - offset, y1, x2 - offset, y2)
                l2 = QGraphicsLineItem(x1 + offset, y1, x2 + offset, y2)
            l1.setPen(p)
            l2.setPen(p)
            self.addToGroup(l1)
            self.addToGroup(l2)
        else:
            line = QGraphicsLineItem(x1, y1, x2, y2)
            line.setPen(pen)
            self.addToGroup(line)

    def mouseDoubleClickEvent(self, event):
        rows = len(self.table_data)
        cols = len(self.table_data[0]) if rows > 0 else 3

        dlg = TableEditorDialog(
            rows=rows, cols=cols, cell_w=self.cell_w, cell_h=self.cell_h, table_data=self.table_data
        )
        if dlg.exec() == QDialog.Accepted:
            self.table_data = dlg.get_table_data()
            self.cell_w, self.cell_h = dlg.get_cell_size()
            
            if self.scene():
                self.pen = self.scene().get_current_pen()
                self.font = self.scene().get_current_font()
                self.text_color = self.scene().text_color

            self.rebuild_table()

        super().mouseDoubleClickEvent(event)