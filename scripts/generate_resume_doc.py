"""Generate the polished DeepTrace V1 resume guide as a Word document."""

# Chinese document copy intentionally uses full-width punctuation and long resume sentences.
# ruff: noqa: E501, RUF001

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

NAVY = "102A43"
TEAL = "0F766E"
PALE_TEAL = "E8F5F2"
PALE_BLUE = "EAF2F8"
PALE_AMBER = "FFF4E5"
SLATE = "334E68"
MUTED = "627D98"
WHITE = "FFFFFF"
LIGHT_BORDER = "CBD5E1"


def set_cell_shading(cell: Any, color: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), color)


def set_cell_margins(cell: Any, *, top: int = 100, start: int = 120, bottom: int = 100, end: int = 120) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.first_child_found_in("w:tcMar")
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for name, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        element = margins.find(qn(f"w:{name}"))
        if element is None:
            element = OxmlElement(f"w:{name}")
            margins.append(element)
        element.set(qn("w:w"), str(value))
        element.set(qn("w:type"), "dxa")


def set_run_font(run: Any, size: float, *, bold: bool = False, color: str = SLATE) -> None:
    run.font.name = "Aptos"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def add_text(paragraph: Any, text: str, *, size: float = 10.5, bold: bool = False, color: str = SLATE) -> Any:
    run = paragraph.add_run(text)
    set_run_font(run, size, bold=bold, color=color)
    return run


def add_bullet(document: Document, text: str, *, compact: bool = False) -> None:
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(2 if compact else 5)
    paragraph.paragraph_format.line_spacing = 1.1
    add_text(paragraph, text, size=10)


def add_number(document: Document, text: str) -> None:
    paragraph = document.add_paragraph(style="List Number")
    paragraph.paragraph_format.space_after = Pt(5)
    add_text(paragraph, text, size=10)


def add_callout(document: Document, title: str, body: str, *, color: str = PALE_TEAL) -> None:
    table = document.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    cell = table.cell(0, 0)
    set_cell_shading(cell, color)
    set_cell_margins(cell, top=160, start=180, bottom=160, end=180)
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(3)
    add_text(paragraph, title, size=10.5, bold=True, color=NAVY)
    paragraph = cell.add_paragraph()
    paragraph.paragraph_format.space_after = Pt(0)
    add_text(paragraph, body, size=9.5, color=SLATE)
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def style_table(table: Any, *, header_color: str = NAVY) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    for index, row in enumerate(table.rows):
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if index == 0:
                set_cell_shading(cell, header_color)
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    set_run_font(
                        run,
                        9 if index else 9.5,
                        bold=index == 0,
                        color=WHITE if index == 0 else SLATE,
                    )


def add_heading(document: Document, text: str, level: int = 1) -> Any:
    paragraph = document.add_heading(text, level=level)
    paragraph.paragraph_format.keep_with_next = True
    return paragraph


def add_page_number(paragraph: Any) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_text(paragraph, "DEEPTRACE V1  ·  ", size=8, color=MUTED)
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend((begin, instruction, separate, end))
    set_run_font(run, 8, color=MUTED)


def configure_document(document: Document) -> None:
    section = document.sections[0]
    section.top_margin = Cm(1.7)
    section.bottom_margin = Cm(1.5)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)

    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Aptos"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(SLATE)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    normal.paragraph_format.line_spacing = 1.12

    for name, size, color in (
        ("Title", 28, NAVY),
        ("Heading 1", 17, NAVY),
        ("Heading 2", 12.5, TEAL),
        ("Heading 3", 10.5, NAVY),
    ):
        style = styles[name]
        style.font.name = "Aptos Display"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(12 if name != "Title" else 0)
        style.paragraph_format.space_after = Pt(6)

    for section in document.sections:
        header = section.header.paragraphs[0]
        header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        add_text(header, "DEEPTRACE  /  AI AGENT ENGINEERING", size=8, bold=True, color=TEAL)
        add_page_number(section.footer.paragraphs[0])


def load_metrics(report_path: Path) -> dict[str, Any]:
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("evaluation_mode") != "offline_snapshot":
        raise ValueError("resume document only accepts an offline_snapshot report")
    aggregate = report["aggregate"]
    if aggregate["passed_count"] != aggregate["case_count"]:
        raise ValueError("evaluation report has failed cases; fix them before generating resume claims")
    return report


