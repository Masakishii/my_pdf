import math
from datetime import datetime
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsItemGroup,
    QGraphicsLineItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QInputDialog,
)

from commands import AddItemCommand
from measurement import MeasurementTool, ScaleManager
from snapping import SnapManager
from table_editor import CustomTableGraphicsItem, TableEditorDialog


def resolve_stamp_text(text: str) -> str:
    now = datetime.now()
    text = text.replace("{date}", now.strftime("%Y/%m/%d"))
    text = text.replace("{time}", now.strftime("%H:%M"))
    text = text.replace("{datetime}", now.strftime("%Y/%m/%d %H:%M"))
    text = text.replace("{YYYY/MM/DD}", now.strftime("%Y/%m/%d"))
    text = text.replace("{YYYY-MM-DD}", now.strftime("%Y-%m-%d"))
    return text


class EditableTextItem(QGraphicsTextItem):

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setFlags(
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )

    def mouseDoubleClickEvent(self, event):
        text, ok = QInputDialog.getText(
            None, "テキスト編集", "文字列を変更:", text=self.toPlainText()
        )
        if ok and text:
            self.setPlainText(text)
        super().mouseDoubleClickEvent(event)


class ResizablePixmapItem(QGraphicsPixmapItem):

    def __init__(self, pixmap, parent=None):
        super().__init__(pixmap, parent)
        self.original_pixmap = pixmap
        self.scale_ratio = 100.0
        self.setFlags(
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )

    def set_by_width(self, width):
        if width > 10 and self.original_pixmap.width() > 0:
            self.scale_ratio = (
                width / float(self.original_pixmap.width())
            ) * 100.0
            self._apply_scale()

    def set_by_ratio(self, ratio_percent):
        if ratio_percent > 1.0:
            self.scale_ratio = ratio_percent
            self._apply_scale()

    def _apply_scale(self):
        w = int(self.original_pixmap.width() * (self.scale_ratio / 100.0))
        h = int(self.original_pixmap.height() * (self.scale_ratio / 100.0))
        if w > 5 and h > 5:
            scaled = self.original_pixmap.scaled(
                w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation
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
        self.polyline_points = []
        self.marker_path = None

        self.marker_width = 18
        self.marker_color = QColor("yellow")
        self.marker_alpha = 40

        self.pen_color = QColor("red")
        self.pen_width = 2
        self.pen_style = Qt.SolidLine
        self.font_family = "Arial"
        self.text_size = 14
        self.text_bold = False
        self.text_italic = False
        self.text_color = QColor("red")
        self.snap_angle = 15

        self.arrow_size = 14
        self.start_arrow_shape = "none"
        self.end_arrow_shape = "filled"

        self.cloud_arc_length = 20
        self.cloud_style = "standard"
        self.cloud_invert = False

        self.polygon_sides = 5

        self.hatch_enabled = False
        self.hatch_pattern = "SINGLE"
        self.hatch_angle = 45
        self.hatch_spacing = 10

        self.stamp_type = "APPROVED {date}"

        self.scale_manager = ScaleManager(
            pixels=100.0, unit_value=1.0, unit_name="m"
        )
        self.measurement_tool = MeasurementTool(
            self,
            self.scale_manager,
            self.apply_layer_to_item,
            self.add_undo_command,
        )
        self.snap_manager = SnapManager(self)

        self.selectionChanged.connect(self.update_selected_items_style)

    def group_selected_items(self):
        selected = self.selectedItems()
        if len(selected) < 2:
            return None
        group = QGraphicsItemGroup()
        for item in selected:
            item.setSelected(False)
            group.addToGroup(item)
        self.addItem(group)
        self.apply_layer_to_item(group)
        group.setSelected(True)
        self.add_undo_command(group, "グループ化")
        return group

    def ungroup_selected_items(self):
        for item in self.selectedItems():
            if isinstance(item, QGraphicsItemGroup):
                items_in_group = item.childItems()
                self.destroyItemGroup(item)
                for child in items_in_group:
                    child.setSelected(True)

    def set_selected_items_scale(self, ratio_percent):
        scale_val = max(0.1, float(ratio_percent) / 100.0)
        for item in self.selectedItems():
            if isinstance(item, ResizablePixmapItem):
                item.set_by_ratio(ratio_percent)
            else:
                item.setScale(scale_val)

    def export_selected_to_stamp(self, save_path):
        selected = self.selectedItems()
        if not selected:
            return False
        for item in selected:
            self._update_item_date_placeholders(item)
        bounding_rect = QRectF()
        for item in selected:
            bounding_rect = bounding_rect.united(item.sceneBoundingRect())
        bounding_rect.adjust(-10, -10, 10, 10)
        if bounding_rect.width() <= 0 or bounding_rect.height() <= 0:
            return False
        image = QImage(
            int(bounding_rect.width()),
            int(bounding_rect.height()),
            QImage.Format_ARGB32,
        )
        image.fill(Qt.transparent)
        self.clearSelection()
        painter = QPainter(image)
        self.render(
            painter,
            target=QRectF(0, 0, image.width(), image.height()),
            source=bounding_rect,
        )
        painter.end()
        for item in selected:
            item.setSelected(True)
        image.save(save_path, "PNG")
        return True

    def _update_item_date_placeholders(self, item):
        if isinstance(item, EditableTextItem):
            item.setPlainText(resolve_stamp_text(item.toPlainText()))
        elif isinstance(item, QGraphicsItemGroup):
            for child in item.childItems():
                self._update_item_date_placeholders(child)

    def apply_layer_to_item(self, item):
        active_layer = self.layer_manager.get_active_layer()
        item._layer_name = active_layer.name
        item.setVisible(active_layer.visible)
        flags = (
            QGraphicsItem.ItemIsSelectable
            | QGraphicsItem.ItemIsMovable
            | QGraphicsItem.ItemSendsGeometryChanges
        )
        if active_layer.locked:
            flags &= ~QGraphicsItem.ItemIsMovable
        item.setFlags(flags)
        # グループ化要素の場合の伝播はオフ（表ダブルクリックなどを生かすため）
        if isinstance(item, QGraphicsItemGroup):
            item.setHandlesChildEvents(False)

    def add_undo_command(self, item, name):
        self.undo_stack.push(AddItemCommand(self, item, name))

    def set_mode(self, mode):
        if self.mode == "polyline":
            self._finish_polyline(cancelled=True)
        self.mode = mode

    def get_current_font(self):
        font = QFont(self.font_family, self.text_size)
        font.setBold(self.text_bold)
        font.setItalic(self.text_italic)
        return font

    def get_current_pen(self):
        return QPen(self.pen_color, self.pen_width, self.pen_style)

    def get_marker_pen(self):
        m_color = QColor(self.marker_color)
        m_color.setAlpha(int(255 * (self.marker_alpha / 100.0)))
        return QPen(
            m_color, self.marker_width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin
        )

    def get_current_brush(self):
        if not self.hatch_enabled:
            return QBrush(Qt.NoBrush)
        if self.hatch_pattern == "SOLID":
            c = QColor(self.pen_color)
            c.setAlpha(100)
            return QBrush(c)
        spacing = max(4, int(self.hatch_spacing))
        pixmap = QPixmap(spacing, spacing)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setPen(QPen(self.pen_color, 1, self.pen_style))
        if self.hatch_pattern in ["SINGLE", "CROSS"]:
            painter.drawLine(0, 0, 0, spacing)
            if self.hatch_pattern == "CROSS":
                painter.drawLine(0, 0, spacing, 0)
        elif self.hatch_pattern == "DOTS":
            painter.drawPoint(spacing // 2, spacing // 2)
        painter.end()
        brush = QBrush(pixmap)
        transform = QTransform()
        transform.rotate(self.hatch_angle)
        brush.setTransform(transform)
        return brush

    def _apply_angle_snap(self, start, current, force_snap=False):
        if self.snap_angle == 0 and not force_snap:
            return current
        step = self.snap_angle if self.snap_angle > 0 else 15
        dx, dy = current.x() - start.x(), current.y() - start.y()
        length = math.hypot(dx, dy)
        if length == 0:
            return current
        snapped_rad = math.radians(
            round(math.degrees(math.atan2(dy, dx)) / step) * step
        )
        return QPointF(
            start.x() + length * math.cos(snapped_rad),
            start.y() + length * math.sin(snapped_rad),
        )

    def update_layer_visibility_and_lock(self, layer_name, visible, locked):
        for item in self.items():
            if getattr(item, "_layer_name", None) == layer_name:
                item.setVisible(visible)
                item.setFlag(QGraphicsItem.ItemIsMovable, not locked)
                item.setFlag(QGraphicsItem.ItemIsSelectable, not locked)

    def update_selected_items_style(self):
        for item in self.selectedItems():
            if isinstance(
                item,
                (
                    QGraphicsRectItem,
                    QGraphicsEllipseItem,
                    QGraphicsLineItem,
                    QGraphicsPathItem,
                ),
            ):
                item.setPen(self.get_current_pen())
                if isinstance(
                    item,
                    (
                        QGraphicsRectItem,
                        QGraphicsEllipseItem,
                        QGraphicsPathItem,
                    ),
                ) and not getattr(item, "_is_arrow", False):
                    item.setBrush(self.get_current_brush())
            elif isinstance(item, EditableTextItem):
                item.setFont(self.get_current_font())
                item.setDefaultTextColor(self.text_color)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            for item in self.selectedItems():
                self.removeItem(item)
            return
        if event.key() == Qt.Key_Escape:
            if self.mode == "polyline":
                self._finish_polyline(cancelled=True)
            elif self.mode == "marker":
                if self.temp_item:
                    self.removeItem(self.temp_item)
                self.temp_item, self.marker_path = None, None
            self.snap_manager.clear_guides()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        pos = self.snap_manager.calculate_snap(
            event.scenePos(), self.start_point
        )

        if self.measurement_tool.handle_press(self.mode, pos, event):
            return

        if self.mode == "marker" and event.button() == Qt.LeftButton:
            self.marker_path = QPainterPath(pos)
            self.temp_item = QGraphicsPathItem()
            self.temp_item.setPen(self.get_marker_pen())
            self.addItem(self.temp_item)
            return

        if self.mode == "polyline":
            if event.button() == Qt.RightButton:
                self._finish_polyline(cancelled=False)
            elif event.button() == Qt.LeftButton:
                if self.polyline_points:
                    pos = self._apply_angle_snap(
                        self.polyline_points[-1],
                        pos,
                        bool(event.modifiers() & Qt.ShiftModifier),
                    )
                self.polyline_points.append(pos)
                if not self.temp_item:
                    self.temp_item = QGraphicsPathItem()
                    self.temp_item.setPen(self.get_current_pen())
                    self.addItem(self.temp_item)
                self._update_polyline_temp_path(pos)
            return

        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return

        if self.mode == "point":
            path = QPainterPath()
            s = 4
            path.moveTo(pos.x() - s, pos.y())
            path.lineTo(pos.x() + s, pos.y())
            path.moveTo(pos.x(), pos.y() - s)
            path.lineTo(pos.x(), pos.y() + s)
            item = QGraphicsPathItem(path)
            item.setPen(self.get_current_pen())
            self.apply_layer_to_item(item)
            self.add_undo_command(item, "点描画")
            return

        if self.mode == "table":
            # 修正箇所: セル幅・高さ情報をダイアログに渡し、結果を受け取って適用
            dlg = TableEditorDialog(rows=3, cols=3, cell_w=100, cell_h=30, parent=None)
            if dlg.exec() == QDialog.Accepted:
                table_data = dlg.get_table_data()
                cell_w, cell_h = dlg.get_cell_size()
                if table_data:
                    table_item = CustomTableGraphicsItem(
                        table_data=table_data,
                        cell_w=cell_w,
                        cell_h=cell_h,
                        pen=self.get_current_pen(),
                        font=self.get_current_font(),
                        text_color=self.text_color,
                    )
                    table_item.setPos(pos)
                    self.addItem(table_item)
                    self.apply_layer_to_item(table_item)
                    self.add_undo_command(table_item, "表挿入")
            return

        if self.mode == "text":
            text_str, ok = QInputDialog.getText(
                None, "テキスト入力", "文字:"
            )
            if ok and text_str:
                text_item = EditableTextItem(resolve_stamp_text(text_str))
                text_item.setPos(pos)
                text_item.setFont(self.get_current_font())
                text_item.setDefaultTextColor(self.text_color)
                self.apply_layer_to_item(text_item)
                self.add_undo_command(text_item, "テキスト追加")
            return

        elif self.mode == "stamp":
            stamp_group = self._create_stamp_item(
                pos, self.stamp_type, self.text_color
            )
            self.apply_layer_to_item(stamp_group)
            self.add_undo_command(stamp_group, "スタンプ挿入")
            return

        if self.mode in [
            "rect",
            "ellipse",
            "triangle",
            "polygon",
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
            elif self.mode in [
                "triangle",
                "polygon",
                "arrow",
                "cloud",
                "leader",
            ]:
                self.temp_item = QGraphicsPathItem()
            elif self.mode in ["line", "dash_line"]:
                self.temp_item = QGraphicsLineItem()
            self.temp_item.setPen(pen)
            self.addItem(self.temp_item)
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        curr = self.snap_manager.calculate_snap(
            event.scenePos(), self.start_point, self.polyline_points
        )

        if self.measurement_tool.handle_move(self.mode, curr):
            return

        if self.mode == "marker" and self.marker_path and self.temp_item:
            self.marker_path.lineTo(curr)
            self.temp_item.setPath(self.marker_path)
            return

        if self.mode == "polyline" and self.polyline_points:
            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_curr = self._apply_angle_snap(
                self.polyline_points[-1], curr, force_snap=is_shift
            )

            if len(self.polyline_points) >= 3:
                start_pt = self.polyline_points[0]
                if (
                    math.hypot(
                        snapped_curr.x() - start_pt.x(),
                        snapped_curr.y() - start_pt.y(),
                    )
                    < 20
                ):
                    snapped_curr = start_pt

            self._update_polyline_temp_path(snapped_curr)
            return

        if self.temp_item and self.start_point:
            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_curr = self._apply_angle_snap(
                self.start_point, curr, force_snap=is_shift
            )

            w, h = (
                curr.x() - self.start_point.x(),
                curr.y() - self.start_point.y(),
            )
            if (
                self.mode in ["rect", "ellipse", "triangle", "polygon", "cloud"]
                and is_shift
            ):
                side = max(abs(w), abs(h))
                w, h = (side if w >= 0 else -side), (side if h >= 0 else -side)

            rect = QRectF(
                self.start_point.x(), self.start_point.y(), w, h
            ).normalized()

            if self.mode in ["rect", "ellipse"]:
                self.temp_item.setRect(rect)
            elif self.mode == "triangle":
                self.temp_item.setPath(self._create_triangle_path(rect))
            elif self.mode == "polygon":
                self.temp_item.setPath(self._create_polygon_path(rect))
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
        self.snap_manager.clear_guides()
        pos = self.snap_manager.calculate_snap(
            event.scenePos(), self.start_point, self.polyline_points
        )

        if self.measurement_tool.handle_release(self.mode, pos, event):
            return

        if self.mode == "marker" and self.temp_item and self.marker_path:
            final_item = QGraphicsPathItem(self.marker_path)
            final_item.setPen(self.get_marker_pen())
            self.removeItem(self.temp_item)
            self.temp_item, self.marker_path = None, None
            self.apply_layer_to_item(final_item)
            self.add_undo_command(final_item, "マーカー描画")
            return

        if self.mode == "polyline":
            return

        if self.temp_item and event.button() == Qt.LeftButton:
            self.removeItem(self.temp_item)
            end_point = pos
            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_end = self._apply_angle_snap(
                self.start_point, end_point, force_snap=is_shift
            )

            w, h = (
                end_point.x() - self.start_point.x(),
                end_point.y() - self.start_point.y(),
            )
            if (
                self.mode in ["rect", "ellipse", "triangle", "polygon", "cloud"]
                and is_shift
            ):
                side = max(abs(w), abs(h))
                w, h = (side if w >= 0 else -side), (side if h >= 0 else -side)

            rect = QRectF(
                self.start_point.x(), self.start_point.y(), w, h
            ).normalized()
            final_item = None
            pen, brush = self.get_current_pen(), self.get_current_brush()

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
            elif (
                self.mode == "triangle"
                and rect.width() > 5
                and rect.height() > 5
            ):
                final_item = QGraphicsPathItem(self._create_triangle_path(rect))
                final_item.setPen(pen)
                final_item.setBrush(brush)
            elif (
                self.mode == "polygon"
                and rect.width() > 5
                and rect.height() > 5
            ):
                final_item = QGraphicsPathItem(self._create_polygon_path(rect))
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
                        None, "引出し線", "文字:"
                    )
                    if ok and text_str:
                        path_item = QGraphicsPathItem(
                            self._create_leader_path(
                                self.start_point, snapped_end
                            )
                        )
                        path_item.setPen(pen)
                        text_item = EditableTextItem(
                            resolve_stamp_text(text_str)
                        )
                        text_item.setFont(self.get_current_font())
                        text_item.setDefaultTextColor(self.pen_color)
                        is_left = snapped_end.x() < self.start_point.x()
                        landing_x = (
                            snapped_end.x() - 30.0
                            if is_left
                            else snapped_end.x() + 30.0
                        )
                        text_item.setPos(
                            (
                                landing_x - text_item.boundingRect().width() - 4
                                if is_left
                                else landing_x + 4
                            ),
                            snapped_end.y() - 14,
                        )
                        group = QGraphicsItemGroup()
                        group.addToGroup(path_item)
                        group.addToGroup(text_item)
                        final_item = group
            elif (
                self.mode == "cloud" and rect.width() > 10 and rect.height() > 10
            ):
                final_item = QGraphicsPathItem(self._create_cloud_path(rect))
                final_item.setPen(pen)
                final_item.setBrush(brush)

            if final_item:
                self.apply_layer_to_item(final_item)
                self.add_undo_command(final_item, "図形描画")

            self.temp_item, self.start_point = None, None
        else:
            super().mouseReleaseEvent(event)

    def _update_polyline_temp_path(self, current_pos):
        if not self.polyline_points or not self.temp_item:
            return
        path = QPainterPath()
        path.moveTo(self.polyline_points[0])
        for pt in self.polyline_points[1:]:
            path.lineTo(pt)
        path.lineTo(current_pos)
        self.temp_item.setPath(path)

    def _finish_polyline(self, cancelled=False):
        if self.temp_item:
            self.removeItem(self.temp_item)
            self.temp_item = None
        if not cancelled and len(self.polyline_points) >= 2:
            path = QPainterPath()
            path.moveTo(self.polyline_points[0])
            for pt in self.polyline_points[1:]:
                path.lineTo(pt)
            is_closed = self.polyline_points[0] == self.polyline_points[-1]
            if is_closed:
                path.closeSubpath()
            final_item = QGraphicsPathItem(path)
            final_item.setPen(self.get_current_pen())
            if is_closed:
                final_item.setBrush(self.get_current_brush())
            self.apply_layer_to_item(final_item)
            self.add_undo_command(final_item, "連続線")
        self.polyline_points.clear()

    def _path_to_cloud(self, base_path):
        cloud_path = QPainterPath()
        length = base_path.length()
        if length <= 0:
            return base_path
        arc_step = float(self.cloud_arc_length)
        depth = (
            arc_step * 0.4
            if self.cloud_style == "standard"
            else arc_step * 0.7
        )
        if self.cloud_invert:
            depth = -depth
        num_arcs = max(1, int(length / arc_step))
        actual_step = length / num_arcs
        curr_dist = 0.0
        cloud_path.moveTo(base_path.pointAtPercent(0.0))
        for i in range(1, num_arcs + 1):
            next_dist = i * actual_step
            next_pt = base_path.pointAtPercent(next_dist / length)
            mid_pt = base_path.pointAtPercent(
                (curr_dist + actual_step / 2) / length
            )
            rad = math.radians(
                base_path.angleAtPercent(
                    (curr_dist + actual_step / 2) / length
                )
            )
            ctrl_pt = QPointF(
                mid_pt.x() - math.sin(rad) * depth,
                mid_pt.y() - (-math.cos(rad)) * depth,
            )
            cloud_path.quadTo(ctrl_pt, next_pt)
            curr_dist = next_dist
        return cloud_path

    def convert_selected_to_cloud(self):
        selected = self.selectedItems()
        if not selected:
            return
        items_to_add = []
        for item in selected:
            base_path = QPainterPath()
            if isinstance(item, QGraphicsRectItem):
                base_path.addRect(item.rect())
            elif isinstance(item, QGraphicsEllipseItem):
                base_path.addEllipse(item.rect())
            elif isinstance(item, QGraphicsLineItem):
                base_path.moveTo(item.line().p1())
                base_path.lineTo(item.line().p2())
            elif isinstance(item, QGraphicsPathItem):
                base_path = item.path()
            else:
                continue
            cloud_item = QGraphicsPathItem(self._path_to_cloud(base_path))
            cloud_item.setPen(
                item.pen() if hasattr(item, "pen") else self.get_current_pen()
            )
            cloud_item.setBrush(
                item.brush()
                if hasattr(item, "brush")
                else self.get_current_brush()
            )
            items_to_add.append(cloud_item)
            self.removeItem(item)
        for item in items_to_add:
            self.addItem(item)
            self.apply_layer_to_item(item)
            self.add_undo_command(item, "雲マークへ変換")

    def _create_triangle_path(self, rect):
        path = QPainterPath()
        path.moveTo(rect.center().x(), rect.top())
        path.lineTo(rect.right(), rect.bottom())
        path.lineTo(rect.left(), rect.bottom())
        path.closeSubpath()
        return path

    def _create_polygon_path(self, rect):
        path = QPainterPath()
        cx, cy, rx, ry = (
            rect.center().x(),
            rect.center().y(),
            rect.width() / 2,
            rect.height() / 2,
        )
        for i in range(self.polygon_sides):
            angle = i * (2 * math.pi / self.polygon_sides) - math.pi / 2
            x, y = cx + rx * math.cos(angle), cy + ry * math.sin(angle)
            path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
        path.closeSubpath()
        return path

    def _create_arrow_path(self, start, end, start_shape, end_shape):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())

        def add_head(pt, a, shape):
            r = math.pi / 6
            if shape == "open":
                path.moveTo(pt)
                path.lineTo(
                    pt
                    - QPointF(
                        self.arrow_size * math.cos(a - r),
                        self.arrow_size * math.sin(a - r),
                    )
                )
                path.moveTo(pt)
                path.lineTo(
                    pt
                    - QPointF(
                        self.arrow_size * math.cos(a + r),
                        self.arrow_size * math.sin(a + r),
                    )
                )
            elif shape == "filled":
                path.moveTo(pt)
                path.lineTo(
                    pt
                    - QPointF(
                        self.arrow_size * math.cos(a - r),
                        self.arrow_size * math.sin(a - r),
                    )
                )
                path.lineTo(
                    pt
                    - QPointF(
                        self.arrow_size * math.cos(a + r),
                        self.arrow_size * math.sin(a + r),
                    )
                )
                path.closeSubpath()
            elif shape == "dot":
                path.addEllipse(
                    pt, self.arrow_size / 2.5, self.arrow_size / 2.5
                )
            elif shape == "tick":
                path.moveTo(
                    pt
                    + QPointF(
                        self.arrow_size / 2, -self.arrow_size / 2
                    )
                )
                path.lineTo(
                    pt
                    + QPointF(
                        -self.arrow_size / 2, self.arrow_size / 2
                    )
                )

        add_head(end, angle, end_shape)
        add_head(start, angle + math.pi, start_shape)
        return path

    def _create_leader_path(self, start, end):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)
        path.lineTo(
            end.x() - 30.0 if end.x() < start.x() else end.x() + 30.0, end.y()
        )
        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        path.moveTo(start)
        path.lineTo(
            start
            + QPointF(
                self.arrow_size * math.cos(angle - math.pi / 6),
                self.arrow_size * math.sin(angle - math.pi / 6),
            )
        )
        path.lineTo(
            start
            + QPointF(
                self.arrow_size * math.cos(angle + math.pi / 6),
                self.arrow_size * math.sin(angle + math.pi / 6),
            )
        )
        path.closeSubpath()
        return path

    def _create_cloud_path(self, rect):
        base_path = QPainterPath()
        base_path.addRect(rect)
        return self._path_to_cloud(base_path)

    def _create_stamp_item(self, pos, stamp_type, color):
        group = QGraphicsItemGroup()
        text_item = EditableTextItem(resolve_stamp_text(stamp_type))
        text_item.setFont(QFont(self.font_family, 16, QFont.Bold))
        text_item.setDefaultTextColor(color)
        t_rect = text_item.boundingRect()
        rect_item = QGraphicsRectItem(
            0, 0, t_rect.width() + 40, t_rect.height() + 20
        )
        rect_item.setPen(QPen(color, 3))
        text_item.setPos(20, 10)
        group.addToGroup(rect_item)
        group.addToGroup(text_item)
        group.setPos(pos)
        return group