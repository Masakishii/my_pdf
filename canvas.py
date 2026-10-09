import math
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QGraphicsEllipseItem,
    QGraphicsItemGroup,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QInputDialog,
)

from commands import AddItemCommand


class EditableTextItem(QGraphicsTextItem):

    def mouseDoubleClickEvent(self, event):
        text, ok = QInputDialog.getText(
            None,
            "テキスト編集",
            "文字列を変更してください:",
            text=self.toPlainText(),
        )
        if ok and text:
            self.setPlainText(text)
        super().mouseDoubleClickEvent(event)


class ResizablePixmapItem(QGraphicsPixmapItem):

    def __init__(self, pixmap, parent=None):
        super().__init__(pixmap, parent)
        self.original_pixmap = pixmap

    def set_size(self, width, height):
        if width > 0 and height > 0:
            scaled = self.original_pixmap.scaled(
                int(width),
                int(height),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
            self.setPixmap(scaled)


class PdfDrawingScene(QGraphicsScene):

    def __init__(self, undo_stack, layer_manager, parent=None):
        super().__init__(parent)
        self.undo_stack = undo_stack
        self.layer_manager = layer_manager
        self.mode = "select"
        self.start_point = None
        self.temp_item = None

        # CADスタイル属性
        self.pen_color = QColor("red")
        self.pen_width = 2
        self.pen_style = Qt.SolidLine

        # 極トラッキング (角度拘束: 0, 15, 45, 90)
        self.snap_angle = 15

        # 矢印設定 (AutoCAD風)
        self.arrow_size = 14
        self.start_arrow_shape = "none"  # none, open, filled, dot, tick
        self.end_arrow_shape = "filled"

        # 雲マーク設定 (Revcloud)
        self.cloud_arc_length = 20
        self.cloud_style = "standard"  # standard, calligraphy

        # ハッチング設定 (AutoCAD風)
        self.hatch_enabled = False
        self.hatch_pattern = "ANSI31"  # ANSI31, ANSI37, DOTS, SOLID
        self.hatch_angle = 45
        self.hatch_spacing = 10

        # 文字属性
        self.font_family = "Arial"
        self.text_size = 14
        self.text_bold = False
        self.text_italic = False
        self.text_color = QColor("red")

        self.stamp_type = "APPROVED"

        self.selectionChanged.connect(self.update_selected_items_style)

    def set_mode(self, mode):
        self.mode = mode

    def get_current_font(self):
        font = QFont(self.font_family, self.text_size)
        font.setBold(self.text_bold)
        font.setItalic(self.text_italic)
        return font

    def get_current_pen(self):
        return QPen(self.pen_color, self.pen_width, self.pen_style)

    def get_current_brush(self):
        """AutoCADスタイルのハッチングブラシ生成"""
        if not self.hatch_enabled:
            return QBrush(Qt.NoBrush)

        if self.hatch_pattern == "SOLID":
            color = QColor(self.pen_color)
            color.setAlpha(100)
            return QBrush(color)

        spacing = max(4, int(self.hatch_spacing))
        pixmap = QPixmap(spacing, spacing)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        line_pen = QPen(self.pen_color, 1, self.pen_style)
        painter.setPen(line_pen)

        if self.hatch_pattern in ["ANSI31", "ANSI37"]:
            painter.drawLine(0, 0, 0, spacing)
            if self.hatch_pattern == "ANSI37":  # 格子
                painter.drawLine(0, 0, spacing, 0)
        elif self.hatch_pattern == "DOTS":
            painter.drawPoint(spacing // 2, spacing // 2)

        painter.end()

        brush = QBrush(pixmap)
        transform = QTransform()
        transform.rotate(self.hatch_angle)
        brush.setTransform(transform)
        return brush

    # --- 角度拘束（極トラッキング 15°/45°/90°）計算 ---
    def _apply_angle_snap(self, start, current, force_snap=False):
        if self.snap_angle == 0 and not force_snap:
            return current

        step = self.snap_angle if self.snap_angle > 0 else 15
        dx = current.x() - start.x()
        dy = current.y() - start.y()
        length = math.hypot(dx, dy)
        if length == 0:
            return current

        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)

        # 角度をステップの倍数にスナップ
        snapped_deg = round(angle_deg / step) * step
        snapped_rad = math.radians(snapped_deg)

        new_x = start.x() + length * math.cos(snapped_rad)
        new_y = start.y() + length * math.sin(snapped_rad)
        return QPointF(new_x, new_y)

    def apply_layer_to_item(self, item):
        active_layer = self.layer_manager.get_active_layer()
        item._layer_name = active_layer.name
        item.setVisible(active_layer.visible)

        flags = QGraphicsItem.ItemIsSelectable
        if not active_layer.locked:
            flags |= QGraphicsItem.ItemIsMovable
        item.setFlags(flags)

    def update_selected_items_style(self):
        selected = self.selectedItems()
        if not selected:
            return

        pen = self.get_current_pen()
        brush = self.get_current_brush()
        font = self.get_current_font()

        for item in selected:
            if isinstance(
                item,
                (
                    QGraphicsRectItem,
                    QGraphicsEllipseItem,
                    QGraphicsLineItem,
                    QGraphicsPathItem,
                ),
            ):
                item.setPen(pen)
                if isinstance(
                    item,
                    (
                        QGraphicsRectItem,
                        QGraphicsEllipseItem,
                        QGraphicsPathItem,
                    ),
                ):
                    if not getattr(item, "_is_arrow", False):
                        item.setBrush(brush)
            elif isinstance(item, EditableTextItem):
                item.setFont(font)
                item.setDefaultTextColor(self.text_color)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return

        pos = event.scenePos()

        if self.mode == "text":
            text_str, ok = QInputDialog.getText(
                None, "テキスト入力", "文字を入力してください:"
            )
            if ok and text_str:
                text_item = EditableTextItem(text_str)
                text_item.setPos(pos)
                text_item.setFont(self.get_current_font())
                text_item.setDefaultTextColor(self.text_color)

                self.apply_layer_to_item(text_item)
                command = AddItemCommand(self, text_item, "テキスト追加")
                self.undo_stack.push(command)
            return

        elif self.mode == "image":
            file_path, _ = QFileDialog.getOpenFileName(
                None, "画像を選択", "", "Image Files (*.png *.jpg *.jpeg *.bmp)"
            )
            if file_path:
                pixmap = QPixmap(file_path)
                if not pixmap.isNull():
                    pixmap_item = ResizablePixmapItem(pixmap)
                    pixmap_item.setPos(pos)

                    self.apply_layer_to_item(pixmap_item)
                    command = AddItemCommand(self, pixmap_item, "画像挿入")
                    self.undo_stack.push(command)
            return

        elif self.mode == "stamp":
            stamp_group = self._create_stamp_item(
                pos, self.stamp_type, self.text_color
            )
            self.apply_layer_to_item(stamp_group)
            command = AddItemCommand(self, stamp_group, "スタンプ挿入")
            self.undo_stack.push(command)
            return

        if self.mode in [
            "rect",
            "ellipse",
            "line",
            "dash_line",
            "arrow",
            "cloud",
            "leader",
        ]:
            self.start_point = pos
            pen = self.get_current_pen()
            if self.mode == "dash_line":
                pen.setStyle(Qt.DashLine)

            if self.mode == "rect":
                self.temp_item = QGraphicsRectItem()
            elif self.mode == "ellipse":
                self.temp_item = QGraphicsEllipseItem()
            elif self.mode in ["line", "dash_line"]:
                self.temp_item = QGraphicsLineItem()
            elif self.mode in ["arrow", "cloud", "leader"]:
                self.temp_item = QGraphicsPathItem()

            self.temp_item.setPen(pen)
            self.addItem(self.temp_item)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.temp_item and self.start_point:
            curr = event.scenePos()

            # Shiftキーが押されている場合は強力角度スナップ
            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_curr = self._apply_angle_snap(
                self.start_point, curr, force_snap=is_shift
            )

            rect = QRectF(self.start_point, curr).normalized()

            if self.mode in ["rect", "ellipse"]:
                self.temp_item.setRect(rect)
            elif self.mode in ["line", "dash_line"]:
                self.temp_item.setLine(
                    self.start_point.x(),
                    self.start_point.y(),
                    snapped_curr.x(),
                    snapped_curr.y(),
                )
            elif self.mode == "arrow":
                self.temp_item.setPath(
                    self._create_arrow_path(
                        self.start_point,
                        snapped_curr,
                        self.start_arrow_shape,
                        self.end_arrow_shape,
                    )
                )
            elif self.mode == "leader":
                self.temp_item.setPath(
                    self._create_leader_path(self.start_point, snapped_curr)
                )
            elif self.mode == "cloud":
                self.temp_item.setPath(self._create_cloud_path(rect))
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.temp_item and event.button() == Qt.LeftButton:
            self.removeItem(self.temp_item)
            end_point = event.scenePos()

            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_end = self._apply_angle_snap(
                self.start_point, end_point, force_snap=is_shift
            )
            rect = QRectF(self.start_point, end_point).normalized()

            final_item = None
            pen = self.get_current_pen()
            brush = self.get_current_brush()

            if self.mode == "rect" and rect.width() > 5 and rect.height() > 5:
                final_item = QGraphicsRectItem(rect)
                final_item.setPen(pen)
                final_item.setBrush(brush)

            elif (
                self.mode == "ellipse"
                and rect.width() > 5
                and rect.height() > 5
            ):
                final_item = QGraphicsEllipseItem(rect)
                final_item.setPen(pen)
                final_item.setBrush(brush)

            elif self.mode in ["line", "dash_line"]:
                if (self.start_point - snapped_end).manhattanLength() > 5:
                    if self.mode == "dash_line":
                        pen.setStyle(Qt.DashLine)
                    final_item = QGraphicsLineItem(
                        self.start_point.x(),
                        self.start_point.y(),
                        snapped_end.x(),
                        snapped_end.y(),
                    )
                    final_item.setPen(pen)

            elif self.mode == "arrow":
                if (self.start_point - snapped_end).manhattanLength() > 5:
                    final_item = QGraphicsPathItem(
                        self._create_arrow_path(
                            self.start_point,
                            snapped_end,
                            self.start_arrow_shape,
                            self.end_arrow_shape,
                        )
                    )
                    final_item.setPen(pen)
                    final_item._is_arrow = True

            elif self.mode == "leader":
                if (self.start_point - snapped_end).manhattanLength() > 5:
                    text_str, ok = QInputDialog.getText(
                        None, "マルチ引出し線", "注釈文字を入力:"
                    )
                    if ok and text_str:
                        path_item = QGraphicsPathItem(
                            self._create_leader_path(
                                self.start_point, snapped_end
                            )
                        )
                        path_item.setPen(pen)

                        text_item = EditableTextItem(text_str)
                        text_item.setFont(self.get_current_font())
                        text_item.setDefaultTextColor(self.pen_color)

                        landing_x = (
                            snapped_end.x() + 30
                            if snapped_end.x() >= self.start_point.x()
                            else snapped_end.x() - 30
                        )
                        text_item.setPos(landing_x, snapped_end.y() - 14)

                        group = QGraphicsItemGroup()
                        group.addToGroup(path_item)
                        group.addToGroup(text_item)
                        final_item = group

            elif self.mode == "cloud" and rect.width() > 10 and rect.height() > 10:
                final_item = QGraphicsPathItem(self._create_cloud_path(rect))
                final_item.setPen(pen)
                final_item.setBrush(brush)

            if final_item:
                self.apply_layer_to_item(final_item)
                command = AddItemCommand(self, final_item, "図形描画")
                self.undo_stack.push(command)

            self.temp_item = None
            self.start_point = None
        else:
            super().mouseReleaseEvent(event)

    # --- AutoCAD風 矢印パス作成 ---
    def _create_arrow_path(self, start, end, start_shape, end_shape):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)

        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        size = float(self.arrow_size)

        def add_head(pt, a, shape):
            rad = math.pi / 6
            if shape == "open":  # V字
                p1 = pt - QPointF(
                    size * math.cos(a - rad), size * math.sin(a - rad)
                )
                p2 = pt - QPointF(
                    size * math.cos(a + rad), size * math.sin(a + rad)
                )
                path.moveTo(pt)
                path.lineTo(p1)
                path.moveTo(pt)
                path.lineTo(p2)
            elif shape == "filled":  # 黒塗り
                p1 = pt - QPointF(
                    size * math.cos(a - rad), size * math.sin(a - rad)
                )
                p2 = pt - QPointF(
                    size * math.cos(a + rad), size * math.sin(a + rad)
                )
                path.moveTo(pt)
                path.lineTo(p1)
                path.lineTo(p2)
                path.closeSubpath()
            elif shape == "dot":  # 黒丸
                path.addEllipse(pt, size / 2.5, size / 2.5)
            elif shape == "tick":  # 建築用Tick斜線
                p1 = pt + QPointF(size / 2, -size / 2)
                p2 = pt + QPointF(-size / 2, size / 2)
                path.moveTo(p1)
                path.lineTo(p2)

        add_head(end, angle, end_shape)
        add_head(start, angle + math.pi, start_shape)
        return path

    # --- AutoCAD風 マルチ引出し線 (MLeader) パス作成 ---
    def _create_leader_path(self, start, end):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)

        # 水平ランディング線
        landing_length = 30.0
        landing_x = (
            end.x() + landing_length
            if end.x() >= start.x()
            else end.x() - landing_length
        )
        path.lineTo(landing_x, end.y())

        # 始点に矢印（黒塗り）付与
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        size = float(self.arrow_size)
        rad = math.pi / 6
        p1 = start + QPointF(
            size * math.cos(angle - rad), size * math.sin(angle - rad)
        )
        p2 = start + QPointF(
            size * math.cos(angle + rad), size * math.sin(angle + rad)
        )
        path.moveTo(start)
        path.lineTo(p1)
        path.lineTo(p2)
        path.closeSubpath()

        return path

    # --- AutoCAD風 雲マーク (Revcloud) パス作成 ---
    def _create_cloud_path(self, rect):
        path = QPainterPath()
        x1, y1, x2, y2 = rect.left(), rect.top(), rect.right(), rect.bottom()
        arc_step = float(self.cloud_arc_length)
        depth = (
            arc_step * 0.4
            if self.cloud_style == "standard"
            else arc_step * 0.7
        )

        curr = x1
        path.moveTo(x1, y1)
        while curr < x2:
            next_x = min(curr + arc_step, x2)
            mid_x = (curr + next_x) / 2
            path.quadTo(mid_x, y1 - depth, next_x, y1)
            curr = next_x

        curr = y1
        while curr < y2:
            next_y = min(curr + arc_step, y2)
            mid_y = (curr + next_y) / 2
            path.quadTo(x2 + depth, mid_y, x2, next_y)
            curr = next_y

        curr = x2
        while curr > x1:
            next_x = max(curr - arc_step, x1)
            mid_x = (curr + next_x) / 2
            path.quadTo(mid_x, y2 + depth, next_x, y2)
            curr = next_x

        curr = y2
        while curr > y1:
            next_y = max(curr - arc_step, y1)
            mid_y = (curr + next_y) / 2
            path.quadTo(x1 - depth, mid_y, x1, next_y)
            curr = next_y

        return path

    def _create_stamp_item(self, pos, stamp_type, color):
        group = QGraphicsItemGroup()

        text_item = EditableTextItem(stamp_type)
        font = QFont(self.font_family, 16, QFont.Bold)
        text_item.setFont(font)
        text_item.setDefaultTextColor(color)

        t_rect = text_item.boundingRect()
        padding_x, padding_y = 20, 10
        rect_w = t_rect.width() + padding_x * 2
        rect_h = t_rect.height() + padding_y * 2

        rect_item = QGraphicsRectItem(0, 0, rect_w, rect_h)
        rect_item.setPen(QPen(color, 3))

        text_item.setPos(padding_x, padding_y)

        group.addToGroup(rect_item)
        group.addToGroup(text_item)
        group.setPos(pos)

        return group