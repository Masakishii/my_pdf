import copy
from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import (
    QDockWidget,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from project_manager import ProjectManager


class TransformManager:
    """変形・複製処理のコアロジッククラス"""

    _clipboard = []

    @classmethod
    def copy_selected_items(cls, scene):
        """選択中のオブジェクト（単体・複数一括）をクリップボードに保存"""
        selected = scene.selectedItems()
        if not selected:
            return 0

        cls._clipboard = []
        for item in selected:
            data = ProjectManager._serialize_item(item)
            if data:
                cls._clipboard.append(data)
        return len(cls._clipboard)

    @classmethod
    def paste_items(cls, scene, offset=QPointF(20, 20)):
        """クリップボードのオブジェクト群を貼り付け"""
        if not cls._clipboard:
            return []

        pasted_items = []
        scene.clearSelection()

        for data in cls._clipboard:
            new_data = copy.deepcopy(data)
            new_data["pos"][0] += offset.x()
            new_data["pos"][1] += offset.y()

            item = ProjectManager._deserialize_item(new_data)
            if item:
                scene.addItem(item)
                scene.apply_layer_to_item(item)
                item.setSelected(True)
                pasted_items.append(item)
                scene.add_undo_command(item, "オブジェクト貼り付け")

        return pasted_items

    @classmethod
    def duplicate_selected_items(cls, scene, offset=QPointF(20, 20)):
        """選択オブジェクトを一括複製"""
        count = cls.copy_selected_items(scene)
        if count > 0:
            return cls.paste_items(scene, offset=offset)
        return []

    @staticmethod
    def rotate_selected_items(scene, angle_degrees, relative=True):
        """選択オブジェクトを中心基準で回転（絶対指定・相対指定対応）"""
        selected = scene.selectedItems()
        for item in selected:
            center = item.boundingRect().center()
            item.setTransformOriginPoint(center)
            if relative:
                item.setRotation((item.rotation() + angle_degrees) % 360)
            else:
                item.setRotation(angle_degrees % 360)

    @staticmethod
    def mirror_selected_items(scene, horizontal=True, vertical=False):
        """選択オブジェクトのミラー反転"""
        selected = scene.selectedItems()
        for item in selected:
            center = item.boundingRect().center()
            item.setTransformOriginPoint(center)

            t = item.transform()
            sx = -1.0 if horizontal else 1.0
            sy = -1.0 if vertical else 1.0
            t.scale(sx, sy)
            item.setTransform(t)

    @classmethod
    def rotate_copy_selected(cls, scene, angle_degrees, offset=QPointF(0, 0)):
        """回転複写（複製して指定角度回転）"""
        cls.copy_selected_items(scene)
        pasted = cls.paste_items(scene, offset=offset)
        if pasted:
            for item in pasted:
                center = item.boundingRect().center()
                item.setTransformOriginPoint(center)
                item.setRotation((item.rotation() + angle_degrees) % 360)

    @classmethod
    def mirror_copy_selected(
        cls, scene, horizontal=True, vertical=False, offset=QPointF(0, 0)
    ):
        """ミラー複写（複製して左右/上下反転）"""
        cls.copy_selected_items(scene)
        pasted = cls.paste_items(scene, offset=offset)
        if pasted:
            for item in pasted:
                center = item.boundingRect().center()
                item.setTransformOriginPoint(center)
                t = item.transform()
                sx = -1.0 if horizontal else 1.0
                sy = -1.0 if vertical else 1.0
                t.scale(sx, sy)
                item.setTransform(t)


class TransformDockWidget(QDockWidget):
    """変形・回転・ミラー専用操作パネル"""

    def __init__(self, main_window, parent=None):
        super().__init__("変形・ミラー・複写設定", parent)
        self.main_window = main_window
        self.scene = main_window.scene

        self.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)

        contents = QWidget()
        layout = QVBoxLayout(contents)

        # 1. クリップボード・複製操作
        clip_box = QGroupBox("クリップボード・複製")
        f_clip = QHBoxLayout(clip_box)
        self.copy_btn = QPushButton("コピー (Ctrl+C)")
        self.copy_btn.clicked.connect(self._on_copy)
        self.paste_btn = QPushButton("貼り付け (Ctrl+V)")
        self.paste_btn.clicked.connect(self._on_paste)
        self.dup_btn = QPushButton("複製 (Ctrl+D)")
        self.dup_btn.clicked.connect(self._on_duplicate)

        f_clip.addWidget(self.copy_btn)
        f_clip.addWidget(self.paste_btn)
        f_clip.addWidget(self.dup_btn)
        layout.addWidget(clip_box)

        # 2. 回転コントロール (自由指定 + 15度単位ステップ)
        rot_box = QGroupBox("回転操作")
        f_rot = QVBoxLayout(rot_box)

        # 自由角度指定
        free_layout = QHBoxLayout()
        free_layout.addWidget(QLabel("角度指定:"))
        self.angle_spin = QSpinBox()
        self.angle_spin.setRange(-360, 360)
        self.angle_spin.setValue(45)
        self.angle_spin.setSuffix("°")
        self.rot_apply_btn = QPushButton("指定角に回転")
        self.rot_apply_btn.clicked.connect(self._on_rotate_absolute)

        free_layout.addWidget(self.angle_spin)
        free_layout.addWidget(self.rot_apply_btn)
        f_rot.addLayout(free_layout)

        # ステップ回転ボタン (15度単位・90度)
        step_layout = QHBoxLayout()
        self.rot_ccw15_btn = QPushButton("↺ -15°")
        self.rot_ccw15_btn.clicked.connect(lambda: self._on_rotate_relative(-15))
        self.rot_cw15_btn = QPushButton("↻ +15°")
        self.rot_cw15_btn.clicked.connect(lambda: self._on_rotate_relative(15))
        self.rot_cw90_btn = QPushButton("↻ +90°")
        self.rot_cw90_btn.clicked.connect(lambda: self._on_rotate_relative(90))

        step_layout.addWidget(self.rot_ccw15_btn)
        step_layout.addWidget(self.rot_cw15_btn)
        step_layout.addWidget(self.rot_cw90_btn)
        f_rot.addLayout(step_layout)
        layout.addWidget(rot_box)

        # 3. ミラー反転操作
        mirror_box = QGroupBox("ミラー (鏡像反転)")
        f_mir = QHBoxLayout(mirror_box)
        self.mir_h_btn = QPushButton("↔ 左右ミラー")
        self.mir_h_btn.clicked.connect(
            lambda: TransformManager.mirror_selected_items(
                self.main_window.scene, horizontal=True, vertical=False
            )
        )
        self.mir_v_btn = QPushButton("↕ 上下ミラー")
        self.mir_v_btn.clicked.connect(
            lambda: TransformManager.mirror_selected_items(
                self.main_window.scene, horizontal=False, vertical=True
            )
        )
        f_mir.addWidget(self.mir_h_btn)
        f_mir.addWidget(self.mir_v_btn)
        layout.addWidget(mirror_box)

        # 4. 回転複写・ミラー複写
        copy_trans_box = QGroupBox("高度な複写 (回転・ミラー複写)")
        f_ct = QVBoxLayout(copy_trans_box)

        self.rot_copy_btn = QPushButton("🌀 指定角度で回転複写")
        self.rot_copy_btn.clicked.connect(self._on_rotate_copy)

        mir_copy_layout = QHBoxLayout()
        self.mir_h_copy_btn = QPushButton("↔ 左右ミラー複写")
        self.mir_h_copy_btn.clicked.connect(
            lambda: TransformManager.mirror_copy_selected(
                self.main_window.scene, horizontal=True, vertical=False
            )
        )
        self.mir_v_copy_btn = QPushButton("↕ 上下ミラー複写")
        self.mir_v_copy_btn.clicked.connect(
            lambda: TransformManager.mirror_copy_selected(
                self.main_window.scene, horizontal=False, vertical=True
            )
        )
        mir_copy_layout.addWidget(self.mir_h_copy_btn)
        mir_copy_layout.addWidget(self.mir_v_copy_btn)

        f_ct.addWidget(self.rot_copy_btn)
        f_ct.addLayout(mir_copy_layout)
        layout.addWidget(copy_trans_box)

        layout.addStretch()
        self.setWidget(contents)

    def _on_copy(self):
        cnt = TransformManager.copy_selected_items(self.main_window.scene)
        self.main_window.log_cmd(f"{cnt} 個の要素をコピーしました")

    def _on_paste(self):
        pasted = TransformManager.paste_items(self.main_window.scene)
        self.main_window.log_cmd(f"{len(pasted)} 個の要素を貼り付けました")

    def _on_duplicate(self):
        dups = TransformManager.duplicate_selected_items(self.main_window.scene)
        self.main_window.log_cmd(f"{len(dups)} 個の要素を複製しました")

    def _on_rotate_relative(self, angle):
        TransformManager.rotate_selected_items(
            self.main_window.scene, angle, relative=True
        )
        self.main_window.log_cmd(f"選択要素を {angle}° 回転しました")

    def _on_rotate_absolute(self):
        angle = self.angle_spin.value()
        TransformManager.rotate_selected_items(
            self.main_window.scene, angle, relative=False
        )
        self.main_window.log_cmd(f"選択要素の角度を {angle}° に設定しました")

    def _on_rotate_copy(self):
        angle = self.angle_spin.value()
        TransformManager.rotate_copy_selected(self.main_window.scene, angle)
        self.main_window.log_cmd(f"選択要素を {angle}° で回転複写しました")