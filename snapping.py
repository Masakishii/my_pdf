import math
from PySide6.QtCore import QPointF, Qt, QLineF
from PySide6.QtGui import QPen, QColor
from PySide6.QtWidgets import QGraphicsLineItem

class SnapManager:
    def __init__(self, scene):
        self.scene = scene
        self.snap_radius = 15
        self.guide_lines = []
        self.enabled = True

    def clear_guides(self):
        for g in self.guide_lines:
            if g.scene():
                self.scene.removeItem(g)
        self.guide_lines.clear()

    def calculate_snap(self, mouse_pos, active_start_point=None, poly_points=None):
        self.clear_guides()
        if not self.enabled:
            return mouse_pos

        best_snap = mouse_pos
        min_dist = self.snap_radius

        # 1. オブジェクトスナップ（端点・中心点・角）
        for item in self.scene.items():
            # 背景やガイド線自身はスナップ除外
            if item.zValue() == -1 or getattr(item, '_is_guide', False):
                continue
            
            rect = item.sceneBoundingRect()
            pts = [
                rect.topLeft(), rect.topRight(), rect.bottomLeft(), rect.bottomRight(),
                rect.center(),
                QPointF(rect.center().x(), rect.top()), QPointF(rect.center().x(), rect.bottom()),
                QPointF(rect.left(), rect.center().y()), QPointF(rect.right(), rect.center().y())
            ]
            for p in pts:
                d = math.hypot(p.x() - mouse_pos.x(), p.y() - mouse_pos.y())
                if d < min_dist:
                    min_dist = d
                    best_snap = p

        # 2. ガイドライン・トラッキング（直交スナップ）
        pts_to_check = []
        if active_start_point:
            pts_to_check.append(active_start_point)
        if poly_points and len(poly_points) > 0:
            pts_to_check.append(poly_points[0]) # 連続線の始点

        for pt in pts_to_check:
            dx = abs(mouse_pos.x() - pt.x())
            dy = abs(mouse_pos.y() - pt.y())

            if dx < self.snap_radius:
                best_snap = QPointF(pt.x(), best_snap.y())
                self._draw_guide(QPointF(pt.x(), -9999), QPointF(pt.x(), 9999))
            if dy < self.snap_radius:
                best_snap = QPointF(best_snap.x(), pt.y())
                self._draw_guide(QPointF(-9999, pt.y()), QPointF(9999, pt.y()))

        return best_snap

    def _draw_guide(self, p1, p2):
        line = QGraphicsLineItem(QLineF(p1, p2))
        pen = QPen(QColor(255, 0, 255, 150), 1, Qt.DashLine) # ピンク色のガイド線
        line.setPen(pen)
        line.setZValue(9999)
        line._is_guide = True # スナップ対象から除外するためのフラグ
        self.scene.addItem(line)
        self.guide_lines.append(line)