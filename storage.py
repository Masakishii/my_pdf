import os
import shutil
import sqlite3
from datetime import datetime
import pymupdf


def get_app_dir():
    """実行環境の基準ディレクトリを取得（USB対応）"""
    import sys

    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


class StorageManager:
    """PDF保存、SQLiteプロジェクト保存、自動バックアップの一括管理"""

    def __init__(self):
        self.base_dir = get_app_dir()
        self.data_dir = os.path.join(self.base_dir, "data")
        self.backup_dir = os.path.join(self.data_dir, "backups")
        self.db_path = os.path.join(self.data_dir, "portable.db")

        os.makedirs(self.backup_dir, exist_ok=True)
        self._init_sqlite()

    def _init_sqlite(self):
        """ポータブルSQLiteの初期化"""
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
        """指定タイミングでの自動バックアップ保存"""
        if not pdf_handler or not pdf_handler.is_open():
            return None

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"autosave_{timestamp}.pdf"
        backup_path = os.path.join(self.backup_dir, backup_filename)

        try:
            pdf_handler.doc.save(
                backup_path, incremental=False, deflate=True, garbage=3
            )
            return backup_path
        except Exception as e:
            print("Auto Backup Error:", e)
            return None

    def export_pdf_with_annotations(self, pdf_handler, scene, output_path):
        """背景PDFとキャンバス上の描画注釈を高画質で単一PDFにエクスポート保存"""
        if not pdf_handler.is_open():
            return False

        try:
            # 1. 現在のシーン全体を画像（PNG）として作成
            scene_rect = scene.sceneRect()
            img_w, img_h = int(scene_rect.width()), int(scene_rect.height())

            from PySide6.QtCore import QRectF
            from PySide6.QtGui import QImage, QPainter

            image = QImage(img_w, img_h, QImage.Format_ARGB32)
            image.fill(0)  # 透明背景

            painter = QPainter(image)
            scene.render(painter, QRectF(0, 0, img_w, img_h), scene_rect)
            painter.end()

            temp_img_path = os.path.join(self.data_dir, "temp_annotation.png")
            image.save(temp_img_path)

            # 2. PyMuPDFでPDFへ注釈画像を重ねて出力
            doc = pymupdf.open(pdf_handler.file_path)
            page = doc[pdf_handler.current_page_idx]

            rect = pymupdf.Rect(0, 0, page.rect.width, page.rect.height)
            page.insert_image(rect, filename=temp_img_path)

            doc.save(output_path, incremental=False, deflate=True)
            doc.close()

            if os.path.exists(temp_img_path):
                os.remove(temp_img_path)
            return True
        except Exception as e:
            print("Export PDF Error:", e)
            return False