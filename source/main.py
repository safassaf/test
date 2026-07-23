```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 程序启动入口

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QMessageBox

from app.config import APP_NAME, ensure_runtime_directories
from app.database import DatabaseManager
from app.services import ApplicationService
from app.ui.login_dialog import LoginDialog
from app.ui.main_window import MainWindow


def main() -> int:
    """初始化应用运行环境并启动主窗口。"""
    ensure_runtime_directories()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)

    try:
        database = DatabaseManager()
        database.initialize()
        service = ApplicationService(database)
        service.ensure_demo_data()
    except Exception as error:
        QMessageBox.critical(
            None,
            APP_NAME,
            f"软件初始化失败，无法打开数据库或创建示例数据。\n\n详细信息：{error}",
        )
        return 1

    login_dialog = LoginDialog(service)
    if login_dialog.exec() != LoginDialog.Accepted:
        return 0

    window = MainWindow(service, login_dialog.current_user)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```