from PySide6.QtWidgets import QGraphicsItemGroup, QGraphicsRectItem

def create_table_group(pos, rows, cols, cell_w, cell_h, pen, font, text_color, text_item_class):
    """指定された行・列・サイズで表（グループ）を自動生成する"""
    group = QGraphicsItemGroup()
    
    for r in range(rows):
        for c in range(cols):
            # セル枠の作成
            rect = QGraphicsRectItem(c * cell_w, r * cell_h, cell_w, cell_h)
            rect.setPen(pen)
            group.addToGroup(rect)
            
            # セル内テキストの作成（ダブルクリックで編集可能）
            text = text_item_class("テキスト")
            text.setFont(font)
            text.setDefaultTextColor(text_color)
            text.setPos(c * cell_w + 4, r * cell_h + 4)
            group.addToGroup(text)
            
    group.setPos(pos)
    return group