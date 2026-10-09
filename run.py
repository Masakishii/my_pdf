import sys
import traceback

# エラー発生時に画面（ポップアップ）とコンソールにエラーを表示する設定
try:
    from PySide6.QtWidgets import QApplication, QMessageBox
    from main import MainWindow

    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

except Exception as e:
    error_msg = traceback.format_exc()

    # コンソールに出力
    print("--- 起動エラー発生 ---")
    print(error_msg)

    # ポップアップダイアログを表示
    try:
        if not QApplication.instance():
            app = QApplication(sys.argv)
        QMessageBox.critical(
            None, "起動エラー", f"以下のエラーで起動に失敗しました:\n\n{error_msg}"
        )
    except Exception:
        pass

    input("\nEnterキーを押すと閉じます...")