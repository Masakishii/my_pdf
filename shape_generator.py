import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QGraphicsEllipseItem, QGraphicsItemGroup, QGraphicsRectItem
)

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
        """元のパスの各線分に対して、外向きの垂直法線ベクトルを用いて綺麗な雲マークを生成"""
        cloud_path = QPainterPath()
        
        # パスを線分（頂点配列）に分解
        polygons = base_path.toSubpathPolygons()
        if not polygons:
            return base_path

        depth = arc_length * 0.4 if style == "standard" else arc_length * 0.7
        if invert:
            depth = -depth

        for poly in polygons:
            if poly.count() < 2:
                continue
                
            cloud_path.moveTo(poly[0])
            for i in range(poly.count() - 1):
                p1 = poly[i]
                p2 = poly[i + 1]
                
                dx = p2.x() - p1.x()
                dy = p2.y() - p1.y()
                seg_len = math.hypot(dx, dy)
                
                if seg_len <= 0:
                    continue
                    
                num_arcs = max(1, int(round(seg_len / arc_length)))
                
                # 進行方向に対する垂直外向き単位法線ベクトル (dy/len, -dx/len)
                nx = (dy / seg_len) * depth
                ny = (-dx / seg_len) * depth
                
                curr_p = p1
                for j in range(1, num_arcs + 1):
                    t = j / num_arcs
                    next_p = QPointF(p1.x() + dx * t, p1.y() + dy * t)
                    
                    # 弧の中点とベジェ制御点
                    mid_x = (curr_p.x() + next_p.x()) / 2.0
                    mid_y = (curr_p.y() + next_p.y()) / 2.0
                    ctrl_p = QPointF(mid_x + nx, mid_y + ny)
                    
                    cloud_path.quadTo(ctrl_p, next_p)
                    curr_p = next_p
                    
        return cloud_path

    @staticmethod
    def _create_pen_with_style(color, width, style_name):
        """線種名に応じたQPenを生成"""
        pen = QPen(color, width)
        s = style_name
        if s == "実線":
            pen.setStyle(Qt.SolidLine)
        elif s == "破線":
            pen.setStyle(Qt.DashLine)
        elif s == "点線":
            pen.setStyle(Qt.DotLine)
        elif s == "1点鎖線":
            pen.setStyle(Qt.DashDotLine)
        elif s == "2点鎖線":
            pen.setStyle(Qt.DashDotDotLine)
        elif s == "センター線":
            pen.setStyle(Qt.CustomDashLine)
            pen.setDashPattern([12, 3, 3, 3])
        elif s == "隠線":
            pen.setStyle(Qt.CustomDashLine)
            pen.setDashPattern([4, 4])
        elif s == "ファントム線":
            pen.setStyle(Qt.CustomDashLine)
            pen.setDashPattern([12, 3, 3, 3, 3, 3])
        else:
            pen.setStyle(Qt.SolidLine)
        return pen

    @staticmethod
    def create_stamp_item(pos, stamp_type, text_color, border_color, font_family, font_size=16, border_shape="長方形", border_width=3, border_style="実線"):
        """指定スタイルのスタンプオブジェクト（QGraphicsItemGroup）を作成"""
        group = QGraphicsItemGroup()
        
        resolved_text = resolve_stamp_text(stamp_type)
        text_item = EditableTextItem(resolved_text)
        text_item.setFont(QFont(font_family, font_size, QFont.Bold))
        text_item.setDefaultTextColor(text_color)
        
        t_rect = text_item.boundingRect()
        pad_x, pad_y = 20, 10
        w = t_rect.width() + (pad_x * 2)
        h = t_rect.height() + (pad_y * 2)
        
        pen = ShapeGenerator._create_pen_with_style(border_color, border_width, border_style)
        
        if border_shape == "長方形":
            frame = QGraphicsRectItem(0, 0, w, h)
            frame.setPen(pen)
            group.addToGroup(frame)
        elif border_shape == "角丸長方形":
            path = QPainterPath()
            path.addRoundedRect(QRectF(0, 0, w, h), 12, 12)
            from PySide6.QtWidgets import QGraphicsPathItem
            frame = QGraphicsPathItem(path)
            frame.setPen(pen)
            group.addToGroup(frame)
        elif border_shape == "楕円 (丸)":
            frame = QGraphicsEllipseItem(0, 0, w, h)
            frame.setPen(pen)
            group.addToGroup(frame)
        elif border_shape == "二重枠":
            frame1 = QGraphicsRectItem(0, 0, w, h)
            frame1.setPen(pen)
            
            pen2 = ShapeGenerator._create_pen_with_style(border_color, max(1, border_width - 1), border_style)
            frame2 = QGraphicsRectItem(4, 4, w - 8, h - 8)
            frame2.setPen(pen2)
            
            group.addToGroup(frame1)
            group.addToGroup(frame2)

        text_item.setPos(pad_x, pad_y)
        group.addToGroup(text_item)
        group.setPos(pos)
        
        return group

    @staticmethod
    def generate_stamp_pixmap(stamp_type, text_color, border_color, font_family, font_size=16, border_shape="長方形", border_width=3, border_style="実線"):
        """パネルのプレビュー表示用に QPixmap 画像をレンダリング生成"""
        from PySide6.QtWidgets import QGraphicsScene
        scene = QGraphicsScene()
        stamp_item = ShapeGenerator.create_stamp_item(
            QPointF(0, 0), stamp_type, text_color, border_color, font_family, font_size, border_shape, border_width, border_style
        )
        scene.addItem(stamp_item)
        
        rect = stamp_item.boundingRect().adjusted(-5, -5, 5, 5)
        image = QImage(int(rect.width()), int(rect.height()), QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        scene.render(painter, QRectF(image.rect()), rect)
        painter.end()
        
        return QPixmap.fromImage(image)