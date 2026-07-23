```python
# 智点析图像分割提示点生成与实验管理软件V1.0 - 主窗口及全部业务页面实现

import json
from pathlib import Path
from typing import Any

import cv2
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME
from app.exporters import (
    ExportError,
    export_experiments_csv,
    export_html_report,
    export_points_csv,
    export_points_json,
)
from app.image_processing import ImageProcessingError, read_image, read_mask
from app.services import ApplicationService
from app.ui.image_viewer import ImageViewer


class MainWindow(QMainWindow):
    """智点析图像分割提示点生成与实验管理软件V1.0 主工作窗口。"""

    def __init__(self, service: ApplicationService, user: dict[str, Any]) -> None:
        super().__init__()
        self.service = service
        self.user = user
        self.current_project_id: int | None = None
        self.current_sample_index = 0
        self.current_samples: list[dict[str, Any]] = []
        self.current_mask_visible = True

        self.setWindowTitle(APP_NAME)
        self.resize(1500, 900)
        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        """构建左侧导航栏和右侧页面容器。"""
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)

        navigation = QFrame()
        navigation.setFixedWidth(220)
        navigation.setStyleSheet("QFrame{background:#0d47a1;color:white;} QPushButton{text-align:left;padding:10px;border:0;color:white;} QPushButton:hover{background:#1565c0;}")
        nav_layout = QVBoxLayout(navigation)

        title = QLabel("智点析\n图像分割实验管理")
        title.setStyleSheet("font-size:18px;font-weight:bold;padding:16px;")
        nav_layout.addWidget(title)
        nav_layout.addWidget(QLabel(f"当前用户：{self.user['display_name']}"))
        nav_layout.addSpacing(10)

        self.pages = QStackedWidget()
        page_definitions = [
            ("系统首页", self._create_dashboard_page()),
            ("项目管理", self._create_project_page()),
            ("数据集管理", self._create_dataset_page()),
            ("提示点生成与预览", self._create_point_page()),
            ("实验管理", self._create_experiment_page()),
            ("结果对比", self._create_comparison_page()),
            ("报告导出", self._create_export_page()),
            ("系统设置", self._create_settings_page()),
            ("操作日志", self._create_log_page()),
        ]
        for index, (name, page) in enumerate(page_definitions):
            button = QPushButton(name)
            button.clicked.connect(lambda checked=False, i=index: self.switch_page(i))
            nav_layout.addWidget(button)
            self.pages.addWidget(page)
        nav_layout.addStretch()

        layout.addWidget(navigation)
        layout.addWidget(self.pages, 1)

    def switch_page(self, index: int) -> None:
        """切换页面并刷新对应数据。"""
        self.pages.setCurrentIndex(index)
        self.refresh_all()

    def _create_dashboard_page(self) -> QWidget:
        """创建首页统计概览页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>系统首页</h1><p>本地管理图像分割提示点、样本数据与实验结果。</p>"))
        self.dashboard_labels: dict[str, QLabel] = {}
        grid = QGridLayout()
        for index, (key, title) in enumerate([
            ("projects", "实验项目"), ("samples", "图像样本"),
            ("points", "提示点数量"), ("experiments", "实验任务"),
        ]):
            card = QFrame()
            card.setStyleSheet("QFrame{background:#e3f2fd;border-radius:8px;padding:12px;}")
            box = QVBoxLayout(card)
            box.addWidget(QLabel(title))
            value = QLabel("0")
            value.setStyleSheet("font-size:30px;font-weight:bold;color:#1565c0;")
            box.addWidget(value)
            self.dashboard_labels[key] = value
            grid.addWidget(card, index // 2, index % 2)
        layout.addLayout(grid)
        layout.addStretch()
        return page

    def _create_project_page(self) -> QWidget:
        """创建项目新增、编辑、查询与删除页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>项目管理</h1>"))

        form_box = QGroupBox("项目配置")
        form = QFormLayout(form_box)
        self.project_name = QLineEdit()
        self.project_dataset_dir = QLineEdit()
        self.project_image_dir = QLineEdit()
        self.project_mask_dir = QLineEdit()
        self.project_result_dir = QLineEdit()
        self.project_strategy = QComboBox()
        self.project_strategy.addItems(["随机采样", "中心区域采样", "距离变换采样", "网格候选采样"])
        self.project_remark = QTextEdit()
        self.project_remark.setFixedHeight(70)
        for label, widget in [
            ("项目名称：", self.project_name), ("数据集目录：", self.project_dataset_dir),
            ("图像目录：", self.project_image_dir), ("掩码目录：", self.project_mask_dir),
            ("结果目录：", self.project_result_dir), ("默认提示点策略：", self.project_strategy),
            ("项目备注：", self.project_remark),
        ]:
            form.addRow(label, widget)

        buttons = QHBoxLayout()
        add_button = QPushButton("新建项目")
        add_button.clicked.connect(self.create_project)
        update_button = QPushButton("保存编辑")
        update_button.clicked.connect(self.update_project)
        delete_button = QPushButton("删除选中项目")
        delete_button.clicked.connect(self.delete_project)
        clear_button = QPushButton("清空表单")
        clear_button.clicked.connect(self.clear_project_form)
        for button in [add_button, update_button, delete_button, clear_button]:
            buttons.addWidget(button)
        form.addRow(buttons)

        self.project_table = QTableWidget(0, 5)
        self.project_table.setHorizontalHeaderLabels(["ID", "项目名称", "默认策略", "样本数", "更新时间"])
        self.project_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.project_table.itemSelectionChanged.connect(self.load_selected_project)

        layout.addWidget(form_box)
        layout.addWidget(self.project_table, 1)
        return page

    def _create_dataset_page(self) -> QWidget:
        """创建数据集导入和样本检查页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>数据集管理</h1>"))
        form = QHBoxLayout()
        self.dataset_project_combo = QComboBox()
        self.dataset_name = QLineEdit("导入数据集")
        self.dataset_image_dir = QLineEdit()
        self.dataset_mask_dir = QLineEdit()
        import_button = QPushButton("选择目录并导入")
        import_button.clicked.connect(self.import_dataset)
        form.addWidget(QLabel("项目："))
        form.addWidget(self.dataset_project_combo)
        form.addWidget(QLabel("名称："))
        form.addWidget(self.dataset_name)
        form.addWidget(QLabel("图像目录："))
        form.addWidget(self.dataset_image_dir)
        form.addWidget(QLabel("掩码目录："))
        form.addWidget(self.dataset_mask_dir)
        form.addWidget(import_button)
        layout.addLayout(form)

        self.sample_table = QTableWidget(0, 8)
        self.sample_table.setHorizontalHeaderLabels(
            ["ID", "样本名称", "尺寸", "图像状态", "掩码状态", "检查信息", "图像路径", "掩码路径"]
        )
        self.sample_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.sample_table, 1)
        return page

    def _create_point_page(self) -> QWidget:
        """创建图像预览、提示点生成和手工编辑页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>提示点生成与图像预览</h1>"))

        toolbar = QHBoxLayout()
        self.point_project_combo = QComboBox()
        self.point_project_combo.currentIndexChanged.connect(self.refresh_point_samples)
        self.point_sample_combo = QComboBox()
        self.point_sample_combo.currentIndexChanged.connect(self.load_current_sample)
        self.point_strategy_combo = QComboBox()
        self.point_strategy_combo.addItems(["随机采样", "中心区域采样", "距离变换采样", "网格候选采样"])
        self.foreground_count = QSpinBox()
        self.foreground_count.setRange(0, 1000)
        self.foreground_count.setValue(3)
        self.background_count = QSpinBox()
        self.background_count.setRange(0, 1000)
        self.background_count.setValue(3)
        self.safe_distance = QSpinBox()
        self.safe_distance.setRange(0, 100)
        self.safe_distance.setValue(5)
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999999)
        self.seed_spin.setValue(42)
        generate_button = QPushButton("生成提示点")
        generate_button.clicked.connect(self.generate_points)
        self.show_points_check = QCheckBox("显示提示点")
        self.show_points_check.setChecked(True)
        self.show_points_check.toggled.connect(lambda value: self.viewer.set_show_points(value))
        self.mask_check = QCheckBox("显示真实掩码")
        self.mask_check.setChecked(True)
        self.mask_check.toggled.connect(self.toggle_mask)
        for widget in [
            QLabel("项目："), self.point_project_combo, QLabel("样本："), self.point_sample_combo,
            QLabel("策略："), self.point_strategy_combo, QLabel("前景数："), self.foreground_count,
            QLabel("背景数："), self.background_count, QLabel("安全距离："), self.safe_distance,
            QLabel("随机种子："), self.seed_spin, generate_button, self.show_points_check, self.mask_check,
        ]:
            toolbar.addWidget(widget)
        layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.viewer = ImageViewer()
        self.viewer.point_clicked.connect(self.add_manual_point)
        left_layout.addWidget(self.viewer)
        controls = QHBoxLayout()
        for text, callback in [
            ("上一张", self.previous_sample), ("下一张", self.next_sample),
            ("适应窗口", self.viewer.fit_image), ("原始比例", self.viewer.original_size),
        ]:
            button = QPushButton(text)
            button.clicked.connect(callback)
            controls.addWidget(button)
        self.manual_class_combo = QComboBox()
        self.manual_class_combo.addItems(["前景", "背景"])
        self.manual_mode_check = QCheckBox("手工点击添加")
        self.manual_mode_check.toggled.connect(lambda value: setattr(self.viewer, "add_mode", value))
        controls.addWidget(QLabel("手工类别："))
        controls.addWidget(self.manual_class_combo)
        controls.addWidget(self.manual_mode_check)
        controls.addWidget(QLabel("图例：绿色圆形=前景点；红色叉形=背景点"))
        left_layout.addLayout(controls)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(QLabel("<b>提示点列表</b>"))
        self.point_table = QTableWidget(0, 6)
        self.point_table.setHorizontalHeaderLabels(["ID", "X", "Y", "类别", "来源", "创建时间"])
        self.point_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        delete_point_button = QPushButton("删除选中提示点")
        delete_point_button.clicked.connect(self.delete_selected_point)
        clear_points_button = QPushButton("清空当前样本提示点")
        clear_points_button.clicked.connect(self.clear_current_points)
        right_layout.addWidget(self.point_table)
        right_layout.addWidget(delete_point_button)
        right_layout.addWidget(clear_points_button)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([1000, 400])
        layout.addWidget(splitter, 1)
        return page

    def _create_experiment_page(self) -> QWidget:
        """创建实验任务、预测掩码导入和指标计算页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>实验管理</h1>"))

        form = QHBoxLayout()
        self.experiment_project_combo = QComboBox()
        self.experiment_name = QLineEdit("新建分割实验")
        self.experiment_strategy = QComboBox()
        self.experiment_strategy.addItems(["随机采样", "中心区域采样", "距离变换采样", "网格候选采样"])
        create_button = QPushButton("创建实验任务")
        create_button.clicked.connect(self.create_experiment)
        import_prediction_button = QPushButton("导入预测掩码并计算指标")
        import_prediction_button.clicked.connect(self.import_prediction)
        for widget in [
            QLabel("项目："), self.experiment_project_combo, QLabel("实验名称："), self.experiment_name,
            QLabel("策略："), self.experiment_strategy, create_button, import_prediction_button,
        ]:
            form.addWidget(widget)
        layout.addLayout(form)

        self.experiment_table = QTableWidget(0, 10)
        self.experiment_table.setHorizontalHeaderLabels(
            ["ID", "项目", "实验名称", "策略", "状态", "IoU", "Dice", "准确率", "精确率", "召回率"]
        )
        self.experiment_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        layout.addWidget(self.experiment_table, 1)
        return page

    def _create_comparison_page(self) -> QWidget:
        """创建实验结果表格与 Matplotlib 指标比较图页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>结果对比</h1>"))
        top = QHBoxLayout()
        self.comparison_project_combo = QComboBox()
        refresh_button = QPushButton("刷新统计图")
        refresh_button.clicked.connect(self.refresh_comparison)
        top.addWidget(QLabel("项目筛选："))
        top.addWidget(self.comparison_project_combo)
        top.addWidget(refresh_button)
        top.addStretch()
        layout.addLayout(top)

        self.figure = Figure(figsize=(8, 4))
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(self.canvas, 1)
        return page

    def _create_export_page(self) -> QWidget:
        """创建提示点、实验统计和HTML报告导出页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>报告导出</h1>"))
        self.export_project_combo = QComboBox()
        buttons = [
            ("导出当前项目提示点 JSON", self.export_json),
            ("导出当前项目提示点 CSV", self.export_csv),
            ("导出当前项目实验统计 CSV", self.export_experiment_csv),
            ("导出当前项目 HTML 实验报告", self.export_report),
        ]
        layout.addWidget(QLabel("选择项目："))
        layout.addWidget(self.export_project_combo)
        for text, callback in buttons:
            button = QPushButton(text)
            button.clicked.connect(callback)
            layout.addWidget(button)
        layout.addStretch()
        return page

    def _create_settings_page(self) -> QWidget:
        """创建系统目录配置和数据库备份恢复页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>系统设置</h1>"))
        self.export_dir_edit = QLineEdit()
        save_button = QPushButton("保存默认导出目录")
        save_button.clicked.connect(self.save_settings)
        backup_button = QPushButton("备份数据库")
        backup_button.clicked.connect(self.backup_database)
        restore_button = QPushButton("从备份恢复数据库")
        restore_button.clicked.connect(self.restore_database)
        layout.addWidget(QLabel("默认导出目录："))
        layout.addWidget(self.export_dir_edit)
        layout.addWidget(save_button)
        layout.addWidget(backup_button)
        layout.addWidget(restore_button)
        layout.addStretch()
        return page

    def _create_log_page(self) -> QWidget:
        """创建操作日志查看页面。"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel("<h1>操作日志</h1>"))
        self.log_table = QTableWidget(0, 5)
        self.log_table.setHorizontalHeaderLabels(["时间", "用户", "操作", "详细信息", "级别"])
        layout.addWidget(self.log_table)
        return page

    def refresh_all(self) -> None:
        """刷新系统中多个页面的共享数据。"""
        self.refresh_projects()
        self.refresh_dataset_projects()
        self.refresh_samples()
        self.refresh_point_projects()
        self.refresh_experiment_projects()
        self.refresh_experiments()
        self.refresh_comparison_projects()
        self.refresh_export_projects()
        self.refresh_dashboard()
        self.refresh_logs()
        self.export_dir_edit.setText(self.service.default_export_dir())

    def _fill_project_combo(self, combo: QComboBox) -> None:
        """将项目列表填充到下拉框。"""
        previous = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("请选择项目", None)
        for project in self.service.list_projects():
            combo.addItem(project["name"], project["id"])
        index = combo.findData(previous)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def refresh_dashboard(self) -> None:
        """刷新首页统计卡片。"""
        for key, value in self.service.get_statistics().items():
            self.dashboard_labels[key].setText(str(value))

    def refresh_projects(self) -> None:
        """刷新项目管理表格。"""
        projects = self.service.list_projects()
        self.project_table.setRowCount(len(projects))
        for row, project in enumerate(projects):
            values = [project["id"], project["name"], project["point_strategy"], project["sample_count"], project["updated_at"]]
            for col, value in enumerate(values):
                self.project_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.project_table.resizeColumnsToContents()

    def clear_project_form(self) -> None:
        """清空项目编辑表单。"""
        for edit in [
            self.project_name, self.project_dataset_dir, self.project_image_dir,
            self.project_mask_dir, self.project_result_dir,
        ]:
            edit.clear()
        self.project_remark.clear()
        self.project_strategy.setCurrentIndex(0)

    def load_selected_project(self) -> None:
        """将表格选中项目加载到编辑表单。"""
        row = self.project_table.currentRow()
        if row < 0:
            return
        project_id = int(self.project_table.item(row, 0).text())
        project = next((item for item in self.service.list_projects() if item["id"] == project_id), None)
        if not project:
            return
        self.current_project_id = project_id
        self.project_name.setText(project["name"])
        self.project_dataset_dir.setText(project["dataset_dir"] or "")
        self.project_image_dir.setText(project["image_dir"] or "")
        self.project_mask_dir.setText(project["mask_dir"] or "")
        self.project_result_dir.setText(project["result_dir"] or "")
        self.project_strategy.setCurrentText(project["point_strategy"])
        self.project_remark.setPlainText(project["remark"] or "")

    def project_form_data(self) -> dict[str, str]:
        """获取项目表单数据。"""
        return {
            "name": self.project_name.text(),
            "dataset_dir": self.project_dataset_dir.text(),
            "image_dir": self.project_image_dir.text(),
            "mask_dir": self.project_mask_dir.text(),
            "result_dir": self.project_result_dir.text(),
            "point_strategy": self.project_strategy.currentText(),
            "remark": self.project_remark.toPlainText(),
        }

    def create_project(self) -> None:
        """创建项目并记录用户操作。"""
        try:
            project_id = self.service.create_project(self.project_form_data())
            self.service.db.log("新建项目", f"项目ID：{project_id}", self.user["username"])
            self.refresh_all()
            self.show_info("项目创建成功。")
        except Exception as error:
            self.show_error(str(error))

    def update_project(self) -> None:
        """保存当前选中项目修改内容。"""
        if not self.current_project_id:
            self.show_error("请先在项目表格中选择需要编辑的项目。")
            return
        try:
            self.service.update_project(self.current_project_id, self.project_form_data())
            self.service.db.log("编辑项目", f"项目ID：{self.current_project_id}", self.user["username"])
            self.refresh_all()
            self.show_info("项目编辑已保存。")
        except Exception as error:
            self.show_error(str(error))

    def delete_project(self) -> None:
        """确认后删除选中项目。"""
        if not self.current_project_id:
            self.show_error("请先选择需要删除的项目。")
            return
        if QMessageBox.question(self, APP_NAME, "删除项目会同时删除样本、提示点和实验记录，是否继续？") != QMessageBox.Yes:
            return
        self.service.delete_project(self.current_project_id)
        self.service.db.log("删除项目", f"项目ID：{self.current_project_id}", self.user["username"], "警告")
        self.current_project_id = None
        self.clear_project_form()
        self.refresh_all()

    def refresh_dataset_projects(self) -> None:
        """刷新数据集页面项目选择框。"""
        self._fill_project_combo(self.dataset_project_combo)

    def import_dataset(self) -> None:
        """通过界面选择目录并批量导入图像样本。"""
        project_id = self.dataset_project_combo.currentData()
        if not project_id:
            self.show_error("请先选择导入目标项目。")
            return
        if not self.dataset_image_dir.text():
            folder = QFileDialog.getExistingDirectory(self, "选择图像目录")
            if not folder:
                return
            self.dataset_image_dir.setText(folder)
        if not self.dataset_mask_dir.text():
            folder = QFileDialog.getExistingDirectory(self, "选择掩码目录，可取消跳过")
            if folder:
                self.dataset_mask_dir.setText(folder)
        try:
            dataset_id = self.service.import_dataset(
                int(project_id), self.dataset_name.text(),
                self.dataset_image_dir.text(), self.dataset_mask_dir.text(),
            )
            self.service.db.log("导入数据集", f"数据集ID：{dataset_id}", self.user["username"])
            self.refresh_all()
            self.show_info("数据集导入完成，已执行图像与掩码匹配检查。")
        except Exception as error:
            self.show_error(str(error))

    def refresh_samples(self) -> None:
        """刷新数据集管理页面的样本列表。"""
        project_id = self.dataset_project_combo.currentData()
        samples = self.service.list_samples(int(project_id)) if project_id else []
        self.sample_table.setRowCount(len(samples))
        for row, sample in enumerate(samples):
            values = [
                sample["id"], sample["name"], f"{sample['width']}×{sample['height']}",
                "正常" if sample["image_valid"] else "异常",
                "有效" if sample["mask_valid"] else "无效或未匹配",
                sample["check_message"], sample["image_path"], sample["mask_path"],
            ]
            for col, value in enumerate(values):
                self.sample_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.sample_table.resizeColumnsToContents()

    def refresh_point_projects(self) -> None:
        """刷新提示点页面的项目下拉框。"""
        self._fill_project_combo(self.point_project_combo)
        self.refresh_point_samples()

    def refresh_point_samples(self) -> None:
        """刷新当前项目下的提示点样本下拉框。"""
        project_id = self.point_project_combo.currentData()
        self.current_samples = self.service.list_samples(int(project_id)) if project_id else []
        self.point_sample_combo.blockSignals(True)
        self.point_sample_combo.clear()
        for sample in self.current_samples:
            self.point_sample_combo.addItem(sample["name"], sample["id"])
        self.point_sample_combo.blockSignals(False)
        self.current_sample_index = 0
        self.load_current_sample()

    def load_current_sample(self) -> None:
        """加载当前选中样本的图像、真实掩码和提示点。"""
        sample_id = self.point_sample_combo.currentData()
        if not sample_id:
            return
        sample = self.service.get_sample(int(sample_id))
        if not sample:
            return
        try:
            image = read_image(sample["image_path"])
            mask = read_mask(sample["mask_path"]) if sample["mask_path"] and sample["mask_valid"] else None
            points = self.service.list_points(sample["id"])
            self.viewer.set_content(image, mask if self.current_mask_visible else None, points)
            self.refresh_point_table(points)
        except ImageProcessingError as error:
            self.show_error(str(error))

    def toggle_mask(self, visible: bool) -> None:
        """切换真实掩码叠加显示。"""
        self.current_mask_visible = visible
        self.load_current_sample()

    def refresh_point_table(self, points: list[dict[str, Any]]) -> None:
        """刷新提示点属性表格。"""
        self.point_table.setRowCount(len(points))
        for row, point in enumerate(points):
            values = [point["id"], point["x"], point["y"], point["point_class"], point["source"], point["created_at"]]
            for col, value in enumerate(values):
                self.point_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.point_table.resizeColumnsToContents()

    def generate_points(self) -> None:
        """根据选择策略生成提示点。"""
        sample_id = self.point_sample_combo.currentData()
        if not sample_id:
            self.show_error("请先选择样本。")
            return
        try:
            count = self.service.generate_points(
                int(sample_id), self.point_strategy_combo.currentText(),
                self.foreground_count.value(), self.background_count.value(),
                self.safe_distance.value(), self.seed_spin.value(),
            )
            self.service.db.log("生成提示点", f"样本ID：{sample_id}，生成数量：{count}", self.user["username"])
            self.load_current_sample()
            self.show_info(f"提示点生成完成，共生成 {count} 个有效提示点。")
        except Exception as error:
            self.show_error(str(error))

    def add_manual_point(self, x: int, y: int) -> None:
        """处理预览图像点击事件，新增手工提示点。"""
        sample_id = self.point_sample_combo.currentData()
        if not sample_id:
            return
        try:
            point_class = self.manual_class_combo.currentText()
            self.service.add_point(int(sample_id), x, y, point_class, "人工点击")
            self.service.db.log("人工添加提示点", f"坐标：({x},{y})，类别：{point_class}", self.user["username"])
            self.load_current_sample()
        except Exception as error:
            self.show_error(str(error))

    def delete_selected_point(self) -> None:
        """删除提示点列表中选中的点。"""
        row = self.point_table.currentRow()
        if row < 0:
            self.show_error("请先选择需要删除的提示点。")
            return
        self.service.delete_point(int(self.point_table.item(row, 0).text()))
        self.load_current_sample()

    def clear_current_points(self) -> None:
        """确认后清空当前样本提示点。"""
        sample_id = self.point_sample_combo.currentData()
        if not sample_id:
            return
        if QMessageBox.question(self, APP_NAME, "确定清空当前样本的全部提示点吗？") == QMessageBox.Yes:
            self.service.clear_points(int(sample_id))
            self.load_current_sample()

    def previous_sample(self) -> None:
        """切换至上一张样本图像。"""
        if self.point_sample_combo.count():
            index = max(0, self.point_sample_combo.currentIndex() - 1)
            self.point_sample_combo.setCurrentIndex(index)

    def next_sample(self) -> None:
        """切换至下一张样本图像。"""
        if self.point_sample_combo.count():
            index = min(self.point_sample_combo.count() - 1, self.point_sample_combo.currentIndex() + 1)
            self.point_sample_combo.setCurrentIndex(index)

    def refresh_experiment_projects(self) -> None:
        """刷新实验管理页面项目选择框。"""
        self._fill_project_combo(self.experiment_project_combo)

    def create_experiment(self) -> None:
        """创建实验任务。"""
        project_id = self.experiment_project_combo.currentData()
        if not project_id:
            self.show_error("请先选择实验所属项目。")
            return
        try:
            experiment_id = self.service.create_experiment(
                {
                    "project_id": int(project_id),
                    "name": self.experiment_name.text(),
                    "strategy": self.experiment_strategy.currentText(),
                    "parameters": {"说明": "V1.0仅记录实验参数，预测掩码由用户导入。"},
                }
            )
            self.service.db.log("创建实验任务", f"实验ID：{experiment_id}", self.user["username"])
            self.refresh_experiments()
            self.show_info("实验任务已创建。")
        except Exception as error:
            self.show_error(str(error))

    def refresh_experiments(self) -> None:
        """刷新实验任务及指标表格。"""
        experiments = self.service.list_experiments()
        self.experiment_table.setRowCount(len(experiments))
        for row, item in enumerate(experiments):
            values = [
                item["id"], item["project_name"], item["name"], item["strategy"], item["status"],
                self.metric_text(item["iou"]), self.metric_text(item["dice"]),
                self.metric_text(item["accuracy"]), self.metric_text(item["precision_value"]),
                self.metric_text(item["recall"]),
            ]
            for col, value in enumerate(values):
                self.experiment_table.setItem(row, col, QTableWidgetItem(value))
        self.experiment_table.resizeColumnsToContents()

    def import_prediction(self) -> None:
        """导入真实预测掩码并计算对应样本指标。"""
        row = self.experiment_table.currentRow()
        if row < 0:
            self.show_error("请先在实验列表中选择实验任务。")
            return
        experiment_id = int(self.experiment_table.item(row, 0).text())
        project_name = self.experiment_table.item(row, 1).text()
        projects = self.service.list_projects()
        project = next((p for p in projects if p["name"] == project_name), None)
        if not project:
            self.show_error("无法定位实验所属项目。")
            return
        samples = self.service.list_samples(project["id"])
        if not samples:
            self.show_error("该项目没有样本，无法计算评价指标。")
            return
        sample_names = [sample["name"] for sample in samples]
        name, accepted = QInputDialog.getItem(self, APP_NAME, "请选择用于评价的真实掩码样本：", sample_names, 0, False)
        if not accepted:
            return
        sample = next(item for item in samples if item["name"] == name)
        path, _ = QFileDialog.getOpenFileName(self, "选择真实预测掩码", "", "图像文件 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if not path:
            return
        try:
            metrics = self.service.import_prediction_and_compute(experiment_id, sample["id"], path)
            self.service.db.log("计算实验指标", f"实验ID：{experiment_id}，IoU={metrics['iou']:.4f}", self.user["username"])
            self.refresh_experiments()
            self.show_info(
                "评价指标计算完成：\n"
                f"IoU={metrics['iou']:.4f}，Dice={metrics['dice']:.4f}，"
                f"准确率={metrics['accuracy']:.4f}。"
            )
        except Exception as error:
            self.show_error(str(error))

    def refresh_comparison_projects(self) -> None:
        """刷新结果对比项目筛选框。"""
        self._fill_project_combo(self.comparison_project_combo)

    def refresh_comparison(self) -> None:
        """根据真实实验记录绘制多指标柱状对比图。"""
        project_id = self.comparison_project_combo.currentData()
        experiments = self.service.list_experiments(int(project_id)) if project_id else self.service.list_experiments()
        valid = [item for item in experiments if item["iou"] is not None]
        self.figure.clear()
        axis = self.figure.add_subplot(111)
        if not valid:
            axis.text(0.5, 0.5, "暂无结果\n请先导入预测掩码并计算评价指标。", ha="center", va="center", fontsize=14)
            axis.set_axis_off()
        else:
            names = [item["name"][:12] for item in valid]
            iou = [item["iou"] for item in valid]
            dice = [item["dice"] for item in valid]
            positions = list(range(len(valid)))
            axis.bar([p - 0.18 for p in positions], iou, width=0.36, label="IoU", color="#1565c0")
            axis.bar([p + 0.18 for p in positions], dice, width=0.36, label="Dice", color="#2e7d32")
            axis.set_xticks(positions, names, rotation=20)
            axis.set_ylim(0, 1.05)
            axis.set_ylabel("指标值")
            axis.set_title("实验结果横向对比")
            axis.legend()
            axis.grid(axis="y", linestyle="--", alpha=0.4)
        self.canvas.draw()

    def refresh_export_projects(self) -> None:
        """刷新导出页面项目选择框。"""
        self._fill_project_combo(self.export_project_combo)

    def export_project_points(self) -> list[dict[str, Any]]:
        """查询当前导出项目的全部提示点及关联样本名称。"""
        project_id = self.export_project_combo.currentData()
        if not project_id:
            raise ValueError("请先选择需要导出的项目。")
        return self.service.db.fetch_all(
            """
            SELECT pp.*, s.name AS sample_name
            FROM prompt_points pp JOIN samples s ON pp.sample_id=s.id
            WHERE s.project_id=? ORDER BY pp.sample_id, pp.id
            """,
            (int(project_id),),
        )

    def export_json(self) -> None:
        """导出项目提示点 JSON 数据。"""
        try:
            path, _ = QFileDialog.getSaveFileName(self, "导出提示点JSON", str(Path(self.service.default_export_dir()) / "提示点数据.json"), "JSON文件 (*.json)")
            if path:
                export_points_json(self.export_project_points(), path)
                self.service.db.log("导出提示点JSON", path, self.user["username"])
                self.show_info(f"导出成功：{path}")
        except (ValueError, ExportError) as error:
            self.show_error(str(error))

    def export_csv(self) -> None:
        """导出项目提示点 CSV 数据。"""
        try:
            path, _ = QFileDialog.getSaveFileName(self, "导出提示点CSV", str(Path(self.service.default_export_dir()) / "提示点数据.csv"), "CSV文件 (*.csv)")
            if path:
                export_points_csv(self.export_project_points(), path)
                self.service.db.log("导出提示点CSV", path, self.user["username"])
                self.show_info(f"导出成功：{path}")
        except (ValueError, ExportError) as error:
            self.show_error(str(error))

    def export_experiment_csv(self) -> None:
        """导出项目实验统计 CSV 数据。"""
        project_id = self.export_project_combo.currentData()
        if not project_id:
            self.show_error("请先选择需要导出的项目。")
            return
        try:
            path, _ = QFileDialog.getSaveFileName(self, "导出实验统计CSV", str(Path(self.service.default_export_dir()) / "实验统计.csv"), "CSV文件 (*.csv)")
            if path:
                export_experiments_csv(self.service.list_experiments(int(project_id)), path)
                self.service.db.log("导出实验统计CSV", path, self.user["username"])
                self.show_info(f"导出成功：{path}")
        except ExportError as error:
            self.show_error(str(error))

    def export_report(self) -> None:
        """导出项目 HTML 实验分析报告。"""
        project_id = self.export_project_combo.currentData()
        if not project_id:
            self.show_error("请先选择需要导出的项目。")
            return
        project = next((p for p in self.service.list_projects() if p["id"] == project_id), None)
        try:
            path, _ = QFileDialog.getSaveFileName(self, "导出HTML实验报告", str(Path(self.service.default_export_dir()) / "实验报告.html"), "HTML文件 (*.html)")
            if path and project:
                export_html_report(project["name"], self.service.list_experiments(int(project_id)), path)
                self.service.db.log("导出实验报告", path, self.user["username"])
                self.show_info(f"报告导出成功：{path}")
        except ExportError as error:
            self.show_error(str(error))

    def save_settings(self) -> None:
        """保存默认导出目录设置。"""
        directory = self.export_dir_edit.text().strip()
        if not directory:
            self.show_error("默认导出目录不能为空。")
            return
        try:
            Path(directory).mkdir(parents=True, exist_ok=True)
            self.service.set_config("default_export_dir", directory)
            self.show_info("系统配置已保存。")
        except OSError as error:
            self.show_error(f"保存默认目录失败：{error}")

    def backup_database(self) -> None:
        """执行 SQLite 数据库备份。"""
        try:
            path = self.service.backup_database()
            self.service.db.log("备份数据库", path, self.user["username"])
            self.show_info(f"数据库备份成功：{path}")
        except Exception as error:
            self.show_error(str(error))

    def restore_database(self) -> None:
        """选择备份数据库文件后恢复本地数据。"""
        path, _ = QFileDialog.getOpenFileName(self, "选择数据库备份文件", "", "SQLite数据库 (*.db)")
        if not path:
            return
        if QMessageBox.question(self, APP_NAME, "恢复操作会覆盖当前数据库，是否继续？") != QMessageBox.Yes:
            return
        try:
            self.service.restore_database(path)
            self.show_info("数据库恢复成功，请重启软件以重新加载全部数据。")
        except Exception as error:
            self.show_error(str(error))

    def refresh_logs(self) -> None:
        """刷新本地操作日志表格。"""
        logs = self.service.get_logs()
        self.log_table.setRowCount(len(logs))
        for row, log in enumerate(logs):
            values = [log["created_at"], log["username"], log["action"], log["detail"], log["level"]]
            for col, value in enumerate(values):
                self.log_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.log_table.resizeColumnsToContents()

    @staticmethod
    def metric_text(value: Any) -> str:
        """将评价指标格式化为表格文本。"""
        return f"{float(value):.4f}" if value is not None else "暂无结果"

    def show_error(self, message: str) -> None:
        """显示统一中文错误提示框。"""
        QMessageBox.critical(self, APP_NAME, message)

    def show_info(self, message: str) -> None:
        """显示统一中文信息提示框。"""
        QMessageBox.information(self, APP_NAME, message)
```