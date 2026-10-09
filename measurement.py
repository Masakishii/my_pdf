import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsItemGroup,
    QGraphicsLineItem,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsTextItem,
)


class ScaleManager:
    """ピクセルと実寸法（m, mm等）の縮尺換算計算クラス"""

    def __init__(self, pixels=100.0, unit_value=1.0, unit_name="m"):
        self.pixels = pixels
        self.unit_value = unit_value
        self.unit_name = unit_name

    def get_factor(self):
        """1px あたりの実寸法 (単位/px)"""
        if self.pixels <= 0:
            return 0.01
        return self.unit_value / self.pixels

    def calculate_length(self, p1: QPointF, p2: QPointF) -> float:
        """2点間の実測距離を計算"""
        px_dist = math.hypot(p2.x() - p1.x(), p2.y() - p1.y())
        return px_dist * self.get_factor()

    def calculate_area(self, points: list) -> float:
        """靴ひも公式 (Shoelace formula) による実測ポリゴン面積計算"""
        n = len(points)
        if n < 3:
            return 0.0
        area = 0.0
        for i in range(n):
            j = (i + 1) % n
            area += points[i].x() * points[j].y()
            area -= points[j].x() * points[i].y()

        px_area = abs(area) / 2.0
        factor = self.get_factor()
        return px_area * (factor**2)


class MeasurementTool:
    """測定描画プレビュー・グラフィック生成ハンドラー"""

    def __init__(
        self, scene, scale_manager, apply_layer_func, add_command_func
    ):
        self.scene = scene
        self.scale_manager = scale_manager
        self.apply_layer_func = apply_layer_func
        self.add_command_func = add_command_func

        self.start_point = None
        self.temp_item = None
        self.area_points = []

    def handle_press(self, mode, pos, event):
        """マウス押下イベント処理"""
        if mode == "measure_length":
            if event.button() == Qt.LeftButton:
                self.start_point = pos
                self.temp_item = QGraphicsLineItem()
                self.temp_item.setPen(QPen(QColor("blue"), 2, Qt.DashLine))
                self.scene.addItem(self.temp_item)
                return True

        elif mode == "measure_area":
            if event.button() == Qt.RightButton:
                self.finish_area_measurement(cancelled=False)
                return True
            elif event.button() == Qt.LeftButton:
                self.area_points.append(pos)
                if not self.temp_item:
                    self.temp_item = QGraphicsPathItem()
                    self.temp_item.setPen(QPen(QColor("blue"), 2, Qt.DashLine))
                    self.scene.addItem(self.temp_item)
                self._update_area_preview(pos)
                return True

        return False

    def handle_move(self, mode, curr_pos):
        """マウス移動時のプレビュー描画処理"""
        if mode == "measure_length" and self.start_point and self.temp_item:
            self.temp_item.setLine(
                self.start_point.x(),
                self.start_point.y(),
                curr_pos.x(),
                curr_pos.y(),
            )
            return True

        elif mode == "measure_area" and self.area_points and self.temp_item:
            self._update_area_preview(curr_pos)
            return True

        return False

    def handle_release(self, mode, pos, event):
        """マウス離した時の測定確定処理"""
        if mode == "measure_length" and self.start_point:
            if event.button() == Qt.LeftButton:
                if (self.start_point - pos).manhattanLength() > 5:
                    self._create_length_annotation(self.start_point, pos)

                if self.temp_item:
                    self.scene.removeItem(self.temp_item)
                    self.temp_item = None
                self.start_point = None
                return True

        return False

    def _update_area_preview(self, curr_pos):
        if not self.area_points or not self.temp_item:
            return
        path = QPainterPath()
        path.moveTo(self.area_points[0])
        for pt in self.area_points[1:]:
            path.lineTo(pt)
        path.lineTo(curr_pos)
        path.closeSubpath()
        self.temp_item.setPath(path)

    def _create_length_annotation(self, start, end):
        """長さ測定オブジェクト作成"""
        pen = QPen(QColor("blue"), 2, Qt.SolidLine)
        line_item = QGraphicsLineItem(start.x(), start.y(), end.x(), end.y())
        line_item.setPen(pen)

        real_len = self.scale_manager.calculate_length(start, end)
        unit = self.scale_manager.unit_name

        text_item = QGraphicsTextItem(f"{real_len:.2f} {unit}")
        text_item.setFont(QFont("Arial", 12, QFont.Bold))
        text_item.setDefaultTextColor(QColor("blue"))

        mid_x = (start.x() + end.x()) / 2.0
        mid_y = (start.y() + end.y()) / 2.0
        text_item.setPos(mid_x, mid_y - 12)

        group = QGraphicsItemGroup()
        group.addToGroup(line_item)
        group.addToGroup(text_item)

        self.apply_layer_func(group)
        self.add_command_func(group, "長さ測定")

    def finish_area_measurement(self, cancelled=False):
        """面積測定の確定・グループ化"""
        if self.temp_item:
            self.scene.removeItem(self.temp_item)
            self.temp_item = None

        if not cancelled and len(self.area_points) >= 3:
            path = QPainterPath()
            path.moveTo(self.area_points[0])
            for pt in self.area_points[1:]:
                path.lineTo(pt)
            path.closeSubpath()

            path_item = QGraphicsPathItem(path)
            path_item.setPen(QPen(QColor("blue"), 2, Qt.DashLine))
            path_item.setBrush(QBrush(QColor(0, 0, 255, 40)))

            area_val = self.scale_manager.calculate_area(self.area_points)
            unit = self.scale_manager.unit_name

            cx = sum(p.x() for p in self.area_points) / len(self.area_points)
            cy = sum(p.y() for p in self.area_points) / len(self.area_points)

            text_item = QGraphicsTextItem(f"{area_val:.2f} {unit}²")
            text_item.setFont(QFont("Arial", 12, QFont.Bold))
            text_item.setDefaultTextColor(QColor("blue"))
            text_item.setPos(cx - 30, cy - 10)

            group = QGraphicsItemGroup()
            group.addToGroup(path_item)
            group.addToGroup(text_item)

            self.apply_layer_func(group)
            self.add_command_func(group, "面積測定")

        self.area_points.clear()