def add_cover(document: Document, report: dict[str, Any]) -> None:
    document.add_paragraph().paragraph_format.space_after = Pt(24)
    label = document.add_paragraph()
    label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(label, "PORTFOLIO PROJECT  ·  V1 RELEASE", size=9, bold=True, color=TEAL)

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(10)
    title.paragraph_format.space_after = Pt(5)
    add_text(title, "DeepTrace V1", size=34, bold=True, color=NAVY)

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.paragraph_format.space_after = Pt(10)
    add_text(subtitle, "可恢复、证据驱动的深度研究 Agent", size=17, bold=True, color=SLATE)

    target = document.add_paragraph()
    target.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_text(target, "面向 AI Agent / LLM 应用开发岗位", size=11, color=MUTED)

    document.add_paragraph().paragraph_format.space_after = Pt(10)
    table = document.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    values = (
        ("5", "Agent 角色"),
        (str(report["aggregate"]["case_count"]), "固定评测题"),
        ("20", "来源快照"),
        (f"{report['aggregate']['passed_count']}/{report['aggregate']['case_count']}", "离线通过"),
    )
    for cell, (number, label_text) in zip(table.rows[0].cells, values, strict=True):
        set_cell_shading(cell, NAVY)
        set_cell_margins(cell, top=220, start=80, bottom=220, end=80)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_text(paragraph, number, size=19, bold=True, color=WHITE)
        paragraph = cell.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_text(paragraph, label_text, size=8.5, color="D9E2EC")

    document.add_paragraph().paragraph_format.space_after = Pt(14)
    add_callout(
        document,
        "简历定位",
        "用一个项目同时证明：Agent 状态图编排、结构化输出、证据审计、可恢复执行、"
        "全栈交付与可量化评测。重点不是堆叠 Prompt，而是把不确定的模型调用放进可控的软件系统。",
    )

    meta = document.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.paragraph_format.space_before = Pt(14)
    add_text(meta, "文档日期：2026-07-13  ·  状态：DeepTrace V1 已实现并验证", size=9, color=MUTED)
    document.add_page_break()


def add_resume_content(document: Document, report: dict[str, Any]) -> None:
    add_heading(document, "1. 简历中的项目定位", 1)
    paragraph = document.add_paragraph()
    add_text(paragraph, "项目名称：", bold=True, color=NAVY)
    add_text(paragraph, "DeepTrace｜可恢复、证据驱动的深度研究 Agent")
    paragraph = document.add_paragraph()
    add_text(paragraph, "一句话简介：", bold=True, color=NAVY)
    add_text(
        paragraph,
        "基于 LangGraph 构建五角色深度研究工作流，用确定性 Evidence Engine、"
        "Claim–Evidence 映射与质量审计保证报告引用可追踪，并通过 PostgreSQL checkpoint 实现任务恢复。",
    )
    paragraph = document.add_paragraph()
    add_text(paragraph, "技术栈行：", bold=True, color=NAVY)
    add_text(
        paragraph,
        "Python / LangGraph / Pydantic / FastAPI / SSE / PostgreSQL / React / TypeScript / "
        "DeepSeek API / Tavily / Docker Compose / Pytest / Playwright",
    )

    add_heading(document, "2. 可直接粘贴的完整版（4 条）", 1)
    bullets = (
        "基于 LangGraph 设计 Planner、Researcher、Verifier、Writer、Auditor 五角色有界状态图，"
        "使用 Pydantic 结构化契约和搜索/Token/时间/循环预算，支持自动执行与人工审批，避免自由对话式 Agent 的不可控循环。",
        "自研 Evidence Engine 与 Claim–Evidence 数据模型，完成 URL 规范化、SHA-256 内容去重、"
        "稳定证据 ID、来源分类和确定性可点击引用；Auditor 检查未知引用、支持关系、来源多样性与冲突披露。",
        "使用 FastAPI + SSE 构建任务控制与增量事件协议，结合 PostgreSQL、Alembic 和 LangGraph Checkpointer "
        "持久化任务、事件及图状态，实现暂停/恢复/取消、Last-Event-ID 断线补发和服务启动恢复。",
        "抽象 DeepSeek/Tavily/Fake Provider 统一接口，对超时、429、临时 5xx 实现有界退避；"
        "构建 React/TypeScript 控制台与 web/api/db 三服务 Docker Compose，并以 10 题离线快照评测验证证据管线 10/10 通过。",
    )
    for bullet in bullets:
        add_bullet(document, bullet)

    add_heading(document, "3. 一页简历精简版（3 条）", 1)
    compact_bullets = (
        "使用 LangGraph + Pydantic 构建五角色深度研究状态图，支持人工审批、预算守卫、补搜/修订上限和 PostgreSQL checkpoint 恢复。",
        "设计 Evidence Engine 与 Claim–Evidence 引用审计，保证报告引用均可解析到已入库证据，并检测支持关系、来源多样性和证据冲突。",
        "基于 FastAPI/SSE + React/TypeScript + PostgreSQL 完成端到端研究控制台，以 Docker Compose 一键交付；10 题离线证据回归 10/10 通过。",
    )
    for bullet in compact_bullets:
        add_bullet(document, bullet)

    add_callout(
        document,
        "ATS 提示",
        "版面紧张时，优先保留 LangGraph、FastAPI、PostgreSQL、React/TypeScript、"
        "DeepSeek、Tavily、Docker Compose。不要把所有 Python 包都塞进技术栈。",
        color=PALE_BLUE,
    )


