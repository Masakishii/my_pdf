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
from measurement import MeasurementTool, ScaleManager


def resolve_stamp_text(text: str) -> str:
    """スタンプ文字列内のプレースホルダー（{date}等）を現在日時に置換"""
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
        self.marker_alpha = 110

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
            scene=self,
            scale_manager=self.scale_manager,
            apply_layer_func=self.apply_layer_to_item,
            add_command_func=self.add_undo_command,
        )

        self.selectionChanged.connect(self.update_selected_items_style)

    def group_selected_items(self):
        """選択されている複数のオブジェクトをグループ化"""
        selected = self.selectedItems()
        if len(selected) < 2:
            return None

        group = QGraphicsItemGroup()

        # 各アイテムの選択を一旦解除してグループへ登録
        for item in selected:
            item.setSelected(False)
            group.addToGroup(item)

        self.addItem(group)
        self.apply_layer_to_item(group)
        group.setSelected(True)
        self.add_undo_command(group, "オブジェクトをグループ化")
        return group

    def ungroup_selected_items(self):
        """選択されたグループを分解"""
        selected = self.selectedItems()
        for item in selected:
            if isinstance(item, QGraphicsItemGroup):
                items_in_group = item.childItems()
                self.destroyItemGroup(item)
                for child in items_in_group:
                    child.setSelected(True)

    def set_selected_items_scale(self, ratio_percent):
        """選択アイテム（画像・グループ・文字スタンプ含む）の拡大縮小"""
        selected = self.selectedItems()
        scale_val = max(0.1, float(ratio_percent) / 100.0)

        for item in selected:
            if isinstance(item, ResizablePixmapItem):
                item.set_by_ratio(ratio_percent)
            else:
                # グループや図形・テキスト等の等倍スケール変更
                item.setScale(scale_val)

    def export_selected_to_stamp(self, save_path):
        """選択アイテム（グループ対応）を日付処理を含めて透明PNGスタンプとして保存"""
        selected = self.selectedItems()
        if not selected:
            return False

        # グループやテキスト内の日付プレースホルダーを更新
        for item in selected:
            self._update_item_date_placeholders(item)

        bounding_rect = QRectF()
        for item in selected:
            bounding_rect = bounding_rect.united(item.sceneBoundingRect())

        bounding_rect.adjust(-10, -10, 10, 10)

        w = int(bounding_rect.width())
        h = int(bounding_rect.height())

        if w <= 0 or h <= 0:
            return False

        image = QImage(w, h, QImage.Format_ARGB32)
        image.fill(Qt.transparent)

        self.clearSelection()

        painter = QPainter(image)
        self.render(
            painter,
            target=QRectF(0, 0, w, h),
            source=bounding_rect,
        )
        painter.end()

        for item in selected:
            item.setSelected(True)

        image.save(save_path, "PNG")
        return True

    def _update_item_date_placeholders(self, item):
        """アイテム内の日付プレースホルダーを処理"""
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

        if isinstance(item, QGraphicsItemGroup):
            item.setHandlesChildEvents(True)

    def add_undo_command(self, item, name):
        command = AddItemCommand(self, item, name)
        self.undo_stack.push(command)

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

    def get_current_brush(self):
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
        dx = current.x() - start.x()
        dy = current.y() - start.y()
        length = math.hypot(dx, dy)
        if length == 0:
            return current

        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)

        snapped_deg = round(angle_deg / step) * step
        snapped_rad = math.radians(snapped_deg)

        new_x = start.x() + length * math.cos(snapped_rad)
        new_y = start.y() + length * math.sin(snapped_rad)
        return QPointF(new_x, new_y)

    def update_layer_visibility_and_lock(self, layer_name, visible, locked):
        for item in self.items():
            if getattr(item, "_layer_name", None) == layer_name:
                item.setVisible(visible)
                item.setFlag(QGraphicsItem.ItemIsMovable, not locked)
                item.setFlag(QGraphicsItem.ItemIsSelectable, not locked)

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

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            selected = self.selectedItems()
            for item in selected:
                self.removeItem(item)
            return

        if event.key() == Qt.Key_Escape:
            if self.mode == "polyline":
                self._finish_polyline(cancelled=True)
                return
            elif self.mode == "marker":
                if self.temp_item:
                    self.removeItem(self.temp_item)
                    self.temp_item = None
                self.marker_path = None
                return

        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        pos = event.scenePos()

        if self.measurement_tool.handle_press(self.mode, pos, event):
            return

        if self.mode == "marker":
            if event.button() == Qt.LeftButton:
                self.marker_path = QPainterPath(pos)
                self.temp_item = QGraphicsPathItem()

                m_color = QColor(self.pen_color)
                m_color.setAlpha(self.marker_alpha)
                pen = QPen(
                    m_color,
                    self.marker_width,
                    Qt.SolidLine,
                    Qt.RoundCap,
                    Qt.RoundJoin,
                )

                self.temp_item.setPen(pen)
                self.addItem(self.temp_item)
                return

        if self.mode == "polyline":
            if event.button() == Qt.RightButton:
                self._finish_polyline(cancelled=False)
                return
            elif event.button() == Qt.LeftButton:
                is_shift = bool(event.modifiers() & Qt.ShiftModifier)
                if self.polyline_points:
                    pos = self._apply_angle_snap(
                        self.polyline_points[-1], pos, force_snap=is_shift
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

        if self.mode == "text":
            text_str, ok = QInputDialog.getText(
                None, "テキスト入力", "文字を入力してください:"
            )
            if ok and text_str:
                display_text = resolve_stamp_text(text_str)
                text_item = EditableTextItem(display_text)
                text_item.setPos(pos)
                text_item.setFont(self.get_current_font())
                text_item.setDefaultTextColor(self.text_color)

                self.apply_layer_to_item(text_item)
                self.add_undo_command(text_item, "テキスト追加")
            return

        elif self.mode == "image":
            file_path, _ = QFileDialog.getOpenFileName(
                None, "画像を選択", "", "Image Files (*.png *.jpg *.jpeg *.bmp)"
            )
            if file_path:
                pixmap = QPixmap(file_path)
                if not pixmap.isNull():
                    ratio, ok = QInputDialog.getInt(
                        None,
                        "画像サイズ設定",
                        "挿入倍率 (%) を指定:",
                        value=100,
                        minValue=10,
                        maxValue=500,
                    )
                    pixmap_item = ResizablePixmapItem(pixmap)
                    pixmap_item.setPos(pos)
                    if ok:
                        pixmap_item.set_by_ratio(float(ratio))

                    self.apply_layer_to_item(pixmap_item)
                    self.add_undo_command(pixmap_item, "画像挿入")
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
        curr = event.scenePos()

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
            self._update_polyline_temp_path(snapped_curr)
            return

        if self.temp_item and self.start_point:
            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_curr = self._apply_angle_snap(
                self.start_point, curr, force_snap=is_shift
            )

            w = curr.x() - self.start_point.x()
            h = curr.y() - self.start_point.y()
            if (
                self.mode in ["rect", "ellipse", "triangle", "polygon", "cloud"]
                and is_shift
            ):
                side = max(abs(w), abs(h))
                w = side if w >= 0 else -side
                h = side if h >= 0 else -side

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

    def mouseDoubleClickEvent(self, event):
        if self.mode == "polyline":
            self._finish_polyline(cancelled=False)
            return
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):
        if self.measurement_tool.handle_release(
            self.mode, event.scenePos(), event
        ):
            return

        if self.mode == "marker" and self.temp_item and self.marker_path:
            m_color = QColor(self.pen_color)
            m_color.setAlpha(self.marker_alpha)
            pen = QPen(
                m_color,
                self.marker_width,
                Qt.SolidLine,
                Qt.RoundCap,
                Qt.RoundJoin,
            )

            final_item = QGraphicsPathItem(self.marker_path)
            final_item.setPen(pen)

            self.removeItem(self.temp_item)
            self.temp_item = None
            self.marker_path = None

            self.apply_layer_to_item(final_item)
            self.add_undo_command(final_item, "マーカー描画")
            return

        if self.mode == "polyline":
            return

        if self.temp_item and event.button() == Qt.LeftButton:
            self.removeItem(self.temp_item)
            end_point = event.scenePos()

            is_shift = bool(event.modifiers() & Qt.ShiftModifier)
            snapped_end = self._apply_angle_snap(
                self.start_point, end_point, force_snap=is_shift
            )

            w = end_point.x() - self.start_point.x()
            h = end_point.y() - self.start_point.y()
            if (
                self.mode in ["rect", "ellipse", "triangle", "polygon", "cloud"]
                and is_shift
            ):
                side = max(abs(w), abs(h))
                w = side if w >= 0 else -side
                h = side if h >= 0 else -side

            rect = QRectF(
                self.start_point.x(), self.start_point.y(), w, h
            ).normalized()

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
                        None, "マルチ引出し線", "注釈文字を入力:"
                    )
                    if ok and text_str:
                        path_item = QGraphicsPathItem(
                            self._create_leader_path(
                                self.start_point, snapped_end
                            )
                        )
                        path_item.setPen(pen)

                        display_text = resolve_stamp_text(text_str)
                        text_item = EditableTextItem(display_text)
                        text_item.setFont(self.get_current_font())
                        text_item.setDefaultTextColor(self.pen_color)

                        is_left = snapped_end.x() < self.start_point.x()
                        landing_length = 30.0
                        landing_x = (
                            snapped_end.x() - landing_length
                            if is_left
                            else snapped_end.x() + landing_length
                        )

                        t_width = text_item.boundingRect().width()
                        if is_left:
                            text_item.setPos(
                                landing_x - t_width - 4, snapped_end.y() - 14
                            )
                        else:
                            text_item.setPos(
                                landing_x + 4, snapped_end.y() - 14
                            )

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
                self.add_undo_command(final_item, "図形描画")

            self.temp_item = None
            self.start_point = None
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

            final_item = QGraphicsPathItem(path)
            final_item.setPen(self.get_current_pen())
            self.apply_layer_to_item(final_item)
            self.add_undo_command(final_item, "連続線描画")

        self.polyline_points.clear()

    def _create_triangle_path(self, rect):
        path = QPainterPath()
        path.moveTo(rect.center().x(), rect.top())
        path.lineTo(rect.right(), rect.bottom())
        path.lineTo(rect.left(), rect.bottom())
        path.closeSubpath()
        return path

    def _create_polygon_path(self, rect):
        path = QPainterPath()
        cx, cy = rect.center().x(), rect.center().y()
        rx, ry = rect.width() / 2, rect.height() / 2
        sides = self.polygon_sides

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

    def _create_arrow_path(self, start, end, start_shape, end_shape):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)

        angle = math.atan2(end.y() - start.y(), end.x() - start.x())
        size = float(self.arrow_size)

        def add_head(pt, a, shape):
            rad = math.pi / 6
            if shape == "open":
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
            elif shape == "filled":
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
            elif shape == "dot":
                path.addEllipse(pt, size / 2.5, size / 2.5)
            elif shape == "tick":
                p1 = pt + QPointF(size / 2, -size / 2)
                p2 = pt + QPointF(-size / 2, size / 2)
                path.moveTo(p1)
                path.lineTo(p2)

        add_head(end, angle, end_shape)
        add_head(start, angle + math.pi, start_shape)
        return path

    def _create_leader_path(self, start, end):
        path = QPainterPath()
        path.moveTo(start)
        path.lineTo(end)

        landing_length = 30.0
        landing_x = (
            end.x() - landing_length
            if end.x() < start.x()
            else end.x() + landing_length
        )
        path.lineTo(landing_x, end.y())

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

        display_text = resolve_stamp_text(stamp_type)

        text_item = EditableTextItem(display_text)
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