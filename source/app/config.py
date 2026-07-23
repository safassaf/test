```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 配置与运行目录管理模块

from pathlib import Path

APP_NAME = "智点析图像分割提示点生成与实验管理软件V1.0"
APP_VERSION = "V1.0"

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
EXPORT_DIR = ROOT_DIR / "exports"
BACKUP_DIR = ROOT_DIR / "backups"
DEMO_DIR = DATA_DIR / "demo_dataset"
DEMO_IMAGE_DIR = DEMO_DIR / "images"
DEMO_MASK_DIR = DEMO_DIR / "masks"
DEMO_RESULT_DIR = DEMO_DIR / "results"
DATABASE_PATH = DATA_DIR / "zhidianxi.db"

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def ensure_runtime_directories() -> None:
    """创建软件运行时所需的本地目录。"""
    for directory in [
        DATA_DIR,
        EXPORT_DIR,
        BACKUP_DIR,
        DEMO_DIR,
        DEMO_IMAGE_DIR,
        DEMO_MASK_DIR,
        DEMO_RESULT_DIR,
    ]:
        directory.mkdir(parents=True, exist_ok=True)
```