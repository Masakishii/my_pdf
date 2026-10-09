from PySide6.QtCore import QObject, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QMessageBox,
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
        self.add_layer("0", QColor("red"))
        self.add_layer("注釈", QColor("blue"))

    def add_layer(self, name, color=QColor("black")):
        if name and name not in self.layers:
            self.layers[name] = Layer(name, color=color)
            self.layer_changed.emit()
            return True
        return False

    def remove_layer(self, name):
        """レイヤーの削除（最低1つは維持）"""
        if len(self.layers) <= 1:
            return False
        if name in self.layers:
            del self.layers[name]
            if self.active_layer_name == name:
                self.active_layer_name = list(self.layers.keys())[0]
            self.layer_changed.emit()
            return True
        return False

    def rename_layer(self, old_name, new_name):
        if old_name in self.layers and new_name and new_name not in self.layers:
            layer = self.layers.pop(old_name)
            layer.name = new_name
            self.layers[new_name] = layer
            if self.active_layer_name == old_name:
                self.active_layer_name = new_name
            self.layer_changed.emit()
            return True
        return False

    def set_active_layer(self, name):
        if name in self.layers:
            self.active_layer_name = name
            self.active_layer_changed.emit(name)

    def get_active_layer(self):
        return self.layers.get(
            self.active_layer_name, list(self.layers.values())[0]
        )


class LayerDockWidget(QWidget):

    def __init__(self, layer_manager, scene, parent=None):
        super().__init__(parent)
        self.layer_manager = layer_manager
        self.scene = scene

        layout = QVBoxLayout(self)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["選択", "表示", "ロック", "レイヤー名"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.Stretch
        )
        layout.addWidget(self.table)

        # レイヤー増減ボタン群
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("＋ 追加")
        self.add_btn.clicked.connect(self.add_new_layer)

        self.del_btn = QPushButton("－ 削除")
        self.del_btn.clicked.connect(self.delete_selected_layer)

        self.rename_btn = QPushButton("名前変更")
        self.rename_btn.clicked.connect(self.rename_selected_layer)

        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.del_btn)
        btn_layout.addWidget(self.rename_btn)
        layout.addLayout(btn_layout)

        self.layer_manager.layer_changed.connect(self.refresh_table)
        self.table.itemChanged.connect(self.on_item_changed)
        self.table.cellClicked.connect(self.on_cell_clicked)
        self.refresh_table()

    def refresh_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(0)

        for name, layer in self.layer_manager.layers.items():
            row = self.table.rowCount()
            self.table.insertRow(row)

            act_item = QTableWidgetItem(
                "★" if name == self.layer_manager.active_layer_name else ""
            )
            act_item.setTextAlignment(Qt.AlignCenter)
            act_item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)

            vis_item = QTableWidgetItem()
            vis_item.setCheckState(
                Qt.Checked if layer.visible else Qt.Unchecked
            )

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

    def on_cell_clicked(self, row, col):
        if col == 0:
            name = self.table.item(row, 3).text()
            self.layer_manager.set_active_layer(name)
            self.refresh_table()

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

        self.scene.update_layer_visibility_and_lock(
            name, layer.visible, layer.locked
        )

    def add_new_layer(self):
        name, ok = QInputDialog.getText(
            self, "新規レイヤー", "レイヤー名を入力:"
        )
        if ok and name.strip():
            if not self.layer_manager.add_layer(name.strip()):
                QMessageBox.warning(
                    self, "エラー", "同名のレイヤーが存在します。"
                )

    def delete_selected_layer(self):
        row = self.table.currentRow()
        if row < 0:
            return
        name = self.table.item(row, 3).text()

        if len(self.layer_manager.layers) <= 1:
            QMessageBox.warning(
                self, "警告", "レイヤーは最低1つ必要です。"
            )
            return

        reply = QMessageBox.question(
            self,
            "削除確認",
            f"レイヤー「{name}」を削除しますか？",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.layer_manager.remove_layer(name)

    def rename_selected_layer(self):
        row = self.table.currentRow()
        if row < 0:
            return
        old_name = self.table.item(row, 3).text()

        new_name, ok = QInputDialog.getText(
            self,
            "レイヤー名変更",
            "新しいレイヤー名を入力:",
            text=old_name,
        )
        if ok and new_name.strip():
            self.layer_manager.rename_layer(old_name, new_name.strip())