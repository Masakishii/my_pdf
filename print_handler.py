from PySide6.QtGui import QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QMessageBox


class PrintHandler:
    """印刷処理を担当する独立モジュール"""

    @staticmethod
    def print_scene(scene, parent_widget=None):
        if scene is None or scene.sceneRect().isEmpty():
            if parent_widget:
                QMessageBox.warning(
                    parent_widget,
                    "印刷エラー",
                    "印刷するデータがありません。",
                )
            return False

        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, parent_widget)

        if dialog.exec() == QPrintDialog.Accepted:
            painter = QPainter(printer)
            # シーン描画範囲を印刷領域に合わせてレンダリング
            scene.render(painter)
            painter.end()

            if parent_widget:
                QMessageBox.information(
                    parent_widget, "印刷", "印刷ジョブを送信しました。"
                )
            return True

        return False