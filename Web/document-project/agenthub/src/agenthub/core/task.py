"""任务分解与分发模块 (Ralph Loop)。

支持基于规则和关键字的智能任务分解，自动生成依赖图和并行执行组。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SubTask:
    """分解后的子任务 (不可变)。"""

    id: str
    description: str
    dependencies: tuple[str, ...] = ()
    priority: str = "medium"
    estimated_scope: str = "medium"
    file_patterns: tuple[str, ...] = ()


@dataclass(frozen=True)
class TaskPlan:
    """任务分解计划 (不可变)。"""

    main_task: str
    sub_tasks: tuple[SubTask, ...] = ()
    context: str = ""

    @property
    def total_tasks(self) -> int:
        return len(self.sub_tasks)

    @property
    def has_dependencies(self) -> bool:
        return any(t.dependencies for t in self.sub_tasks)


class TaskDecomposer:
    """任务分解器。

    将主任务分解为可并行执行的子任务列表。
    支持三种分解策略:
    1. 关键字分割: 检测并列关键词 (同时/分别/、)
    2. 领域分割: 检测功能领域 (前端/后端/测试)
    3. 文件范围分割: 检测文件路径或目录引用

    自动分析依赖关系，生成 DAG 执行图。
    """

    # 并行关键词
    PARALLEL_KEYWORDS = ("同时", "并且", "以及", "分别", "各自", "并行", "一起")
    # 分隔符
    SEPARATOR_CHARS = ("、", "，", ",", ";", "；")
    # 领域标记
    DOMAIN_MARKERS = (
        ("前端", ("UI", "页面", "组件", "样式", "CSS", "Vue", "React", "HTML")),
        ("后端", ("API", "接口", "服务", "路由", "控制器", "中间件")),
        ("数据库", ("SQL", "表", "迁移", "索引", "ORM", "查询")),
        ("测试", ("测试", "test", "spec", "覆盖率", "mock")),
        ("文档", ("文档", "README", "说明", "注释")),
        ("配置", ("配置", "config", "环境", "env", "Docker")),
    )

    async def decompose(self, main_task: str, context: str = "") -> TaskPlan:
        """分解主任务。

        参数:
            main_task: 主任务描述
            context: 项目上下文 (目录结构、技术栈等)

        返回:
            TaskPlan 包含子任务列表和依赖关系
        """
        if not main_task or not main_task.strip():
            return TaskPlan(main_task=main_task)

        # Step 1: 尝试关键字分割
        sub_descriptions = self._split_by_keywords(main_task)

        # Step 2: 如果只有单个任务，尝试领域分割
        if len(sub_descriptions) <= 1:
            sub_descriptions = self._split_by_domain(main_task)

        # Step 3: 如果仍然只有一个，保持原样
        if len(sub_descriptions) <= 1:
            sub_descriptions = [main_task]

        # Step 4: 生成子任务和依赖关系
        sub_tasks = self._build_sub_tasks(sub_descriptions, main_task)

        return TaskPlan(
            main_task=main_task,
            sub_tasks=tuple(sub_tasks),
            context=context,
        )

    def _split_by_keywords(self, task: str) -> list[str]:
        """基于并行关键词和分隔符拆分任务。"""
        # 先检查是否有并行关键词
        for kw in self.PARALLEL_KEYWORDS:
            if kw in task:
                parts = task.split(kw)
                result = [p.strip() for p in parts if p.strip()]
                if len(result) > 1:
                    return result

        # 再检查分隔符
        for sep in self.SEPARATOR_CHARS:
            if sep in task:
                parts = task.split(sep)
                result = [p.strip() for p in parts if p.strip()]
                if len(result) > 1:
                    return result

        return [task]

    def _split_by_domain(self, task: str) -> list[str]:
        """基于功能领域拆分任务。"""
        found_domains: list[tuple[str, tuple[str, ...]]] = []

        for domain_name, markers in self.DOMAIN_MARKERS:
            for marker in markers:
                if marker.lower() in task.lower():
                    found_domains.append((domain_name, markers))
                    break

        if not found_domains:
            return [task]

        return [
            f"{domain_name}: 处理「{task}」中与{domain_name}相关的部分"
            for domain_name, _ in found_domains
        ]

    def _build_sub_tasks(
        self,
        descriptions: list[str],
        main_task: str,
    ) -> list[SubTask]:
        """构建子任务列表并分析依赖关系。"""
        tasks: list[SubTask] = []

        for idx, desc in enumerate(descriptions):
            task_id = uuid.uuid4().hex[:8]
            scope = self._estimate_scope(desc)
            patterns = self._extract_file_patterns(desc)

            # 分析与其他子任务的关系
            dependencies = self._infer_dependencies(idx, descriptions, desc)

            tasks.append(SubTask(
                id=task_id,
                description=desc,
                dependencies=tuple(dependencies),
                priority="high" if idx == 0 else "medium",
                estimated_scope=scope,
                file_patterns=tuple(patterns),
            ))

        return tasks

    def _estimate_scope(self, description: str) -> str:
        """估算任务范围。"""
        large_markers = ("重构", "重写", "整体", "全部", "系统")
        small_markers = ("修复", "修改", "调整", "添加", "删除")

        for marker in large_markers:
            if marker in description:
                return "large"

        for marker in small_markers:
            if marker in description:
                return "small"

        return "medium"

    def _extract_file_patterns(self, description: str) -> list[str]:
        """从任务描述中提取文件路径模式。"""
        import re

        patterns: list[str] = []
        # 匹配 src/xxx, test/xxx, *.py 等
        file_pattern = r'(?:src|test|tests|docs|config|lib|app)/[\w./\-*]+'
        matches = re.findall(file_pattern, description)
        patterns.extend(matches)

        # 匹配 *.ext 模式
        ext_pattern = r'\*\.\w+'
        matches = re.findall(ext_pattern, description)
        patterns.extend(matches)

        return patterns

    def _infer_dependencies(
        self,
        current_idx: int,
        all_descriptions: list[str],
        current_desc: str,
    ) -> list[str]:
        """推断任务间的依赖关系。

        规则:
        - 如果任务描述中包含 "先"/"首先"/"第一步"，则无依赖
        - 如果任务描述中包含 "然后"/"接着"/"之后"/"再"，则依赖前一个
        - 默认: 无依赖 (可并行)
        """
        sequential_markers = ("然后", "接着", "之后", "再", "接着做", "完成后")
        first_markers = ("先", "首先", "第一步", "开始")

        for marker in sequential_markers:
            if marker in current_desc:
                # 依赖前面的所有任务 (简化: 只依赖最近的前驱)
                return [str(current_idx - 1)] if current_idx > 0 else []

        for marker in first_markers:
            if marker in current_desc:
                return []

        # 默认无依赖 - 可并行
        return []
