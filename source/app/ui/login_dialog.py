```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 本地用户登录界面

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.config import APP_NAME
from app.services import ApplicationService


class LoginDialog(QDialog):
    """提供本地身份验证的登录对话框。"""

    def __init__(self, service: ApplicationService) -> None:
        super().__init__()
        self.service = service
        self.current_user = None
        self.setWindowTitle(f"{APP_NAME} - 用户登录")
        self.setMinimumWidth(420)

        title = QLabel(APP_NAME)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size:20px;font-weight:bold;color:#1565c0;")

        hint = QLabel("请输入本地账户信息登录系统。\n默认演示账户：admin / admin123")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("color:#546e7a;")

        self.username_edit = QLineEdit("admin")
        self.password_edit = QLineEdit("admin123")
        self.password_edit.setEchoMode(QLineEdit.Password)

        form = QFormLayout()
        form.addRow("用户名：", self.username_edit)
        form.addRow("密码：", self.password_edit)

        login_button = QPushButton("登录系统")
        login_button.clicked.connect(self.login)
        self.password_edit.returnPressed.connect(self.login)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(hint)
        layout.addLayout(form)
        layout.addWidget(login_button)

    def login(self) -> None:
        """验证账号密码，成功后关闭登录窗口。"""
        username = self.username_edit.text().strip()
        password = self.password_edit.text()
        if not username or not password:
            QMessageBox.warning(self, APP_NAME, "用户名和密码不能为空。")
            return
        user = self.service.authenticate(username, password)
        if not user:
            QMessageBox.warning(self, APP_NAME, "登录失败，用户名或密码错误。")
            return
        self.current_user = user
        self.accept()
```