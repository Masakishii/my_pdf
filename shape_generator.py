import math
from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsRectItem

from canvas_items import EditableTextItem, resolve_stamp_text


class ShapeGenerator:
    """複雑な図形パス（QPainterPath）や特殊なアイテムグループを生成するクラス"""

    @staticmethod
    def create_triangle_path(rect):
        path = QPainterPath()
        path.moveTo(rect.center().x(), rect.top())
        path.lineTo(rect.right(), rect.bottom())
        path.lineTo(rect.left(), rect.bottom())
        path.closeSubpath()
        return path

    @staticmethod
    def create_polygon_path(rect, sides):
        path = QPainterPath()
        cx = rect.center().x()
        cy = rect.center().y()
        rx = rect.width() / 2
        ry = rect.height() / 2
        
        for i in range(sides):
            angle = i * (2 * math.pi / sides) - math.pi / 2
            x = cx + rx * math.cos(angle)
            y = cy + ry * math.sin(angle)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
        return path

    @staticmethod
    def create_arrow_path(start, end, start_shape, end_shape, arrow_size):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())

        def add_head(pt, a, shape):
            r = math.pi / 6
            if shape == "open":
                path.moveTo(pt)
                path.lineTo(pt - QPointF(arrow_size * math.cos(a - r), arrow_size * math.sin(a - r)))
                path.moveTo(pt)
                path.lineTo(pt - QPointF(arrow_size * math.cos(a + r), arrow_size * math.sin(a + r)))
            elif shape == "filled":
                path.moveTo(pt)
                path.lineTo(pt - QPointF(arrow_size * math.cos(a - r), arrow_size * math.sin(a - r)))
                path.lineTo(pt - QPointF(arrow_size * math.cos(a + r), arrow_size * math.sin(a + r)))
                path.closeSubpath()
            elif shape == "dot":
                path.addEllipse(pt, arrow_size / 2.5, arrow_size / 2.5)
            elif shape == "tick":
                path.moveTo(pt + QPointF(arrow_size / 2, -arrow_size / 2))
                path.lineTo(pt + QPointF(-arrow_size / 2, arrow_size / 2))

        add_head(end, angle, end_shape)
        add_head(start, angle + math.pi, start_shape)
        return path

    @staticmethod
    def create_leader_path(start, end, arrow_size):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)
        
        landing_x = end.x() - 30.0 if end.x() < start.x() else end.x() + 30.0
        path.lineTo(landing_x, end.y())
        
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        path.moveTo(start)
        path.lineTo(start + QPointF(arrow_size * math.cos(angle - math.pi / 6), arrow_size * math.sin(angle - math.pi / 6)))
        path.lineTo(start + QPointF(arrow_size * math.cos(angle + math.pi / 6), arrow_size * math.sin(angle + math.pi / 6)))
        path.closeSubpath()
        return path

    @staticmethod
    def path_to_cloud(base_path, arc_length, style, invert):
        cloud_path = QPainterPath()
        length = base_path.length()
        if length <= 0:
            return base_path
            
        depth = arc_length * 0.4 if style == "standard" else arc_length * 0.7
        if invert:
            depth = -depth
            
        num_arcs = max(1, int(length / arc_length))
        actual_step = length / num_arcs
        curr_dist = 0.0
        
        cloud_path.moveTo(base_path.pointAtPercent(0.0))
        for i in range(1, num_arcs + 1):
            next_dist = i * actual_step
            next_pt = base_path.pointAtPercent(next_dist / length)
            mid_pt = base_path.pointAtPercent((curr_dist + actual_step / 2) / length)
            rad = math.radians(base_path.angleAtPercent((curr_dist + actual_step / 2) / length))
            
            ctrl_pt = QPointF(
                mid_pt.x() - math.sin(rad) * depth,
                mid_pt.y() - (-math.cos(rad)) * depth,
            )
            cloud_path.quadTo(ctrl_pt, next_pt)
            curr_dist = next_dist
            
        return cloud_path

    @staticmethod
    def create_stamp_item(pos, stamp_type, color, font_family):
        group = QGraphicsItemGroup()
        
        text_item = EditableTextItem(resolve_stamp_text(stamp_type))
        text_item.setFont(QFont(font_family, 16, QFont.Bold))
        text_item.setDefaultTextColor(color)
        
        t_rect = text_item.boundingRect()
        rect_item = QGraphicsRectItem(0, 0, t_rect.width() + 40, t_rect.height() + 20)
        rect_item.setPen(QPen(color, 3))
        
        text_item.setPos(20, 10)
        group.addToGroup(rect_item)
        group.addToGroup(text_item)
        group.setPos(pos)
        
        return group