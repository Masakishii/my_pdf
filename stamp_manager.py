import os
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)


class StampManagerDialog(QDialog):
    """スタンプテンプレート一覧・選択ダイアログ"""

    def __init__(self, stamp_dir, parent=None):
        super().__init__(parent)
        self.setWindowTitle("スタンプのテンプレート")
        self.resize(780, 580)
        self.stamp_dir = stamp_dir
        self.selected_stamp_path = None

        os.makedirs(self.stamp_dir, exist_ok=True)

        layout = QVBoxLayout(self)

        # 1. ツールバー
        btn_layout = QHBoxLayout()

        self.add_btn = QPushButton("＋ 画像から登録")
        self.add_btn.clicked.connect(self.add_stamp_from_file)

        self.rename_btn = QPushButton("名前の変更")
        self.rename_btn.clicked.connect(self.rename_stamp)

        self.del_btn = QPushButton("削除")
        self.del_btn.clicked.connect(self.delete_stamp)

        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.rename_btn)
        btn_layout.addWidget(self.del_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # 2. サムネイル一覧
        self.list_widget = QListWidget()
        self.list_widget.setViewMode(QListWidget.IconMode)
        self.list_widget.setIconSize(QSize(130, 130))
        self.list_widget.setGridSize(QSize(160, 170))
        self.list_widget.setResizeMode(QListWidget.Adjust)
        self.list_widget.setMovement(QListWidget.Static)
        self.list_widget.setStyleSheet(
            "QListWidget { background-color: #2b2b2b; color: #ffffff; border: 1px solid #444; }"
            "QListWidget::item { border: 1px solid #3a3a3a; margin: 4px; border-radius: 4px; }"
            "QListWidget::item:selected { background-color: #1e4e79; border: 2px solid #007acc; }"
        )
        layout.addWidget(self.list_widget)

        # 3. 下部ボタン
        bottom_layout = QHBoxLayout()
        bottom_layout.addStretch()

        self.ok_btn = QPushButton("OK (配置)")
        self.ok_btn.clicked.connect(self.accept_selection)
        self.cancel_btn = QPushButton("キャンセル")
        self.cancel_btn.clicked.connect(self.reject)

        bottom_layout.addWidget(self.ok_btn)
        bottom_layout.addWidget(self.cancel_btn)
        layout.addLayout(bottom_layout)

        self.reload_stamps()

    def reload_stamps(self):
        self.list_widget.clear()
        if not os.path.exists(self.stamp_dir):
            return

        for fname in sorted(os.listdir(self.stamp_dir)):
            if fname.lower().endswith((".png", ".jpg", ".jpeg")):
                path = os.path.join(self.stamp_dir, fname)
                pixmap = QPixmap(path)
                title = os.path.splitext(fname)[0]

                item = QListWidgetItem(QIcon(pixmap), title)
                item.setData(Qt.UserRole, path)
                self.list_widget.addItem(item)

    def accept_selection(self):
        item = self.list_widget.currentItem()
        if item:
            self.selected_stamp_path = item.data(Qt.UserRole)
            self.accept()
        else:
            QMessageBox.information(
                self, "選択", "使用するスタンプを選択してください。"
            )

    def add_stamp_from_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "スタンプ画像を選択", "", "Image Files (*.png *.jpg *.jpeg)"
        )
        if file_path:
            name, ok = QInputDialog.getText(
                self, "スタンプ名", "テンプレート名を入力:"
            )
            if ok and name.strip():
                save_path = os.path.join(self.stamp_dir, f"{name.strip()}.png")
                pixmap = QPixmap(file_path)
                pixmap.save(save_path, "PNG")
                self.reload_stamps()

    def rename_stamp(self):
        item = self.list_widget.currentItem()
        if not item:
            return
        old_path = item.data(Qt.UserRole)
        old_name = item.text()

        new_name, ok = QInputDialog.getText(
            self, "名前の変更", "新しいテンプレート名:", text=old_name
        )
        if ok and new_name.strip():
            new_path = os.path.join(self.stamp_dir, f"{new_name.strip()}.png")
            if os.path.exists(old_path):
                os.rename(old_path, new_path)
                self.reload_stamps()

    def delete_stamp(self):
        item = self.list_widget.currentItem()
        if not item:
            return
        path = item.data(Qt.UserRole)
        if (
            QMessageBox.question(
                self, "確認", f"スタンプ「{item.text()}」を削除しますか？"
            )
            == QMessageBox.Yes
        ):
            if os.path.exists(path):
                os.remove(path)
                self.reload_stamps()