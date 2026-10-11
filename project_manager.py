import json
import os
from PySide6.QtCore import QBuffer, QByteArray, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsItemGroup,
    QGraphicsLineItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsRectItem,
)

from canvas import EditableTextItem, ResizablePixmapItem
from table_editor import CustomTableGraphicsItem


class ProjectManager:

    @staticmethod
    def save_project(scene, current_pdf_path, project_path):
        """現在のキャンバス状態を再編集可能な形式で保存"""
        data = {"pdf_path": current_pdf_path, "items": []}

        for item in scene.items():
            # 背景のPDF画像（Z=-1）は保存対象外
            if item.zValue() == -1 and isinstance(item, QGraphicsPixmapItem):
                continue
            # スナップ用のピンクのガイドラインは保存対象外
            if getattr(item, "_is_guide", False):
                continue
            # トップレベルのアイテムのみ処理（グループの子要素はスキップ）
            if item.parentItem() is not None:
                continue

            item_data = ProjectManager._serialize_item(item)
            if item_data:
                data["items"].append(item_data)

        with open(project_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True

    @staticmethod
    def load_project(project_path):
        """保存されたプロジェクトデータからアイテムを復元"""
        if not os.path.exists(project_path):
            return None

        with open(project_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        pdf_path = data.get("pdf_path")
        items_to_add = []
        for d in data.get("items", []):
            item = ProjectManager._deserialize_item(d)
            if item:
                items_to_add.append(item)

        return pdf_path, items_to_add

    @staticmethod
    def _serialize_item(item):
        d = {}
        d["pos"] = [item.pos().x(), item.pos().y()]
        d["z"] = item.zValue()
        d["layer"] = getattr(item, "_layer_name", "デフォルト")
        d["visible"] = item.isVisible()
        d["rotation"] = item.rotation()
        d["scale"] = item.scale()

        if isinstance(item, EditableTextItem):
            d["type"] = "text"
            d["text"] = item.toPlainText()
            font = item.font()
            d["font"] = {
                "family": font.family(),
                "size": font.pointSize(),
                "bold": font.bold(),
                "italic": font.italic(),
            }
            d["color"] = item.defaultTextColor().name(QColor.HexArgb)
            return d

        # 注意: CustomTableGraphicsItem は QGraphicsItemGroup を継承しているため、
        # 通常の group の判定より先に判定する必要があります。
        elif isinstance(item, CustomTableGraphicsItem):
            d["type"] = "custom_table"
            d["table_data"] = item.table_data
            d["cell_w"] = item.cell_w
            d["cell_h"] = item.cell_h
            d["pen"] = ProjectManager._serialize_pen(item.pen)
            d["font"] = {
                "family": item.font.family(),
                "size": item.font.pointSize(),
                "bold": item.font.bold(),
                "italic": item.font.italic(),
            }
            d["color"] = item.text_color.name(QColor.HexArgb)
            return d

        elif isinstance(item, QGraphicsLineItem):
            d["type"] = "line"
            line = item.line()
            d["line"] = [line.x1(), line.y1(), line.x2(), line.y2()]
            d["pen"] = ProjectManager._serialize_pen(item.pen())
            return d

        elif isinstance(item, QGraphicsRectItem):
            d["type"] = "rect"
            rect = item.rect()
            d["rect"] = [rect.x(), rect.y(), rect.width(), rect.height()]
            d["pen"] = ProjectManager._serialize_pen(item.pen())
            d["brush"] = ProjectManager._serialize_brush(item.brush())
            return d

        elif isinstance(item, QGraphicsEllipseItem):
            d["type"] = "ellipse"
            rect = item.rect()
            d["rect"] = [rect.x(), rect.y(), rect.width(), rect.height()]
            d["pen"] = ProjectManager._serialize_pen(item.pen())
            d["brush"] = ProjectManager._serialize_brush(item.brush())
            return d

        elif isinstance(item, QGraphicsPathItem):
            d["type"] = "path"
            d["path"] = ProjectManager._serialize_path(item.path())
            d["pen"] = ProjectManager._serialize_pen(item.pen())
            d["brush"] = ProjectManager._serialize_brush(item.brush())
            d["is_arrow"] = getattr(item, "_is_arrow", False)
            return d

        elif isinstance(item, ResizablePixmapItem):
            d["type"] = "image"
            d["scale_ratio"] = getattr(item, "scale_ratio", 100.0)
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QBuffer.WriteOnly)
            item.original_pixmap.save(buf, "PNG")
            d["image_b64"] = ba.toBase64().data().decode()
            return d

        elif isinstance(item, QGraphicsItemGroup):
            d["type"] = "group"
            d["children"] = []
            for child in item.childItems():
                cd = ProjectManager._serialize_item(child)
                if cd:
                    d["children"].append(cd)
            return d

        return None

    @staticmethod
    def _deserialize_item(d):
        t = d.get("type")
        item = None

        if t == "text":
            item = EditableTextItem(d["text"])
            f = d["font"]
            font = QFont(f["family"], f["size"])
            font.setBold(f["bold"])
            font.setItalic(f["italic"])
            item.setFont(font)
            item.setDefaultTextColor(QColor(d["color"]))

        elif t == "custom_table":
            pen = ProjectManager._deserialize_pen(d["pen"])
            f = d["font"]
            font = QFont(f["family"], f["size"])
            font.setBold(f["bold"])
            font.setItalic(f["italic"])
            color = QColor(d["color"])

            item = CustomTableGraphicsItem(
                table_data=d["table_data"],
                cell_w=d.get("cell_w", 100),
                cell_h=d.get("cell_h", 30),
                pen=pen,
                font=font,
                text_color=color,
            )

        elif t == "line":
            l = d["line"]
            item = QGraphicsLineItem(l[0], l[1], l[2], l[3])
            item.setPen(ProjectManager._deserialize_pen(d["pen"]))

        elif t == "rect":
            r = d["rect"]
            item = QGraphicsRectItem(r[0], r[1], r[2], r[3])
            item.setPen(ProjectManager._deserialize_pen(d["pen"]))
            item.setBrush(ProjectManager._deserialize_brush(d["brush"]))

        elif t == "ellipse":
            r = d["rect"]
            item = QGraphicsEllipseItem(r[0], r[1], r[2], r[3])
            item.setPen(ProjectManager._deserialize_pen(d["pen"]))
            item.setBrush(ProjectManager._deserialize_brush(d["brush"]))

        elif t == "path":
            path = ProjectManager._deserialize_path(d["path"])
            item = QGraphicsPathItem(path)
            item.setPen(ProjectManager._deserialize_pen(d["pen"]))
            item.setBrush(ProjectManager._deserialize_brush(d["brush"]))
            item._is_arrow = d.get("is_arrow", False)

        elif t == "image":
            ba = QByteArray.fromBase64(d["image_b64"].encode())
            pix = QPixmap()
            pix.loadFromData(ba, "PNG")
            item = ResizablePixmapItem(pix)
            item.scale_ratio = d.get("scale_ratio", 100.0)
            item._apply_scale()

        elif t == "group":
            item = QGraphicsItemGroup()
            for cd in d.get("children", []):
                child = ProjectManager._deserialize_item(cd)
                if child:
                    item.addToGroup(child)

        if item:
            item.setPos(d["pos"][0], d["pos"][1])
            item.setZValue(d.get("z", 0))
            item._layer_name = d.get("layer", "デフォルト")
            item.setVisible(d.get("visible", True))

            if "scale" in d:
                item.setScale(d["scale"])

            if "rotation" in d and d["rotation"] != 0:
                item.setTransformOriginPoint(item.boundingRect().center())
                item.setRotation(d["rotation"])

            item.setFlags(
                QGraphicsItem.ItemIsSelectable
                | QGraphicsItem.ItemIsMovable
                | QGraphicsItem.ItemSendsGeometryChanges
            )
            if isinstance(item, QGraphicsItemGroup):
                # 表アイテム（CustomTableGraphicsItem）以外は、子要素のイベントを遮断する（グループとして扱う）
                if not isinstance(item, CustomTableGraphicsItem):
                    item.setHandlesChildEvents(True)

        return item

    @staticmethod
    def _serialize_pen(pen):
        return {
            "color": pen.color().name(QColor.HexArgb),
            "width": pen.width(),
            "style": int(pen.style().value),
        }

    @staticmethod
    def _deserialize_pen(d):
        pen = QPen()
        pen.setColor(QColor(d["color"]))
        pen.setWidth(d["width"])
        pen.setStyle(Qt.PenStyle(d["style"]))
        return pen

    @staticmethod
    def _serialize_brush(brush):
        return {
            "color": (
                brush.color().name(QColor.HexArgb)
                if brush.style() != Qt.NoBrush
                else "#00000000"
            ),
            "style": int(brush.style().value),
        }

    @staticmethod
    def _deserialize_brush(d):
        brush = QBrush()
        brush.setColor(QColor(d["color"]))
        try:
            brush.setStyle(Qt.BrushStyle(d["style"]))
        except Exception:
            brush.setStyle(Qt.NoBrush)
        return brush

    @staticmethod
    def _serialize_path(path):
        elements = []
        for i in range(path.elementCount()):
            elem = path.elementAt(i)
            elements.append(
                {"type": int(elem.type.value), "x": elem.x, "y": elem.y}
            )
        return elements

    @staticmethod
    def _deserialize_path(elements):
        path = QPainterPath()
        for i, e in enumerate(elements):
            t, x, y = e["type"], e["x"], e["y"]
            if t == 0:
                path.moveTo(x, y)
            elif t == 1:
                path.lineTo(x, y)
            elif t == 2 and i + 2 < len(elements):
                path.cubicTo(
                    x,
                    y,
                    elements[i + 1]["x"],
                    elements[i + 1]["y"],
                    elements[i + 2]["x"],
                    elements[i + 2]["y"],
                )
        return path