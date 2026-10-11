from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPen
from PySide6.QtWidgets import (
    QDialog,
    QGraphicsItem,
    QGraphicsItemGroup,
    QGraphicsRectItem,
    QGraphicsTextItem,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class TableEditorDialog(QDialog):
    """表の行数・列数、サイズ指定および各セルのテキストを入力・編集する別ウィンドウ"""

    def __init__(self, rows=3, cols=3, cell_w=100, cell_h=30, table_data=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("表の作成・編集")
        self.resize(600, 450)

        layout = QVBoxLayout(self)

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
        config_layout.addWidget(QLabel("  幅:"))
        config_layout.addWidget(self.cell_w_spin)
        config_layout.addWidget(QLabel("高:"))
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

    def _on_grid_size_changed(self):
        r = self.row_spin.value()
        c = self.col_spin.value()
        self.table_widget.setRowCount(r)
        self.table_widget.setColumnCount(c)

    def _fill_empty_items(self):
        for r in range(self.table_widget.rowCount()):
            for c in range(self.table_widget.columnCount()):
                if not self.table_widget.item(r, c):
                    self.table_widget.setItem(r, c, QTableWidgetItem(""))

    def _set_table_data(self, data):
        r_cnt = len(data)
        c_cnt = len(data[0]) if r_cnt > 0 else 0
        self.row_spin.setValue(r_cnt)
        self.col_spin.setValue(c_cnt)
        self.table_widget.setRowCount(r_cnt)
        self.table_widget.setColumnCount(c_cnt)

        for r in range(r_cnt):
            for c in range(c_cnt):
                val = data[r][c] if c < len(data[r]) else ""
                self.table_widget.setItem(r, c, QTableWidgetItem(val))

    def get_table_data(self):
        r_cnt = self.table_widget.rowCount()
        c_cnt = self.table_widget.columnCount()
        data = []
        for r in range(r_cnt):
            row = []
            for c in range(c_cnt):
                item = self.table_widget.item(r, c)
                row.append(item.text() if item else "")
            data.append(row)
        return data

    def get_cell_size(self):
        """セル幅と高さを取得"""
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
        # グループ化されたアイテム内の文字等をクリックで反応させず、親である表全体にイベントを送る
        self.setHandlesChildEvents(False)

        self.table_data = table_data
        self.cell_w = cell_w
        self.cell_h = cell_h
        self.pen = pen if pen else QPen(QColor("black"), 1)
        self.font = font if font else QFont("Arial", 11)
        self.text_color = text_color if text_color else QColor("black")

        self.rebuild_table()

    def rebuild_table(self):
        """現在の行列データ・枠線・文字スタイルをもとに図形を再構築"""
        # 既存の子要素（枠線・テキスト）をすべて消去
        for child in list(self.childItems()):
            self.removeFromGroup(child)
            if self.scene():
                self.scene().removeItem(child)

        rows = len(self.table_data)
        cols = len(self.table_data[0]) if rows > 0 else 0

        for r in range(rows):
            for c in range(cols):
                # セル枠線
                rect = QGraphicsRectItem(
                    c * self.cell_w, r * self.cell_h, self.cell_w, self.cell_h
                )
                rect.setPen(self.pen)
                self.addToGroup(rect)

                # セル内文字
                txt_val = (
                    self.table_data[r][c] if c < len(self.table_data[r]) else ""
                )
                txt_item = QGraphicsTextItem(txt_val)
                txt_item.setFont(self.font)
                txt_item.setDefaultTextColor(self.text_color)
                txt_item.setPos(c * self.cell_w + 4, r * self.cell_h + 4)
                self.addToGroup(txt_item)

    def mouseDoubleClickEvent(self, event):
        """表をダブルクリックした時に作成・編集ウィンドウを開く"""
        rows = len(self.table_data)
        cols = len(self.table_data[0]) if rows > 0 else 3

        dlg = TableEditorDialog(
            rows=rows, cols=cols, cell_w=self.cell_w, cell_h=self.cell_h, table_data=self.table_data
        )
        if dlg.exec() == QDialog.Accepted:
            self.table_data = dlg.get_table_data()
            self.cell_w, self.cell_h = dlg.get_cell_size()
            
            # 再編集時に、現在のツールバーのペンの種類・太さ・色やフォントを適用する
            if self.scene():
                self.pen = self.scene().get_current_pen()
                self.font = self.scene().get_current_font()
                self.text_color = self.scene().text_color

            self.rebuild_table()

        super().mouseDoubleClickEvent(event)