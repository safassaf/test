```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 支持缩放拖动和提示点叠加的图像预览组件

from typing import Any

import cv2
import numpy as np
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from app.image_processing import create_overlay


class ImageViewer(QGraphicsView):
    """图像预览组件，支持缩放、平移、点位标记和鼠标手工添加提示点。"""

    point_clicked = Signal(int, int)

    def __init__(self) -> None:
        super().__init__()
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene.addItem(self.pixmap_item)

        self.original_image: np.ndarray | None = None
        self.mask: np.ndarray | None = None
        self.points: list[dict[str, Any]] = []
        self.show_points = True
        self.add_mode = False
        self.scale_factor = 1.0

        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setBackgroundBrush(QColor("#263238"))
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def set_content(
        self,
        image: np.ndarray,
        mask: np.ndarray | None,
        points: list[dict[str, Any]],
    ) -> None:
        """加载图像、掩码和提示点数据。"""
        self.original_image = image
        self.mask = mask
        self.points = points
        self.render()
        self.fit_image()

    def set_points(self, points: list[dict[str, Any]]) -> None:
        """更新提示点显示内容。"""
        self.points = points
        self.render()

    def set_show_points(self, visible: bool) -> None:
        """控制提示点覆盖层显示和隐藏。"""
        self.show_points = visible
        self.render()

    def set_mask_visible(self, visible: bool) -> None:
        """控制真实掩码覆盖层显示。"""
        self.mask = self.mask if visible else None
        self.render()

    def render(self) -> None:
        """绘制图像、掩码覆盖层以及不同形态的提示点。"""
        if self.original_image is None:
            return
        canvas = create_overlay(self.original_image, self.mask)
        height, width = canvas.shape[:2]
        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)
        image = QImage(rgb.data, width, height, width * 3, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(image)
        self.pixmap_item.setPixmap(pixmap)
        self.scene.setSceneRect(0, 0, width, height)

        for item in list(self.scene.items()):
            if item is not self.pixmap_item:
                self.scene.removeItem(item)

        if self.show_points:
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            for point in self.points:
                x, y = int(point["x"]), int(point["y"])
                if point["point_class"] == "前景":
                    painter.setPen(QPen(QColor("#00d65a"), 2))
                    painter.setBrush(QColor("#00a84a"))
                    painter.drawEllipse(x - 5, y - 5, 10, 10)
                else:
                    painter.setPen(QPen(QColor("#ff3030"), 3))
                    painter.drawLine(x - 6, y - 6, x + 6, y + 6)
                    painter.drawLine(x - 6, y + 6, x + 6, y - 6)
            painter.end()
            self.pixmap_item.setPixmap(pixmap)

    def wheelEvent(self, event) -> None:
        """通过鼠标滚轮执行图像缩放。"""
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale_factor *= factor
        self.scale(factor, factor)

    def fit_image(self) -> None:
        """按当前预览区域自适应显示图像。"""
        if not self.pixmap_item.pixmap().isNull():
            self.resetTransform()
            self.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)
            self.scale_factor = 1.0

    def original_size(self) -> None:
        """恢复图像原始比例。"""
        self.resetTransform()
        self.scale_factor = 1.0

    def mousePressEvent(self, event) -> None:
        """在手工添加模式下将鼠标位置转换为图像原始坐标。"""
        if self.add_mode and event.button() == Qt.LeftButton and self.original_image is not None:
            point: QPointF = self.mapToScene(event.position().toPoint())
            x, y = int(point.x()), int(point.y())
            height, width = self.original_image.shape[:2]
            if 0 <= x < width and 0 <= y < height:
                self.point_clicked.emit(x, y)
                return
        super().mousePressEvent(event)
```