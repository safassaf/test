```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - SQLite数据访问层

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Optional

from app.config import DATABASE_PATH


class DatabaseManager:
    """SQLite 数据库连接、建表和通用查询管理器。"""

    def __init__(self, database_path: Path = DATABASE_PATH) -> None:
        self.database_path = database_path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """创建自动提交或回滚的数据库连接上下文。"""
        conn = sqlite3.connect(self.database_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except sqlite3.Error:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """创建智点析图像分割提示点生成与实验管理软件V1.0所需数据表。"""
        statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                dataset_dir TEXT,
                image_dir TEXT,
                mask_dir TEXT,
                result_dir TEXT,
                point_strategy TEXT DEFAULT '随机采样',
                remark TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS datasets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                image_dir TEXT NOT NULL,
                mask_dir TEXT,
                imported_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                dataset_id INTEGER,
                name TEXT NOT NULL,
                image_path TEXT NOT NULL,
                mask_path TEXT,
                width INTEGER NOT NULL,
                height INTEGER NOT NULL,
                image_valid INTEGER DEFAULT 1,
                mask_valid INTEGER DEFAULT 0,
                check_message TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY(dataset_id) REFERENCES datasets(id) ON DELETE SET NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS prompt_points (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sample_id INTEGER NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                point_class TEXT NOT NULL,
                source TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY(sample_id) REFERENCES samples(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS experiments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                dataset_name TEXT DEFAULT '',
                strategy TEXT NOT NULL,
                parameter_json TEXT DEFAULT '{}',
                prediction_mask_path TEXT DEFAULT '',
                result_path TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT '待运行',
                started_at TEXT DEFAULT '',
                finished_at TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id INTEGER NOT NULL UNIQUE,
                iou REAL,
                dice REAL,
                accuracy REAL,
                precision_value REAL,
                recall REAL,
                computed_at TEXT NOT NULL,
                FOREIGN KEY(experiment_id) REFERENCES experiments(id) ON DELETE CASCADE
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS system_configs (
                config_key TEXT PRIMARY KEY,
                config_value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT DEFAULT '',
                action TEXT NOT NULL,
                detail TEXT DEFAULT '',
                level TEXT DEFAULT '信息',
                created_at TEXT NOT NULL
            )
            """,
        ]
        with self.connection() as conn:
            for statement in statements:
                conn.execute(statement)

    def execute(self, sql: str, parameters: tuple[Any, ...] = ()) -> int:
        """执行新增、更新或删除语句并返回受影响记录主键或行数。"""
        with self.connection() as conn:
            cursor = conn.execute(sql, parameters)
            return int(cursor.lastrowid or cursor.rowcount)

    def fetch_one(
        self, sql: str, parameters: tuple[Any, ...] = ()
    ) -> Optional[dict[str, Any]]:
        """查询单条记录并转换为字典。"""
        with self.connection() as conn:
            row = conn.execute(sql, parameters).fetchone()
            return dict(row) if row else None

    def fetch_all(
        self, sql: str, parameters: tuple[Any, ...] = ()
    ) -> list[dict[str, Any]]:
        """查询多条记录并转换为字典列表。"""
        with self.connection() as conn:
            rows = conn.execute(sql, parameters).fetchall()
            return [dict(row) for row in rows]

    def scalar(self, sql: str, parameters: tuple[Any, ...] = ()) -> Any:
        """查询单一字段值。"""
        record = self.fetch_one(sql, parameters)
        return next(iter(record.values())) if record else 0

    def log(
        self,
        action: str,
        detail: str = "",
        username: str = "",
        level: str = "信息",
    ) -> None:
        """写入本地操作日志。"""
        self.execute(
            """
            INSERT INTO operation_logs(username, action, detail, level, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (username, action, detail, level, datetime.now().isoformat(sep=" ", timespec="seconds")),
        )
```