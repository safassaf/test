```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 提示点生成算法单元测试

import numpy as np

from app.point_generators import (
    center_sampling,
    distance_transform_sampling,
    grid_sampling,
    random_sampling,
)


def build_mask() -> np.ndarray:
    """构造包含中心前景区域的测试掩码。"""
    mask = np.zeros((100, 100), dtype=np.uint8)
    mask[25:75, 25:75] = 255
    return mask


def verify_points(points, mask: np.ndarray) -> None:
    """验证提示点坐标合法且类别与掩码区域一致。"""
    for point in points:
        assert 0 <= point.x < mask.shape[1]
        assert 0 <= point.y < mask.shape[0]
        is_foreground = mask[point.y, point.x] > 0
        if point.point_class == "前景":
            assert is_foreground
        else:
            assert not is_foreground


def test_random_sampling() -> None:
    """随机采样应生成有效前景点和背景点。"""
    mask = build_mask()
    points = random_sampling(mask, 3, 3, 2, 42)
    assert len(points) == 6
    verify_points(points, mask)


def test_center_sampling() -> None:
    """中心区域采样应生成有效坐标。"""
    mask = build_mask()
    points = center_sampling(mask, 2, 2, 2, 42)
    assert len(points) == 4
    verify_points(points, mask)


def test_distance_sampling() -> None:
    """距离变换采样应优先生成安全区域内有效坐标。"""
    mask = build_mask()
    points = distance_transform_sampling(mask, 2, 2, 3, 1)
    assert len(points) == 4
    verify_points(points, mask)


def test_grid_sampling() -> None:
    """网格采样应生成有效坐标。"""
    mask = build_mask()
    points = grid_sampling(mask, 4, 4, 2, 42)
    assert len(points) >= 4
    verify_points(points, mask)
```