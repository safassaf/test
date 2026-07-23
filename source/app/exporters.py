```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - JSON、CSV、HTML报告导出模块

import csv
import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any


class ExportError(Exception):
    """导出失败时抛出的中文异常。"""


def export_points_json(points: list[dict[str, Any]], output_path: str) -> None:
    """将提示点记录导出为 UTF-8 JSON 文件。"""
    try:
        with open(output_path, "w", encoding="utf-8") as file:
            json.dump(points, file, ensure_ascii=False, indent=2)
    except OSError as error:
        raise ExportError(f"提示点JSON导出失败：{error}") from error


def export_points_csv(points: list[dict[str, Any]], output_path: str) -> None:
    """将提示点记录导出为 CSV 文件。"""
    headers = ["id", "sample_id", "样本名称", "x", "y", "类别", "来源", "创建时间"]
    try:
        with open(output_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            for point in points:
                writer.writerow(
                    [
                        point.get("id", ""),
                        point.get("sample_id", ""),
                        point.get("sample_name", ""),
                        point.get("x", ""),
                        point.get("y", ""),
                        point.get("point_class", ""),
                        point.get("source", ""),
                        point.get("created_at", ""),
                    ]
                )
    except OSError as error:
        raise ExportError(f"提示点CSV导出失败：{error}") from error


def export_experiments_csv(experiments: list[dict[str, Any]], output_path: str) -> None:
    """将实验任务与评价指标导出为 CSV 文件。"""
    headers = [
        "实验ID", "项目", "实验名称", "数据集", "提示点策略", "状态",
        "IoU", "Dice", "准确率", "精确率", "召回率", "创建时间",
    ]
    try:
        with open(output_path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            for item in experiments:
                writer.writerow(
                    [
                        item.get("id", ""),
                        item.get("project_name", ""),
                        item.get("name", ""),
                        item.get("dataset_name", ""),
                        item.get("strategy", ""),
                        item.get("status", ""),
                        item.get("iou", ""),
                        item.get("dice", ""),
                        item.get("accuracy", ""),
                        item.get("precision_value", ""),
                        item.get("recall", ""),
                        item.get("created_at", ""),
                    ]
                )
    except OSError as error:
        raise ExportError(f"实验统计CSV导出失败：{error}") from error


def export_html_report(
    project_name: str,
    experiments: list[dict[str, Any]],
    output_path: str,
) -> None:
    """生成包含实验概况、参数和指标结果的本地 HTML 报告。"""
    try:
        rows = []
        for item in experiments:
            parameters = html.escape(item.get("parameter_json", "{}"))
            rows.append(
                "<tr>"
                f"<td>{html.escape(str(item.get('name', '')))}</td>"
                f"<td>{html.escape(str(item.get('strategy', '')))}</td>"
                f"<td>{html.escape(str(item.get('status', '')))}</td>"
                f"<td>{_format_metric(item.get('iou'))}</td>"
                f"<td>{_format_metric(item.get('dice'))}</td>"
                f"<td>{_format_metric(item.get('accuracy'))}</td>"
                f"<td>{_format_metric(item.get('precision_value'))}</td>"
                f"<td>{_format_metric(item.get('recall'))}</td>"
                f"<td><code>{parameters}</code></td>"
                "</tr>"
            )

        content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>智点析图像分割提示点生成与实验管理软件V1.0 - 实验报告</title>
<style>
body {{ font-family: "Microsoft YaHei", Arial, sans-serif; margin: 32px; color: #263238; }}
h1 {{ color: #1565c0; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 20px; }}
th, td {{ border: 1px solid #cfd8dc; padding: 9px; text-align: left; }}
th {{ background: #e3f2fd; }}
code {{ white-space: pre-wrap; color: #455a64; }}
.notice {{ padding: 12px; background: #fff8e1; border-left: 4px solid #ffb300; }}
</style>
</head>
<body>
<h1>智点析图像分割提示点生成与实验管理软件V1.0</h1>
<h2>实验分析报告</h2>
<p><strong>项目名称：</strong>{html.escape(project_name)}</p>
<p><strong>生成时间：</strong>{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
<div class="notice">说明：评价指标仅基于用户导入的真实预测掩码计算；没有预测掩码的实验显示为暂无结果。</div>
<table>
<thead><tr>
<th>实验名称</th><th>提示点策略</th><th>状态</th><th>IoU</th><th>Dice</th>
<th>准确率</th><th>精确率</th><th>召回率</th><th>参数配置</th>
</tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="9">暂无实验记录。</td></tr>'}</tbody>
</table>
</body></html>"""
        Path(output_path).write_text(content, encoding="utf-8")
    except OSError as error:
        raise ExportError(f"实验报告导出失败：{error}") from error


def _format_metric(value: Any) -> str:
    """格式化指标值，空值时显示暂无结果。"""
    return f"{float(value):.4f}" if value is not None else "暂无结果"
```