def add_stack_matrix(document: Document) -> None:
    add_heading(document, "4. 技术栈如何讲出深度", 1)
    rows = (
        ("Agent 编排", "LangGraph", "显式状态、条件边、中断、恢复、检查点", "不是多角色 Prompt 拼接"),
        ("数据契约", "Pydantic", "Agent 输入输出严格校验、拒绝额外字段", "阻止无效结构进入领域状态"),
        ("可信研究", "Evidence Engine", "URL 规范化、SHA-256 去重、稳定证据 ID", "项目核心自研能力"),
        ("模型与搜索", "DeepSeek + Tavily", "统一 Provider、JSON Output、错误映射", "可替换且无 Key 可演示"),
        ("API 与事件", "FastAPI + SSE", "REST 控制、实时事件、Last-Event-ID 补发", "适配服务器单向推送"),
        ("持久化", "PostgreSQL + Alembic", "领域状态、事件、报告、checkpoint", "重启后任务仍可读取/恢复"),
        ("前端", "React + TypeScript", "轨迹、证据、报告、质量可视化", "完整用户闭环"),
        ("交付", "Docker Compose + Nginx", "迁移、反向代理、健康依赖", "三服务一键复现"),
        ("质量", "Pytest / Vitest / Playwright", "单元、契约、图集成、浏览器 E2E", "Fake Provider 保证确定性"),
    )
    table = document.add_table(rows=1, cols=4)
    headers = ("层次", "技术", "解决的问题", "简历价值")
    for cell, value in zip(table.rows[0].cells, headers, strict=True):
        cell.text = value
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values, strict=True):
            cell.text = value
    style_table(table)

    add_heading(document, "推荐讲解顺序", 2)
    for value in (
        "先讲 LangGraph：证明你理解状态、边、循环和恢复，而不是只会调用模型。",
        "再讲 Evidence Engine：说明可信引用是确定性代码约束，不是要求模型“不要幻觉”。",
        "然后讲 FastAPI、SSE 和 PostgreSQL：证明任务能够长期运行、观察与恢复。",
        "最后讲 React、Docker 与测试：证明项目可演示、可复现、可验证。",
    ):
        add_number(document, value)


