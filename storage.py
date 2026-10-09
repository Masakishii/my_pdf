import os
import sqlite3
from datetime import datetime
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainter
import pymupdf


def get_app_dir():
    import sys

    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


class StorageManager:
    """PDF保存・エクスポート・自動バックアップ管理"""

    def __init__(self):
        self.base_dir = get_app_dir()
        self.data_dir = os.path.join(self.base_dir, "data")
        self.backup_dir = os.path.join(self.data_dir, "backups")
        self.db_path = os.path.join(self.data_dir, "portable.db")

        os.makedirs(self.backup_dir, exist_ok=True)
        self._init_sqlite()

    def _init_sqlite(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS project_info (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """
        )
        conn.commit()
        conn.close()

    def create_auto_backup(self, pdf_handler):
        """定期自動バックアップ"""
        if not pdf_handler or not pdf_handler.is_open():
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(
            self.backup_dir, f"autosave_{timestamp}.pdf"
        )

        try:
            pdf_handler.doc.save(
                backup_path, incremental=False, deflate=True, garbage=3
            )
            return backup_path
        except Exception as e:
            print("Auto Backup Error:", e)
            return None

    def export_pdf_with_annotations(
        self, pdf_handler, scene, current_page_idx, output_path
    ):
        """元PDFのテキスト・ベクトル構造・全ページを保持し、注釈のみを透明合成して保存"""
        if not pdf_handler or not pdf_handler.is_open():
            return False

        pdf_item = None
        try:
            # 1. 背景PDFレンダリング画像（ZValue == -1）を一時的に非表示化
            for item in scene.items():
                if item.zValue() == -1:
                    pdf_item = item
                    break

            if pdf_item:
                pdf_item.setVisible(False)

            scene_rect = scene.sceneRect()
            img_w = int(scene_rect.width())
            img_h = int(scene_rect.height())

            if img_w <= 0 or img_h <= 0:
                if pdf_item:
                    pdf_item.setVisible(True)
                return False

            # 2. 注釈のみを透明背景（ARGB32）にレンダー
            image = QImage(img_w, img_h, QImage.Format_ARGB32)
            image.fill(Qt.transparent)

            painter = QPainter(image)
            scene.render(painter, QRectF(0, 0, img_w, img_h), scene_rect)
            painter.end()

            # 背景PDFを再表示に戻す
            if pdf_item:
                pdf_item.setVisible(True)

            temp_img_path = os.path.join(self.data_dir, "temp_annotations.png")
            image.save(temp_img_path, "PNG")

            # 3. 元のPDFドキュメントを開き、現在のページの上に透明注釈画像をオーバーレイ合成
            doc = pymupdf.open(pdf_handler.file_path)
            if 0 <= current_page_idx < len(doc):
                page = doc[current_page_idx]
                page.insert_image(page.rect, filename=temp_img_path)

            doc.save(output_path, incremental=False, deflate=True)
            doc.close()

            if os.path.exists(temp_img_path):
                os.remove(temp_img_path)

            return True
        except Exception as e:
            print("Export PDF Error:", e)
            if pdf_item:
                pdf_item.setVisible(True)
            return False