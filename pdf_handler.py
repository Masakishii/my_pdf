import os
import shutil
import pymupdf
from PySide6.QtGui import QImage, QPixmap


class PdfHandler:
    """PDFファイルの管理・レンダリング・ページ編集処理"""

    def __init__(self):
        self.doc = None
        self.file_path = None

    def open_pdf(self, file_path):
        """PDFファイルを開く"""
        self.file_path = file_path
        self.doc = pymupdf.open(file_path)

    def is_open(self):
        return self.doc is not None

    def get_page_count(self):
        """総ページ数を取得"""
        if not self.doc:
            return 0
        return len(self.doc)

    def render_page(self, page_num=0, dpi=150):
        """指定されたページをQPixmap画像としてレンダリング"""
        if not self.doc or page_num < 0 or page_num >= len(self.doc):
            return None
        page = self.doc.load_page(page_num)
        pix = page.get_pixmap(dpi=dpi)
        qimg = QImage(
            pix.samples, pix.width, pix.height, pix.stride, QImage.Format_RGB888
        )
        return QPixmap.fromImage(qimg)

    def merge_pdf(self, other_file_path):
        """別のPDFファイルを現在のドキュメントの末尾に結合"""
        if not self.doc:
            return False
        other_doc = pymupdf.open(other_file_path)
        self.doc.insert_pdf(other_doc)
        other_doc.close()
        return True

    def delete_page(self, page_num):
        """指定されたページを削除"""
        if not self.doc or page_num < 0 or page_num >= len(self.doc):
            return False
        if len(self.doc) <= 1:
            return False
        self.doc.delete_page(page_num)
        return True

    def save_pdf(self, save_path=None):
        """安全なアトミック保存（上書きエラーを防止）"""
        if not self.doc:
            return False

        target_path = save_path if save_path else self.file_path
        if not target_path:
            return False

        # 同一ファイルへの上書き保存の場合
        if (
            self.file_path
            and os.path.abspath(target_path) == os.path.abspath(self.file_path)
        ):
            temp_path = target_path + ".tmp"
            try:
                # 一時ファイルに完全保存
                self.doc.save(
                    temp_path, incremental=False, deflate=True, garbage=3
                )
                self.doc.close()
                # ファイルを置き換えて開き直す
                shutil.move(temp_path, target_path)
                self.doc = pymupdf.open(target_path)
                self.file_path = target_path
                return True
            except Exception as e:
                print("Save Error:", e)
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                self.doc = pymupdf.open(target_path)
                return False
        else:
            try:
                self.doc.save(
                    target_path, incremental=False, deflate=True, garbage=3
                )
                return True
            except Exception as e:
                print("Save As Error:", e)
                return False