```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 本地提示点生成算法模块

from dataclasses import dataclass
from typing import Callable

import cv2
import numpy as np

from app.image_processing import binary_foreground


@dataclass
class GeneratedPoint:
    """提示点生成结果的数据结构。"""

    x: int
    y: int
    point_class: str
    source: str


def _safe_region(region: np.ndarray, safe_distance: int) -> np.ndarray:
    """根据距离变换过滤距离区域边缘过近的候选像素。"""
    if safe_distance <= 0:
        return region.astype(bool)
    distance = cv2.distanceTransform(region.astype(np.uint8), cv2.DIST_L2, 5)
    safe = distance >= safe_distance
    return safe if np.any(safe) else region.astype(bool)


def _coordinates(region: np.ndarray) -> np.ndarray:
    """获取区域内可用候选点坐标，坐标顺序为 x、y。"""
    ys, xs = np.where(region)
    return np.column_stack((xs, ys))


def _sample_random(
    region: np.ndarray,
    count: int,
    rng: np.random.Generator,
) -> list[tuple[int, int]]:
    """从有效区域随机采样不重复坐标。"""
    candidates = _coordinates(region)
    if count <= 0 or len(candidates) == 0:
        return []
    indexes = rng.choice(len(candidates), size=min(count, len(candidates)), replace=False)
    return [(int(candidates[i][0]), int(candidates[i][1])) for i in indexes]


def random_sampling(
    mask: np.ndarray,
    foreground_count: int,
    background_count: int,
    safe_distance: int,
    seed: int | None,
) -> list[GeneratedPoint]:
    """基于前景和背景掩码区域执行随机提示点采样。"""
    rng = np.random.default_rng(seed)
    foreground = binary_foreground(mask)
    background = ~foreground
    result: list[GeneratedPoint] = []

    for x, y in _sample_random(_safe_region(foreground, safe_distance), foreground_count, rng):
        result.append(GeneratedPoint(x, y, "前景", "随机采样"))
    for x, y in _sample_random(_safe_region(background, safe_distance), background_count, rng):
        result.append(GeneratedPoint(x, y, "背景", "随机采样"))
    return result


def center_sampling(
    mask: np.ndarray,
    foreground_count: int,
    background_count: int,
    safe_distance: int,
    seed: int | None,
) -> list[GeneratedPoint]:
    """基于距离变换峰值优先选择区域中心附近提示点。"""
    rng = np.random.default_rng(seed)

    def choose(region: np.ndarray, count: int, point_class: str) -> list[GeneratedPoint]:
        region = _safe_region(region, safe_distance)
        distance = cv2.distanceTransform(region.astype(np.uint8), cv2.DIST_L2, 5)
        candidates = _coordinates(region)
        if count <= 0 or len(candidates) == 0:
            return []
        scores = np.array([distance[y, x] for x, y in candidates])
        order = np.argsort(scores)[::-1]
        pool_size = min(len(order), max(count * 8, count))
        pool = order[:pool_size]
        chosen = rng.choice(pool, size=min(count, len(pool)), replace=False)
        return [
            GeneratedPoint(int(candidates[i][0]), int(candidates[i][1]), point_class, "中心区域采样")
            for i in chosen
        ]

    foreground = binary_foreground(mask)
    return choose(foreground, foreground_count, "前景") + choose(
        ~foreground, background_count, "背景"
    )


def distance_transform_sampling(
    mask: np.ndarray,
    foreground_count: int,
    background_count: int,
    safe_distance: int,
    seed: int | None,
) -> list[GeneratedPoint]:
    """根据距离变换值由高到低选取远离边界的安全提示点。"""
    del seed

    def choose(region: np.ndarray, count: int, point_class: str) -> list[GeneratedPoint]:
        safe_region = _safe_region(region, safe_distance)
        distance = cv2.distanceTransform(safe_region.astype(np.uint8), cv2.DIST_L2, 5)
        candidates = _coordinates(safe_region)
        if count <= 0 or len(candidates) == 0:
            return []
        ordered = sorted(candidates, key=lambda p: float(distance[p[1], p[0]]), reverse=True)
        selected: list[GeneratedPoint] = []
        minimum_gap = max(3, safe_distance * 2)
        for x, y in ordered:
            if all((x - p.x) ** 2 + (y - p.y) ** 2 >= minimum_gap**2 for p in selected):
                selected.append(GeneratedPoint(int(x), int(y), point_class, "距离变换采样"))
            if len(selected) >= count:
                break
        return selected

    foreground = binary_foreground(mask)
    return choose(foreground, foreground_count, "前景") + choose(
        ~foreground, background_count, "背景"
    )


def grid_sampling(
    mask: np.ndarray,
    foreground_count: int,
    background_count: int,
    safe_distance: int,
    seed: int | None,
) -> list[GeneratedPoint]:
    """按网格生成候选位置并从前景、背景区域筛选提示点。"""
    rng = np.random.default_rng(seed)

    def choose(region: np.ndarray, count: int, point_class: str) -> list[GeneratedPoint]:
        valid = _safe_region(region, safe_distance)
        height, width = valid.shape
        spacing = max(8, int(np.sqrt((width * height) / max(count * 8, 1))))
        candidates: list[tuple[int, int]] = []
        offset_x = int(rng.integers(0, spacing))
        offset_y = int(rng.integers(0, spacing))
        for y in range(offset_y, height, spacing):
            for x in range(offset_x, width, spacing):
                if valid[y, x]:
                    candidates.append((x, y))
        if len(candidates) < count:
            candidates.extend(_sample_random(valid, count - len(candidates), rng))
        rng.shuffle(candidates)
        return [
            GeneratedPoint(x, y, point_class, "网格候选采样")
            for x, y in candidates[:count]
        ]

    foreground = binary_foreground(mask)
    return choose(foreground, foreground_count, "前景") + choose(
        ~foreground, background_count, "背景"
    )


GENERATOR_MAP: dict[str, Callable[..., list[GeneratedPoint]]] = {
    "随机采样": random_sampling,
    "中心区域采样": center_sampling,
    "距离变换采样": distance_transform_sampling,
    "网格候选采样": grid_sampling,
}
```