def add_metrics(document: Document, report: dict[str, Any]) -> None:
    add_heading(document, "5. 已验证的量化结果", 1)
    aggregate = report["aggregate"]
    metrics = aggregate["metrics"]
    rows = (
        ("固定评测题", str(aggregate["case_count"]), "evaluation/data/research_cases.json", "10 个固定题目"),
        ("来源快照", "20", "每题 2 个独立域名", "20 条可追踪快照"),
        ("用例通过", f"{aggregate['passed_count']}/{aggregate['case_count']}", "offline_snapshot report", "离线回归 10/10 通过"),
        ("引用覆盖率", f"{metrics['citation_coverage']:.0%}", "Auditor 确定性计算", "关键主张引用覆盖率 100%"),
        ("引用支持率", f"{metrics['citation_support']:.0%}", "Claim–Evidence 关系", "引用支持率 100%"),
        ("来源多样性", f"{metrics['source_diversity']:.0%}", "独立域名计数", "来源多样性 100%"),
        ("任务完整度", f"{metrics['task_completeness']:.0%}", "已解决主张占比", "任务完整度 100%"),
        ("自动化验证", "38 + 4 + 1", "Pytest / Vitest / Playwright", "后端、前端与浏览器 E2E 全量通过"),
        ("容器服务", "3", "docker compose ps", "web/api/db 均通过健康检查"),
    )
    table = document.add_table(rows=1, cols=4)
    for cell, value in zip(table.rows[0].cells, ("指标", "结果", "证据", "简历写法"), strict=True):
        cell.text = value
    for values in rows:
        cells = table.add_row().cells
        for cell, value in zip(cells, values, strict=True):
            cell.text = value
    style_table(table, header_color=TEAL)

    add_callout(
        document,
        "必须保留的真实性边界",
        "10/10 与四项 100% 来自 offline_snapshot：它证明固定快照上的状态图、证据映射和引用审计稳定，"
        "不代表 DeepSeek 准确率、Tavily 召回率或生产可用率。真实 Provider 因未配置 Key，不写成已完成评测。",
        color=PALE_AMBER,
    )


def add_architecture_story(document: Document) -> None:
    add_heading(document, "6. 架构与数据流（面试白板版）", 1)
    flow = document.add_table(rows=1, cols=7)
    values = (
        "React\n控制台",
        "→",
        "FastAPI\nREST + SSE",
        "→",
        "LangGraph\n五角色状态图",
        "→",
        "PostgreSQL\n状态 + Checkpoint",
    )
    for index, (cell, value) in enumerate(zip(flow.rows[0].cells, values, strict=True)):
        cell.text = value
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell, top=180, bottom=180)
        set_cell_shading(cell, PALE_BLUE if index % 2 == 0 else WHITE)
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in paragraph.runs:
            set_run_font(run, 9 if index % 2 == 0 else 14, bold=True, color=NAVY if index % 2 == 0 else TEAL)

    document.add_paragraph()
    stages = (
        ("1", "Intake", "校验 ResearchRequest，创建任务与预算，不调用 LLM。"),
        ("2", "Planner", "拆分子问题；人工模式进入 Approval Gate。"),
        ("3", "Researcher", "并行调用 Tavily/Fake Search，单个失败不取消其他搜索。"),
        ("4", "Evidence Engine", "规范化、去重、来源分类，生成稳定 evidence_id。"),
        ("5", "Verifier", "生成关键主张，建立 SUPPORTS / CONTRADICTS / CONTEXT 关系。"),
        ("6", "Writer", "只引用已入库 Claim/Evidence ID，由代码渲染来源链接。"),
        ("7", "Auditor", "计算四项指标并检查无效引用、孤立证据和冲突披露。"),
        ("8", "Finalize", "达到门槛则 COMPLETED，否则保留 PARTIAL 和局限说明。"),
    )
    table = document.add_table(rows=1, cols=3)
    for cell, value in zip(table.rows[0].cells, ("步骤", "组件", "职责"), strict=True):
        cell.text = value
    for values in stages:
        cells = table.add_row().cells
        for cell, value in zip(cells, values, strict=True):
            cell.text = value
    style_table(table)


