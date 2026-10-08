from PySide6.QtGui import QUndoCommand


class AddItemCommand(QUndoCommand):
    """オブジェクト追加のUndo/Redoコマンド"""

    def __init__(self, scene, item, text="オブジェクト追加"):
        super().__init__(text)
        self.scene = scene
        self.item = item

    def redo(self):
        self.scene.addItem(self.item)

    def undo(self):
        self.scene.removeItem(self.item)