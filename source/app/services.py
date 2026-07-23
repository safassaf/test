```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 业务逻辑与应用服务层

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.config import (
    BACKUP_DIR,
    DEMO_IMAGE_DIR,
    DEMO_MASK_DIR,
    DEMO_RESULT_DIR,
    EXPORT_DIR,
    IMAGE_EXTENSIONS,
)
from app.database import DatabaseManager
from app.image_processing import (
    ImageProcessingError,
    calculate_metrics,
    read_mask,
    validate_sample,
)
from app.point_generators import GENERATOR_MAP


class ApplicationService:
    """聚合用户、项目、数据集、提示点、实验与配置相关业务逻辑。"""

    def __init__(self, database: DatabaseManager) -> None:
        self.db = database

    @staticmethod
    def hash_password(password: str) -> str:
        """使用 SHA-256 对本地密码进行哈希处理。"""
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def ensure_demo_data(self) -> None:
        """创建管理员账户和可直接演示的非敏感几何图像数据。"""
        admin = self.db.fetch_one("SELECT id FROM users WHERE username = ?", ("admin",))
        if not admin:
            self.db.execute(
                "INSERT INTO users(username,password_hash,display_name,created_at) VALUES(?,?,?,?)",
                (
                    "admin",
                    self.hash_password("admin123"),
                    "系统管理员",
                    self.now(),
                ),
            )

        existing_project = self.db.fetch_one("SELECT id FROM projects WHERE name = ?", ("示例分割实验项目",))
        if existing_project:
            return

        self._create_demo_images()
        project_id = self.create_project(
            {
                "name": "示例分割实验项目",
                "dataset_dir": str(DEMO_IMAGE_DIR.parent),
                "image_dir": str(DEMO_IMAGE_DIR),
                "mask_dir": str(DEMO_MASK_DIR),
                "result_dir": str(DEMO_RESULT_DIR),
                "point_strategy": "距离变换采样",
                "remark": "软件首次启动自动生成的几何图像演示项目。",
            }
        )
        self.import_dataset(project_id, "示例几何数据集", str(DEMO_IMAGE_DIR), str(DEMO_MASK_DIR))
        self.db.log("创建示例项目", "已创建可直接演示的几何图像与掩码数据。", "system")

    def _create_demo_images(self) -> None:
        """生成圆形、矩形和椭圆形的公开非敏感演示图像与掩码。"""
        generators = [
            ("circle.png", lambda mask: cv2.circle(mask, (150, 120), 65, 255, -1)),
            ("rectangle.png", lambda mask: cv2.rectangle(mask, (70, 55), (240, 190), 255, -1)),
            ("ellipse.png", lambda mask: cv2.ellipse(mask, (155, 120), (85, 52), 25, 0, 360, 255, -1)),
        ]
        for filename, painter in generators:
            image_path = DEMO_IMAGE_DIR / filename
            mask_path = DEMO_MASK_DIR / filename
            if image_path.exists() and mask_path.exists():
                continue
            mask = np.zeros((240, 320), dtype=np.uint8)
            painter(mask)
            image = np.zeros((240, 320, 3), dtype=np.uint8)
            image[:] = (35, 35, 35)
            image[mask > 0] = (90, 180, 240)
            image = cv2.GaussianBlur(image, (3, 3), 0)
            cv2.putText(image, filename.split(".")[0], (12, 225), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 230), 1)
            cv2.imencode(".png", image)[1].tofile(str(image_path))
            cv2.imencode(".png", mask)[1].tofile(str(mask_path))

    @staticmethod
    def now() -> str:
        """返回统一的本地时间文本。"""
        return datetime.now().isoformat(sep=" ", timespec="seconds")

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        """执行本地身份验证。"""
        user = self.db.fetch_one(
            "SELECT * FROM users WHERE username=? AND password_hash=?",
            (username.strip(), self.hash_password(password)),
        )
        if user:
            self.db.log("用户登录", "登录成功", user["username"])
        return user

    def create_project(self, data: dict[str, str]) -> int:
        """创建实验项目。"""
        if not data.get("name", "").strip():
            raise ValueError("项目名称不能为空。")
        now = self.now()
        project_id = self.db.execute(
            """
            INSERT INTO projects(name,dataset_dir,image_dir,mask_dir,result_dir,point_strategy,remark,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (
                data["name"].strip(), data.get("dataset_dir", ""), data.get("image_dir", ""),
                data.get("mask_dir", ""), data.get("result_dir", ""),
                data.get("point_strategy", "随机采样"), data.get("remark", ""),
                now, now,
            ),
        )
        return project_id

    def update_project(self, project_id: int, data: dict[str, str]) -> None:
        """编辑已有实验项目。"""
        self.db.execute(
            """
            UPDATE projects SET name=?,dataset_dir=?,image_dir=?,mask_dir=?,result_dir=?,
            point_strategy=?,remark=?,updated_at=? WHERE id=?
            """,
            (
                data["name"].strip(), data.get("dataset_dir", ""), data.get("image_dir", ""),
                data.get("mask_dir", ""), data.get("result_dir", ""),
                data.get("point_strategy", "随机采样"), data.get("remark", ""),
                self.now(), project_id,
            ),
        )

    def list_projects(self) -> list[dict[str, Any]]:
        """查询所有项目及样本数量。"""
        return self.db.fetch_all(
            """
            SELECT p.*, COUNT(s.id) AS sample_count
            FROM projects p LEFT JOIN samples s ON p.id=s.project_id
            GROUP BY p.id ORDER BY p.updated_at DESC
            """
        )

    def delete_project(self, project_id: int) -> None:
        """删除项目及级联关联数据。"""
        self.db.execute("DELETE FROM projects WHERE id=?", (project_id,))

    def import_dataset(self, project_id: int, name: str, image_dir: str, mask_dir: str) -> int:
        """批量导入目录图像并基于同名文件自动匹配掩码。"""
        image_folder = Path(image_dir)
        mask_folder = Path(mask_dir) if mask_dir else None
        if not image_folder.exists() or not image_folder.is_dir():
            raise ValueError("图像目录不存在或不是有效目录。")
        if mask_folder and (not mask_folder.exists() or not mask_folder.is_dir()):
            raise ValueError("掩码目录不存在或不是有效目录。")

        dataset_id = self.db.execute(
            "INSERT INTO datasets(project_id,name,image_dir,mask_dir,imported_at) VALUES(?,?,?,?,?)",
            (project_id, name.strip() or "未命名数据集", str(image_folder), str(mask_folder or ""), self.now()),
        )
        image_files = sorted(
            item for item in image_folder.iterdir()
            if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS
        )
        if not image_files:
            raise ValueError("图像目录中没有发现支持的图片文件。")

        for image_file in image_files:
            mask_path = ""
            if mask_folder:
                matches = list(mask_folder.glob(f"{image_file.stem}.*"))
                valid = [item for item in matches if item.suffix.lower() in IMAGE_EXTENSIONS]
                if valid:
                    mask_path = str(valid[0])
            check = validate_sample(str(image_file), mask_path)
            self.db.execute(
                """
                INSERT INTO samples(project_id,dataset_id,name,image_path,mask_path,width,height,
                image_valid,mask_valid,check_message,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    project_id, dataset_id, image_file.name, str(image_file), mask_path,
                    check["width"], check["height"], int(check["image_valid"]),
                    int(check["mask_valid"]), check["message"], self.now(),
                ),
            )
        return dataset_id

    def list_samples(self, project_id: int) -> list[dict[str, Any]]:
        """查询项目下的全部样本。"""
        return self.db.fetch_all(
            "SELECT * FROM samples WHERE project_id=? ORDER BY name", (project_id,)
        )

    def get_sample(self, sample_id: int) -> dict[str, Any] | None:
        """查询单个样本。"""
        return self.db.fetch_one("SELECT * FROM samples WHERE id=?", (sample_id,))

    def list_points(self, sample_id: int) -> list[dict[str, Any]]:
        """查询样本下的提示点。"""
        return self.db.fetch_all(
            "SELECT * FROM prompt_points WHERE sample_id=? ORDER BY id DESC", (sample_id,)
        )

    def add_point(self, sample_id: int, x: int, y: int, point_class: str, source: str) -> int:
        """新增一个经过边界验证的提示点。"""
        sample = self.get_sample(sample_id)
        if not sample:
            raise ValueError("样本不存在，无法添加提示点。")
        if not 0 <= x < sample["width"] or not 0 <= y < sample["height"]:
            raise ValueError(
                f"提示点坐标越界：({x}, {y})，图像尺寸为 {sample['width']}×{sample['height']}。"
            )
        if point_class not in ("前景", "背景"):
            raise ValueError("提示点类别只能是“前景”或“背景”。")
        return self.db.execute(
            """
            INSERT INTO prompt_points(sample_id,x,y,point_class,source,created_at)
            VALUES(?,?,?,?,?,?)
            """,
            (sample_id, x, y, point_class, source, self.now()),
        )

    def delete_point(self, point_id: int) -> None:
        """删除指定提示点。"""
        self.db.execute("DELETE FROM prompt_points WHERE id=?", (point_id,))

    def clear_points(self, sample_id: int) -> None:
        """清空指定样本全部提示点。"""
        self.db.execute("DELETE FROM prompt_points WHERE sample_id=?", (sample_id,))

    def generate_points(
        self,
        sample_id: int,
        strategy: str,
        foreground_count: int,
        background_count: int,
        safe_distance: int,
        seed: int | None,
    ) -> int:
        """使用本地算法生成提示点并保存至数据库。"""
        sample = self.get_sample(sample_id)
        if not sample:
            raise ValueError("样本不存在。")
        if not sample["mask_path"] or not sample["mask_valid"]:
            raise ValueError("当前样本没有有效真实掩码，无法执行掩码区域约束提示点生成。")
        if strategy not in GENERATOR_MAP:
            raise ValueError(f"不支持的提示点策略：{strategy}")

        mask = read_mask(sample["mask_path"])
        generator = GENERATOR_MAP[strategy]
        points = generator(mask, foreground_count, background_count, safe_distance, seed)
        for point in points:
            self.add_point(sample_id, point.x, point.y, point.point_class, point.source)
        return len(points)

    def create_experiment(self, data: dict[str, Any]) -> int:
        """创建实验任务和参数配置。"""
        if not data.get("name", "").strip():
            raise ValueError("实验名称不能为空。")
        return self.db.execute(
            """
            INSERT INTO experiments(project_id,name,dataset_name,strategy,parameter_json,
            prediction_mask_path,result_path,status,created_at)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (
                data["project_id"], data["name"].strip(), data.get("dataset_name", ""),
                data.get("strategy", "随机采样"),
                json.dumps(data.get("parameters", {}), ensure_ascii=False),
                "", data.get("result_path", ""), "待运行", self.now(),
            ),
        )

    def list_experiments(self, project_id: int | None = None) -> list[dict[str, Any]]:
        """查询实验任务及关联项目、评价指标。"""
        sql = """
            SELECT e.*, p.name AS project_name, m.iou, m.dice, m.accuracy,
                   m.precision_value, m.recall
            FROM experiments e
            JOIN projects p ON p.id=e.project_id
            LEFT JOIN metrics m ON m.experiment_id=e.id
        """
        parameters: tuple[Any, ...] = ()
        if project_id:
            sql += " WHERE e.project_id=?"
            parameters = (project_id,)
        sql += " ORDER BY e.created_at DESC"
        return self.db.fetch_all(sql, parameters)

    def import_prediction_and_compute(
        self,
        experiment_id: int,
        sample_id: int,
        prediction_mask_path: str,
    ) -> dict[str, float]:
        """导入预测掩码并根据真实掩码计算真实评价指标。"""
        experiment = self.db.fetch_one("SELECT * FROM experiments WHERE id=?", (experiment_id,))
        sample = self.get_sample(sample_id)
        if not experiment or not sample:
            raise ValueError("实验或样本不存在。")
        if not sample["mask_path"] or not sample["mask_valid"]:
            raise ValueError("当前样本没有有效真实掩码，无法计算评价指标。")

        truth = read_mask(sample["mask_path"])
        prediction = read_mask(prediction_mask_path)
        metrics = calculate_metrics(truth, prediction)

        now = self.now()
        self.db.execute(
            """
            UPDATE experiments SET prediction_mask_path=?,status=?,started_at=?,finished_at=? WHERE id=?
            """,
            (prediction_mask_path, "已完成", now, now, experiment_id),
        )
        self.db.execute(
            """
            INSERT INTO metrics(experiment_id,iou,dice,accuracy,precision_value,recall,computed_at)
            VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(experiment_id) DO UPDATE SET
            iou=excluded.iou,dice=excluded.dice,accuracy=excluded.accuracy,
            precision_value=excluded.precision_value,recall=excluded.recall,
            computed_at=excluded.computed_at
            """,
            (
                experiment_id, metrics["iou"], metrics["dice"], metrics["accuracy"],
                metrics["precision"], metrics["recall"], now,
            ),
        )
        return metrics

    def get_statistics(self) -> dict[str, int]:
        """获取首页概览统计数据。"""
        return {
            "projects": int(self.db.scalar("SELECT COUNT(*) FROM projects")),
            "samples": int(self.db.scalar("SELECT COUNT(*) FROM samples")),
            "points": int(self.db.scalar("SELECT COUNT(*) FROM prompt_points")),
            "experiments": int(self.db.scalar("SELECT COUNT(*) FROM experiments")),
        }

    def get_logs(self) -> list[dict[str, Any]]:
        """查询最近操作日志。"""
        return self.db.fetch_all("SELECT * FROM operation_logs ORDER BY id DESC LIMIT 500")

    def set_config(self, key: str, value: str) -> None:
        """保存系统配置。"""
        self.db.execute(
            """
            INSERT INTO system_configs(config_key,config_value,updated_at) VALUES(?,?,?)
            ON CONFLICT(config_key) DO UPDATE SET config_value=excluded.config_value,updated_at=excluded.updated_at
            """,
            (key, value, self.now()),
        )

    def get_config(self, key: str, default: str = "") -> str:
        """读取系统配置。"""
        row = self.db.fetch_one("SELECT config_value FROM system_configs WHERE config_key=?", (key,))
        return row["config_value"] if row else default

    def backup_database(self, output_path: str = "") -> str:
        """复制当前 SQLite 数据库至备份文件。"""
        target = Path(output_path) if output_path else BACKUP_DIR / f"zhidianxi_backup_{datetime.now():%Y%m%d_%H%M%S}.db"
        try:
            shutil.copy2(self.db.database_path, target)
            return str(target)
        except OSError as error:
            raise ValueError(f"数据库备份失败：{error}") from error

    def restore_database(self, backup_path: str) -> None:
        """从备份文件恢复 SQLite 数据库。"""
        source = Path(backup_path)
        if not source.exists():
            raise ValueError("备份文件不存在，无法恢复数据库。")
        try:
            shutil.copy2(source, self.db.database_path)
        except OSError as error:
            raise ValueError(f"数据库恢复失败：{error}") from error

    def default_export_dir(self) -> str:
        """返回配置的默认导出目录。"""
        return self.get_config("default_export_dir", str(EXPORT_DIR))
```