def add_interview_story(document: Document) -> None:
    add_heading(document, "7. 三分钟面试讲解", 1)
    story = (
        ("问题", "普通研究 Agent 容易无限循环、伪造引用、重启丢进度，而且结果难以复现和评测。"),
        ("编排", "我用 LangGraph 把五类角色组织成显式状态图，用代码限制补搜、修订、时间和 Token，而不是依赖 Agent 自律。"),
        ("可信性", "SearchResult 先进入 Evidence Engine；Writer 只能引用已入库 ID；Auditor 再检查存在性、支持关系、多样性和冲突。"),
        ("工程化", "FastAPI/SSE 提供控制与事件，PostgreSQL 保存领域状态和 checkpoint，React 展示执行轨迹、证据和质量。"),
        ("供应商", "DeepSeek、Tavily 与 Fake Provider 共用协议，错误统一映射，密钥只来自环境变量。"),
        ("验证", "10 题离线快照完整执行状态图并 10/10 通过；Docker 三服务健康，API 重启后仍读取到已完成任务、证据和报告。"),
    )
    table = document.add_table(rows=0, cols=2)
    for title, body in story:
        cells = table.add_row().cells
        cells[0].text = title
        cells[1].text = body
        set_cell_shading(cells[0], TEAL)
        set_cell_margins(cells[0], top=140, bottom=140)
        set_cell_margins(cells[1], top=140, bottom=140)
        for run in cells[0].paragraphs[0].runs:
            set_run_font(run, 9.5, bold=True, color=WHITE)
        for run in cells[1].paragraphs[0].runs:
            set_run_font(run, 9.5, color=SLATE)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    add_heading(document, "常见追问", 2)
    questions = (
        ("为什么不用一次 Prompt 完成？", "单次调用无法提供节点级预算、人工门控、增量事件、检查点恢复和结构化审计。"),
        ("LangGraph 提供什么，你实现了什么？", "框架提供图执行与 checkpoint 接口；证据模型、引用渲染、质量公式、Provider 错误映射和 SSE 领域协议由项目实现。"),
        ("为什么 SSE 而不是 WebSocket？", "V1 主要是服务器单向推送运行事件；SSE 协议简单、浏览器原生重连，并支持 Last-Event-ID 补发。"),
        ("100% 是否过于理想？", "它是确定性离线回归，不评价实时检索或模型推理；真实评测应扩大人工标注集并报告失败样本、成本和置信区间。"),
    )
    for question, answer in questions:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.keep_with_next = True
        add_text(paragraph, question, size=10.5, bold=True, color=NAVY)
        paragraph = document.add_paragraph()
        add_text(paragraph, answer, size=10)


def add_checklist(document: Document) -> None:
    add_heading(document, "8. 投递前检查清单", 1)
    checks = (
        "项目名称、仓库名称和简历名称统一使用 DeepTrace。",
        "技术栈中保留 LangGraph、FastAPI、PostgreSQL、React/TypeScript、DeepSeek、Tavily、Docker。",
        "量化数字与 reports/evaluation/deeptrace-v1-offline.json 一致。",
        "任何 100% 前都写清“离线快照评测”，不写成模型准确率。",
        "README 的一键启动、评测和测试命令可在干净环境复现。",
        "录制 60–90 秒演示，展示计划审批、实时轨迹、证据、引用和质量指标。",
        "公开仓库不包含 .env、API Key、数据库卷、Word 简历或个人信息。",
        "面试时能明确区分框架能力与自己的 Evidence Engine、引用审计和恢复设计。",
    )
    for item in checks:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.left_indent = Cm(0.25)
        add_text(paragraph, "□  ", size=11, bold=True, color=TEAL)
        add_text(paragraph, item, size=10)

    add_callout(
        document,
        "最终建议",
        "这份项目最有竞争力的表述不是“做了一个会搜索的聊天机器人”，而是："
        "把不确定的 LLM 与搜索调用装进一个有状态、有预算、有证据链、能恢复、可评测的软件系统。",
    )


def generate(output_path: Path, report_path: Path) -> Path:
    report = load_metrics(report_path)
    document = Document()
    configure_document(document)
    properties = document.core_properties
    properties.title = "DeepTrace V1 简历项目写法与技术栈说明"
    properties.subject = "AI Agent / LLM 应用开发简历项目"
    properties.author = "DeepTrace"
    properties.keywords = "LangGraph, FastAPI, PostgreSQL, React, DeepSeek, Tavily, AI Agent"

    add_cover(document, report)
    add_resume_content(document, report)
    add_stack_matrix(document)
    document.add_section(WD_SECTION.NEW_PAGE)
    add_metrics(document, report)
    add_architecture_story(document)
    add_interview_story(document)
    add_checklist(document)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
    return output_path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report",
        type=Path,
        default=root / "reports" / "evaluation" / "deeptrace-v1-offline.json",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=root / "DeepTrace_V1_简历项目写法与技术栈说明_最终版.docx",
    )
    args = parser.parse_args()
    path = generate(args.output, args.report)
    print(path)


if __name__ == "__main__":
    main()
