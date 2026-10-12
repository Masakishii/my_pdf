import os
import sys
from PySide6.QtCore import QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPdfWriter, QPixmap, QUndoStack
from PySide6.QtWidgets import (
    QApplication,
    QColorDialog,
    QDialog,
    QFileDialog,
    QGraphicsPixmapItem,
    QGraphicsView,
    QInputDialog,
    QMainWindow,
    QMessageBox,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter

from cad_converter import CadConverter
from canvas import PdfDrawingScene, ResizablePixmapItem
from layers import LayerManager
from pdf_handler import PdfHandler
from print_handler import PrintHandler
from project_manager import ProjectManager
from shape_generator import ShapeGenerator
from stamp_manager import StampManagerDialog
from storage import StorageManager

import ui_builder


class ZoomableGraphicsView(QGraphicsView):
    """ズームとパン機能を持つメインビュー"""

    def __init__(self, scene, parent=None):
        super().__init__(scene, parent)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self._is_panning = False
        self._pan_start_pos = QPoint()
        self._prev_drag_mode = QGraphicsView.NoDrag

    def wheelEvent(self, event):
        if event.modifiers() & Qt.ControlModifier:
            self.scale(
                1.15 if event.angleDelta().y() > 0 else 0.85,
                1.15 if event.angleDelta().y() > 0 else 0.85,
            )
        else:
            super().wheelEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self._prev_drag_mode = self.dragMode()
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.setCursor(Qt.OpenHandCursor)
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Space and not event.isAutoRepeat():
            self.setDragMode(self._prev_drag_mode)
            self.unsetCursor()
        else:
            super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MiddleButton:
            self._is_panning = True
            self._pan_start_pos = event.position().toPoint()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_panning:
            curr = event.position().toPoint()
            delta = curr - self._pan_start_pos
            self._pan_start_pos = curr
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MiddleButton and self._is_panning:
            self._is_panning = False
            self.unsetCursor()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    """メインウィンドウクラス（イベントとファイル管理を担当）"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Canvas Tool (Full CAD Features Edition)")
        self.resize(1650, 950)

        # マネージャー系の初期化
        self.pdf_handler = PdfHandler()
        self.storage_manager = StorageManager()
        self.layer_manager = LayerManager()
        self.current_page = 0
        self.current_pdf_path = None

        self.undo_stack = QUndoStack(self)
        self.scene = PdfDrawingScene(self.undo_stack, self.layer_manager)
        self.view = ZoomableGraphicsView(self.scene, self)
        self.setCentralWidget(self.view)

        self.scene.selectionChanged.connect(self.on_selection_changed)

        self.auto_save_timer = QTimer(self)
        self.auto_save_timer.setInterval(300000)
        self.auto_save_timer.timeout.connect(self.on_auto_save)
        self.auto_save_timer.start()

        # UI部品の組み立て（ui_builder.py へ委譲）
        ui_builder.setup_ui(self)
        self.update_stamp_preview()

    # --- 各種アクションハンドラ ---
    def group_items(self):
        if self.scene.group_selected_items():
            self.log_cmd("グループ化しました")
        else:
            QMessageBox.information(self, "情報", "2つ以上選択してください。")

    def ungroup_items(self):
        self.scene.ungroup_selected_items()
        self.log_cmd("グループ解除しました")

    def delete_selected_items(self):
        selected = self.scene.selectedItems()
        if not selected:
            return
        for item in selected:
            self.scene.removeItem(item)
        self.log_cmd("選択要素を削除しました")

    def on_auto_save(self):
        if self.pdf_handler.is_open():
            path = self.storage_manager.create_auto_backup(self.pdf_handler)
            if path:
                self.log_cmd(f"自動バックアップ作成: {path}")

    def on_selection_changed(self):
        try:
            selected = self.scene.selectedItems()
        except RuntimeError:
            # ページクリア時や破棄時にC++オブジェクトが無効化されている場合は無視
            return

        for item in selected:
            if hasattr(self, "img_ratio_spin"):
                self.img_ratio_spin.blockSignals(True)
                val = (
                    int(item.scale_ratio)
                    if isinstance(item, ResizablePixmapItem)
                    else int(item.scale() * 100)
                )
                self.img_ratio_spin.setValue(val)
                self.img_ratio_spin.blockSignals(False)
                break

    def log_cmd(self, message):
        if hasattr(self, "cmd_widget"):
            self.cmd_widget.append_log(message)

    def open_stamp_manager(self):
        stamp_dir = os.path.join(self.storage_manager.data_dir, "stamps")
        dlg = StampManagerDialog(stamp_dir, self)
        if dlg.exec() == QDialog.Accepted and dlg.selected_stamp_path:
            pixmap = QPixmap(dlg.selected_stamp_path)
            if not pixmap.isNull():
                item = ResizablePixmapItem(pixmap)
                item.setPos(self.view.mapToScene(self.view.rect().center()))
                self.scene.apply_layer_to_item(item)
                self.scene.add_undo_command(item, "スタンプ挿入")

    def register_selected_as_stamp(self):
        if not self.scene.selectedItems():
            QMessageBox.warning(self, "警告", "図形を選択してください。")
            return
        name, ok = QInputDialog.getText(self, "スタンプ登録", "名称を入力:")
        if ok and name.strip():
            stamp_dir = os.path.join(self.storage_manager.data_dir, "stamps")
            os.makedirs(stamp_dir, exist_ok=True)
            path = os.path.join(stamp_dir, f"{name.strip()}.png")
            if self.scene.export_selected_to_stamp(path):
                QMessageBox.information(
                    self, "完了", f"スタンプ「{name.strip()}」を登録しました"
                )
            else:
                QMessageBox.critical(self, "エラー", "生成失敗")

    def save_project(self):
        path, _ = QFileDialog.getSaveFileName(self, "保存", "", "MyPDF (*.mypdf)")
        if path:
            ProjectManager.save_project(self.scene, self.current_pdf_path, path)

    def open_project(self):
        path, _ = QFileDialog.getOpenFileName(self, "開く", "", "MyPDF (*.mypdf)")
        if path:
            res = ProjectManager.load_project(path)
            if res:
                self.pdf_handler.open_pdf(res[0])
                self.current_pdf_path = res[0]
                self.load_current_page()
                for item in res[1]:
                    self.scene.addItem(item)

    def import_cad(self):
        if not CadConverter.is_available():
            return
        path, _ = QFileDialog.getOpenFileName(self, "DXF選択", "", "CAD (*.dxf)")
        if path:
            pdf_path = path + ".pdf"
            if CadConverter.convert_dxf_to_pdf(path, pdf_path):
                self.pdf_handler.open_pdf(pdf_path)
                self.current_pdf_path = pdf_path
                self.load_current_page()

    def export_cad(self):
        if not CadConverter.is_available():
            QMessageBox.warning(
                self, "エラー", "ezdxfがインストールされていません。"
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "DXFエクスポート", "", "CAD (*.dxf)"
        )
        if path:
            if CadConverter.export_to_dxf(self.scene, path):
                QMessageBox.information(self, "完了", "DXFとして保存しました。")

    def reset_zoom(self):
        self.view.resetTransform()

    # --- 色指定ダイアログ呼び出し ---
    def choose_pen_color(self):
        c = QColorDialog.getColor(self.scene.pen_color, self, "線色の選択")
        if c.isValid():
            self.scene.pen_color = c
            self.pen_color_btn.setStyleSheet(f"color: {c.name()};")
            self.on_style_changed()

    def choose_text_color(self):
        c = QColorDialog.getColor(self.scene.text_color, self, "文字色の選択")
        if c.isValid():
            self.scene.text_color = c
            self.text_color_btn.setStyleSheet(f"color: {c.name()};")
            self.on_style_changed()

    def choose_marker_color(self):
        c = QColorDialog.getColor(self.scene.marker_color, self, "マーカー色の選択")
        if c.isValid():
            self.scene.marker_color = c
            self.marker_color_btn.setStyleSheet(f"color: {c.name()};")
            self.on_style_changed()

    def choose_stamp_text_color(self):
        c = QColorDialog.getColor(self.scene.text_color, self, "スタンプ文字色の選択")
        if c.isValid():
            self.scene.text_color = c
            self.stamp_text_color_btn.setStyleSheet(f"color: {c.name()};")
            self.on_style_changed()

    def choose_stamp_border_color(self):
        c = QColorDialog.getColor(self.scene.stamp_border_color, self, "スタンプ枠色の選択")
        if c.isValid():
            self.scene.stamp_border_color = c
            self.stamp_border_color_btn.setStyleSheet(f"color: {c.name()};")
            self.on_style_changed()

    def on_stamp_preset_changed(self):
        preset = self.stamp_preset_combo.currentText()
        if preset != "直接入力...":
            self.stamp_text_input.setText(preset)
        self.on_style_changed()

    def update_stamp_preview(self):
        """スタンプ設定変更時にパネル内のプレビュー画像を更新"""
        if not hasattr(self, "stamp_preview_label"):
            return
        pixmap = ShapeGenerator.generate_stamp_pixmap(
            self.scene.stamp_type,
            self.scene.text_color,
            self.scene.stamp_border_color,
            self.scene.font_family,
            self.scene.text_size,
            self.scene.stamp_border_shape,
            self.scene.stamp_border_width,
            self.scene.stamp_border_style
        )
        scaled_pixmap = pixmap.scaled(
            self.stamp_preview_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.stamp_preview_label.setPixmap(scaled_pixmap)

    # --- スタイル変更時の全プロパティ同期処理 ---
    def on_style_changed(self):
        # 1. テキストプロパティ
        self.scene.font_family = self.font_combo.currentFont().family()
        self.scene.text_size = self.text_size_spin.value()
        self.scene.text_bold = self.bold_btn.isChecked()
        self.scene.text_italic = self.italic_btn.isChecked()

        # 2. ペン・線種プロパティ
        self.scene.pen_width = self.pen_width_spin.value()
        self.scene.pen_style = self.pen_style_combo.currentText()

        # 3. マーカープロパティ
        if hasattr(self, "marker_width_spin"):
            self.scene.marker_width = self.marker_width_spin.value()
        if hasattr(self, "marker_alpha_spin"):
            self.scene.marker_alpha = self.marker_alpha_spin.value()

        # 4. スタンププロパティ
        if hasattr(self, "stamp_text_input"):
            self.scene.stamp_type = self.stamp_text_input.text()
            self.scene.stamp_border_shape = self.stamp_border_shape_combo.currentText()
            self.scene.stamp_border_style = self.stamp_border_style_combo.currentText()  # 線種同期
            self.scene.stamp_border_width = self.stamp_border_width_spin.value()
            self.update_stamp_preview()

        # 5. スナップ角度
        snap_map = [0, 15, 45, 90]
        self.scene.snap_angle = snap_map[self.snap_combo.currentIndex()]

        # 6. 矢印＆引き出し線プロパティ
        self.scene.arrow_size = self.arrow_size_spin.value()
        shape_map = ["none", "open", "filled", "dot", "tick"]
        self.scene.start_arrow_shape = shape_map[
            self.start_arrow_combo.currentIndex()
        ]
        self.scene.end_arrow_shape = shape_map[
            self.end_arrow_combo.currentIndex()
        ]

        # 7. 多角形プロパティ
        self.scene.polygon_sides = self.poly_sides_spin.value()

        # 8. ハッチングプロパティ
        self.scene.hatch_enabled = self.hatch_check.isChecked()
        hp_map = [
            "SINGLE", "CROSS", "DOTS", "SOLID", "HORIZ", "VERT", "SAND", "BRICK"
        ]
        self.scene.hatch_pattern = hp_map[self.hatch_pattern_combo.currentIndex()]
        self.scene.hatch_angle = self.hatch_angle_spin.value()
        self.scene.hatch_spacing = self.hatch_spacing_spin.value()

        # 9. 雲マークプロパティ
        self.scene.cloud_arc_length = self.cloud_arc_spin.value()
        self.scene.cloud_invert = self.cloud_invert_chk.isChecked()

        # 選択中のアイテムに更新内容を適用
        self.scene.update_selected_items_style()

    def on_snap_toggled(self, checked):
        self.scene.snap_manager.enabled = checked

    def on_guide_toggled(self, checked):
        self.scene.snap_manager.show_guides = checked
        if not checked:
            self.scene.snap_manager.clear_guides()

    def set_drawing_mode(self, mode):
        self.scene.set_mode(mode)
        if mode in self.mode_actions:
            self.mode_actions[mode].setChecked(True)
        self.view.setDragMode(
            QGraphicsView.RubberBandDrag
            if mode == "select"
            else (
                QGraphicsView.ScrollHandDrag
                if mode == "pan"
                else QGraphicsView.NoDrag
            )
        )

    def open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "PDF選択", "", "PDF (*.pdf)")
        if path:
            self.pdf_handler.open_pdf(path)
            self.current_pdf_path = path
            self.load_current_page()

    # --- 印刷・出力処理 ---
    def print_current_view(self):
        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, self)
        if dialog.exec() == QDialog.Accepted:
            painter = QPainter(printer)
            if (
                hasattr(self.scene, "print_area_rect")
                and self.scene.print_area_rect
            ):
                source_rect = self.scene.print_area_rect
                self.scene.print_area_item.setVisible(False)
            else:
                source_rect = self.scene.sceneRect()

            target_rect = printer.pageRect(QPrinter.DevicePixel)
            self.scene.render(painter, target_rect, source_rect)
            painter.end()

            if (
                hasattr(self.scene, "print_area_rect")
                and self.scene.print_area_rect
            ):
                self.scene.print_area_item.setVisible(True)
            self.log_cmd("印刷を実行しました")

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "PDFエクスポート", "", "PDF (*.pdf)"
        )
        if not path:
            return

        writer = QPdfWriter(path)
        writer.setResolution(300)
        painter = QPainter(writer)

        if hasattr(self.scene, "print_area_rect") and self.scene.print_area_rect:
            source_rect = self.scene.print_area_rect
            self.scene.print_area_item.setVisible(False)
        else:
            source_rect = self.scene.sceneRect()

        target_rect = QRectF(0, 0, writer.width(), writer.height())
        self.scene.render(painter, target_rect, source_rect)
        painter.end()

        if hasattr(self.scene, "print_area_rect") and self.scene.print_area_rect:
            self.scene.print_area_item.setVisible(True)

        self.log_cmd(f"PDFエクスポート完了: {path}")
        QMessageBox.information(self, "完了", "高画質PDFを書き出しました。")

    def load_current_page(self):
        pixmap = self.pdf_handler.render_page(self.current_page)
        if not pixmap:
            return
        self.scene.clear()
        self.undo_stack.clear()
        pdf_item = QGraphicsPixmapItem(pixmap)
        pdf_item.setZValue(-1)
        pdf_item.setAcceptedMouseButtons(Qt.NoButton)
        self.scene.addItem(pdf_item)
        self.scene.setSceneRect(QRectF(pixmap.rect()))
        self.reset_zoom()
        self.page_label.setText(
            f" {self.current_page + 1} / {self.pdf_handler.get_page_count()} "
        )

    def prev_page(self):
        if self.pdf_handler.is_open() and self.current_page > 0:
            self.current_page -= 1
            self.load_current_page()

    def next_page(self):
        if (
            self.pdf_handler.is_open()
            and self.current_page < self.pdf_handler.get_page_count() - 1
        ):
            self.current_page += 1
            self.load_current_page()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())