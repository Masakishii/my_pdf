import math
from PySide6.QtCore import QPointF, QLineF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsLineItem


class SnapManager:
    """角・端点・中点・中心点へのピタッと吸着＆アライメントガイド線表示クラス"""

    def __init__(self, scene):
        self.scene = scene
        self.snap_radius = 12  # 吸着感度（ピクセル）
        self.guide_lines = []
        self.enabled = True       # 位置スナップ自体の有効/無効
        self.show_guides = True   # ガイド線（ピンク点線）表示の有効/無効

    def clear_guides(self):
        """表示中の補助線（ピンク点線）を消去"""
        for g in self.guide_lines:
            if g.scene():
                self.scene.removeItem(g)
        self.guide_lines.clear()

    def calculate_snap(self, mouse_pos, active_start_point=None, poly_points=None):
        self.clear_guides()
        if not self.enabled:
            return mouse_pos

        best_snap = QPointF(mouse_pos)
        min_dist = self.snap_radius

        # キャンバス上の全オブジェクトからスナップ候補点（角・端点・中点・中心点）を収集
        candidate_points = []

        if active_start_point:
            candidate_points.append(active_start_point)
        if poly_points:
            candidate_points.extend(poly_points)

        for item in self.scene.items():
            if (
                item.zValue() == -1
                or getattr(item, "_is_guide", False)
                or not item.isVisible()
            ):
                continue

            rect = item.sceneBoundingRect()
            if rect.isEmpty():
                continue

            tl = rect.topLeft()
            tr = rect.topRight()
            bl = rect.bottomLeft()
            br = rect.bottomRight()
            center = rect.center()

            top_mid = QPointF(center.x(), rect.top())
            bot_mid = QPointF(center.x(), rect.bottom())
            left_mid = QPointF(rect.left(), center.y())
            right_mid = QPointF(rect.right(), center.y())

            item_pts = [tl, tr, bl, br, center, top_mid, bot_mid, left_mid, right_mid]
            candidate_points.extend(item_pts)

        # 1. 点そのものへの2D直接吸着（最優先）
        snapped_directly = False
        for pt in candidate_points:
            d = math.hypot(pt.x() - mouse_pos.x(), pt.y() - mouse_pos.y())
            if d < min_dist:
                min_dist = d
                best_snap = QPointF(pt)
                snapped_directly = True

        if snapped_directly:
            return best_snap

        # 2. 他オブジェクトのポイントとの X軸 / Y軸 位置合わせガイド線（直交ガイド）
        snapped_x = False
        snapped_y = False

        for pt in candidate_points:
            # X座標が一致（垂直ガイド線）
            if not snapped_x and abs(mouse_pos.x() - pt.x()) < self.snap_radius:
                best_snap.setX(pt.x())
                self._draw_guide(QPointF(pt.x(), -99999), QPointF(pt.x(), 99999))
                snapped_x = True

            # Y座標が一致（水平ガイド線）
            if not snapped_y and abs(mouse_pos.y() - pt.y()) < self.snap_radius:
                best_snap.setY(pt.y())
                self._draw_guide(QPointF(-99999, pt.y()), QPointF(99999, pt.y()))
                snapped_y = True

            if snapped_x and snapped_y:
                break

        return best_snap

    def _draw_guide(self, p1, p2):
        """ガイド線（マゼンタ色の破線）を描画（show_guides が True の場合のみ）"""
        if not self.show_guides:
            return
        line = QGraphicsLineItem(QLineF(p1, p2))
        pen = QPen(QColor(255, 0, 150, 200), 1, Qt.DashLine)
        line.setPen(pen)
        line.setZValue(9999)
        line._is_guide = True
        self.scene.addItem(line)
        self.guide_lines.append(line)