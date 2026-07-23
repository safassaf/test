```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 图像处理与指标计算单元测试

import numpy as np
import pytest

from app.image_processing import ImageProcessingError, calculate_metrics


def test_metrics_perfect_prediction() -> None:
    """真实掩码与预测掩码完全一致时，各指标应为1。"""
    truth = np.array([[0, 255], [255, 0]], dtype=np.uint8)
    prediction = truth.copy()
    result = calculate_metrics(truth, prediction)

    assert result["iou"] == 1.0
    assert result["dice"] == 1.0
    assert result["accuracy"] == 1.0
    assert result["precision"] == 1.0
    assert result["recall"] == 1.0


def test_metrics_non_matching_shape() -> None:
    """掩码尺寸不一致时必须抛出明确异常。"""
    truth = np.zeros((10, 10), dtype=np.uint8)
    prediction = np.zeros((8, 10), dtype=np.uint8)

    with pytest.raises(ImageProcessingError, match="尺寸不一致"):
        calculate_metrics(truth, prediction)


def test_metrics_partial_overlap() -> None:
    """部分重叠的掩码应得到正确 IoU 和 Dice。"""
    truth = np.array([[255, 255], [0, 0]], dtype=np.uint8)
    prediction = np.array([[255, 0], [255, 0]], dtype=np.uint8)
    result = calculate_metrics(truth, prediction)

    assert result["iou"] == pytest.approx(1 / 3)
    assert result["dice"] == pytest.approx(0.5)
    assert result["precision"] == pytest.approx(0.5)
    assert result["recall"] == pytest.approx(0.5)
```