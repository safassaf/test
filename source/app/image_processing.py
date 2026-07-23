```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 图像、掩码与评价指标处理模块

from pathlib import Path
from typing import Any

import cv2
import numpy as np


class ImageProcessingError(Exception):
    """图像处理过程中的可读异常。"""


def read_image(path: str | Path, grayscale: bool = False) -> np.ndarray:
    """读取图像文件并在失败时给出中文异常。"""
    file_path = Path(path)
    if not file_path.exists():
        raise ImageProcessingError(f"文件不存在：{file_path}")
    flag = cv2.IMREAD_GRAYSCALE if grayscale else cv2.IMREAD_COLOR
    image = cv2.imdecode(np.fromfile(str(file_path), dtype=np.uint8), flag)
    if image is None:
        raise ImageProcessingError(f"图片无法读取或可能已损坏：{file_path}")
    return image


def read_mask(path: str | Path) -> np.ndarray:
    """读取二值或多类别掩码，统一返回单通道标签数组。"""
    mask = read_image(path, grayscale=True)
    if mask.ndim != 2:
        raise ImageProcessingError("掩码格式无效，必须是单通道或可转换为灰度图像。")
    return mask


def validate_sample(image_path: str, mask_path: str = "") -> dict[str, Any]:
    """检查图像、掩码完整性以及尺寸匹配关系。"""
    result: dict[str, Any] = {
        "image_valid": False,
        "mask_valid": False,
        "width": 0,
        "height": 0,
        "message": "",
    }
    try:
        image = read_image(image_path)
        height, width = image.shape[:2]
        result.update({"image_valid": True, "width": width, "height": height})
    except ImageProcessingError as error:
        result["message"] = str(error)
        return result

    if not mask_path:
        result["message"] = "未匹配掩码文件。"
        return result

    try:
        mask = read_mask(mask_path)
        if mask.shape[:2] != (result["height"], result["width"]):
            result["message"] = (
                f"掩码尺寸不一致：图像为 {result['width']}×{result['height']}，"
                f"掩码为 {mask.shape[1]}×{mask.shape[0]}。"
            )
            return result
        result["mask_valid"] = True
        result["message"] = "图像与掩码检查通过。"
    except ImageProcessingError as error:
        result["message"] = str(error)
    return result


def binary_foreground(mask: np.ndarray) -> np.ndarray:
    """将二值或多类别掩码转换为前景布尔数组，非零标签均视为前景。"""
    return mask > 0


def calculate_metrics(ground_truth: np.ndarray, prediction: np.ndarray) -> dict[str, float]:
    """根据真实掩码和预测掩码计算常见分割指标。"""
    if ground_truth.shape != prediction.shape:
        raise ImageProcessingError(
            f"预测掩码尺寸不一致：真实掩码为 {ground_truth.shape[::-1]}，"
            f"预测掩码为 {prediction.shape[::-1]}。"
        )

    truth = binary_foreground(ground_truth)
    pred = binary_foreground(prediction)

    tp = int(np.logical_and(truth, pred).sum())
    tn = int(np.logical_and(~truth, ~pred).sum())
    fp = int(np.logical_and(~truth, pred).sum())
    fn = int(np.logical_and(truth, ~pred).sum())

    union = tp + fp + fn
    dice_denominator = 2 * tp + fp + fn
    total = tp + tn + fp + fn

    return {
        "iou": tp / union if union else 1.0,
        "dice": (2 * tp) / dice_denominator if dice_denominator else 1.0,
        "accuracy": (tp + tn) / total if total else 0.0,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
    }


def create_overlay(
    image: np.ndarray,
    mask: np.ndarray | None,
    alpha: float = 0.38,
) -> np.ndarray:
    """将真实掩码以半透明蓝色覆盖到原图。"""
    output = image.copy()
    if mask is None:
        return output
    foreground = binary_foreground(mask)
    color_layer = np.zeros_like(output)
    color_layer[foreground] = (255, 120, 0)
    output[foreground] = cv2.addWeighted(
        output[foreground], 1 - alpha, color_layer[foreground], alpha, 0
    )
    return output


class SegmentationInferenceAdapter:
    """外部分割模型统一适配接口，供后续接入 SAM、SAM2 或自定义模型。"""

    def predict(
        self,
        image_path: str,
        points: list[dict[str, Any]],
        output_path: str,
    ) -> str:
        """执行外部分割推理，V1.0 不集成具体模型实现。"""
        raise NotImplementedError(
            "当前V1.0未配置外部分割模型。请导入真实预测掩码后计算评价指标。"
        )
```