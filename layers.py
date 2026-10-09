from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)


class Layer:

    def __init__(self, name, color=QColor("red"), visible=True, locked=False):
        self.name = name
        self.color = color
        self.visible = visible
        self.locked = locked


class LayerManager(QObject):
    layer_changed = Signal()
    active_layer_changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.layers = {}
        self.active_layer_name = "0"
        # 初期レイヤー
        self.add_layer("0", QColor("red"))
        self.add_layer("注釈", QColor("blue"))
        self.add_layer("寸法・引出し", QColor("darkGreen"))

    def add_layer(self, name, color=QColor("black")):
        if name not in self.layers:
            self.layers[name] = Layer(name, color=color)
            self.layer_changed.emit()

    def set_active_layer(self, name):
        if name in self.layers:
            self.active_layer_name = name
            self.active_layer_changed.emit(name)

    def get_active_layer(self):
        return self.layers.get(self.active_layer_name, self.layers.get("0"))


class LayerDockWidget(QWidget):
    """AutoCADスタイルのレイヤー管理パネル"""

    def __init__(self, layer_manager, scene, parent=None):
        super().__init__(parent)
        self.layer_manager = layer_manager
        self.scene = scene

        layout = QVBoxLayout(self)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["アクティブ", "表示", "ロック", "レイヤー名"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.Stretch
        )
        layout.addWidget(self.table)

        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("＋ 新規レイヤー")
        self.add_btn.clicked.connect(self.add_new_layer)
        btn_layout.addWidget(self.add_btn)
        layout.addLayout(btn_layout)

        self.layer_manager.layer_changed.connect(self.refresh_table)
        self.table.itemChanged.connect(self.on_item_changed)
        self.refresh_table()

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(0)

        for name, layer in self.layer_manager.layers.items():
            row = self.table.rowCount()
            self.table.insertRow(row)

            # アクティブ選択ラジオ風
            act_item = QTableWidgetItem("★" if name == self.layer_manager.active_layer_name else "")
            act_item.setTextAlignment(Qt.AlignCenter)
            act_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)

            # 表示チェックボックス
            vis_item = QTableWidgetItem()
            vis_item.setCheckState(
                Qt.Checked if layer.visible else Qt.Unchecked
            )

            # ロックチェックボックス
            lock_item = QTableWidgetItem()
            lock_item.setCheckState(
                Qt.Checked if layer.locked else Qt.Unchecked
            )

            name_item = QTableWidgetItem(name)
            name_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)

            self.table.setItem(row, 0, act_item)
            self.table.setItem(row, 1, vis_item)
            self.table.setItem(row, 2, lock_item)
            self.table.setItem(row, 3, name_item)

        self.table.blockSignals(False)

    def on_item_changed(self, item):
        row = item.row()
        name = self.table.item(row, 3).text()
        layer = self.layer_manager.layers.get(name)

        if not layer:
            return

        col = item.column()
        if col == 1:
            layer.visible = item.checkState() == Qt.Checked
        elif col == 2:
            layer.locked = item.checkState() == Qt.Checked

        # キャンバス上のオブジェクトの表示・ロックを反映
        self.scene.update_layer_visibility_and_lock(
            name, layer.visible, layer.locked
        )

    def mousePressEvent(self, event):
        super().mousePressEvent(event)

    def add_new_layer(self):
        from PySide6.QtWidgets import QInputDialog

        name, ok = QInputDialog.getText(
            self, "新規レイヤー", "レイヤー名を入力:"
        )
        if ok and name.strip():
            self.layer_manager.add_layer(name.strip())