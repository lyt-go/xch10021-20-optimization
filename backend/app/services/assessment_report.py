"""评价报告领域服务：报告档案的登记、状态流转，以及可比区组对照段落的生成与复核。

对照段落只从生物多样性评估的可比短名单里选材：同名区域、同一口径、一年一条，
并且必须关联到一份已审定的报告档案。服务端保存实际比较的年份、指数和来源
快照；来源记录事后被更正时，报告重新打开即可识别受影响的段落。
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.services import comparability
from app.services.base import BaseModuleService
from app.store import store

APPROVED_STATUSES = ("已审定", "已发布")
DRAFT_STATUS = "编写中"
COMPARISON_FIELD = "comparison"
CHANGED_STATUS = "来源已变更"
VALID_STATUS = "有效"


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _as_text(value: Any) -> str:
    return comparability.text(value)


def _index_pair(field: str, selected: list[dict[str, Any]]) -> str:
    parts = []
    for item in sorted(selected, key=lambda entry: entry["年度"]):
        value = item.get(field)
        parts.append(f"{item['年度']}：{value if value is not None else '—'}")
    return "；".join(parts)


def _indices(selected: list[dict[str, Any]]) -> dict[str, dict[str, float | None]]:
    return {
        field: {
            item["年度"]: item.get(field)
            for item in sorted(selected, key=lambda entry: entry["年度"])
        }
        for field in comparability.INDEX_FIELDS
    }


def _caliber_text(group: dict[str, Any]) -> str:
    cal = group["口径"]
    return "；".join(
        f"{field} {cal.get(field) or '—'}" for field in comparability.CALIBER_FIELDS
    )


def _build_paragraph(
    group: dict[str, Any],
    selected: list[dict[str, Any]],
    approved: dict[str, Any],
) -> str:
    ordered = sorted(selected, key=lambda item: item["年度"])
    years = "、".join(item["年度"] for item in ordered)
    cal = group["口径"]
    shannon = "、".join(
        f"{item['年度']} 年 "
        f"{item.get('Shannon指数') if item.get('Shannon指数') is not None else '—'}"
        for item in ordered
    )
    simpson = "、".join(
        f"{item['年度']} 年 "
        f"{item.get('Simpson指数') if item.get('Simpson指数') is not None else '—'}"
        for item in ordered
    )
    sources = "、".join(f"评估记录 {item['record_id']}" for item in ordered)
    return (
        f"生物多样性对照（{years} 年）：{group['评估区域']} 各年评估采用同一口径，"
        f"调查窗 {cal.get('调查窗')}、取样覆盖 {cal.get('取样覆盖')}、"
        f"统计方法 {cal.get('统计方法')}。Shannon 指数：{shannon}；"
        f"Simpson 指数：{simpson}。来源：{sources}；"
        f"审定稿：《{approved.get('报告标题')}》（报告档案 {approved.get('id')}，"
        f"{approved.get('status')}）。"
    )


def _section(
    paragraph: str, *, ok: bool, note: str
) -> dict[str, Any]:
    return {"名称": "对照段落", "可提交": ok, "说明": note, "paragraph": paragraph}


class AssessmentReportService(BaseModuleService):
    MODULE = "assessment_report"
    ENTITY = "报告档案"
    OPERATION_TERM = "提交报告"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "报告标题", "监测周期", "评价海域", "环境等级", "主要结论", "编制人",
        "报告状态", "比较年度", "对照口径", "Shannon指数对照", "Simpson指数对照",
        "对照状态", "对照段落", "备注说明",
    ]
    REQUIRED_FIELDS = ["报告标题", "监测周期", "评价海域"]
    STATUS_ORDER = ["编写中", "已提交", "已审定", "已发布"]
    ACTION_RULES = {"提交报告": "已提交", "审定通过": "已审定", "发布报告": "已发布"}
    NEGATIVE_ACTIONS = []

    # ---------- 报告对照段落 ----------

    def generate_comparison(
        self, report_id: int, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        with store.edit(self.MODULE):
            return self._generate_comparison(report_id, values)

    def _generate_comparison(
        self, report_id: int, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str, dict[str, Any] | None]:
        report = store.find(self.MODULE, report_id)
        if report is None:
            return None, f"报告档案 {report_id} 不存在或已归档", None
        if report.get("status") != DRAFT_STATUS:
            return None, (
                f"报告当前为{report.get('status') or '未设状态'}，"
                "只有编写中的草稿可以重新生成对照段落"
            ), None

        area = _as_text(values.get("评估区域")) or _as_text(report.get("评价海域"))
        if not area:
            return None, "报告缺少评价海域，无法匹配可比区组", None
        if _as_text(report.get("评价海域")) and area != _as_text(report.get("评价海域")):
            return None, f"评估区域「{area}」与报告评价海域「{report.get('评价海域')}」不一致", None

        years = values.get("years") or values.get("比较年度") or []
        if isinstance(years, str):
            years = [part for part in years.replace("，", "、").replace(",", "、").split("、")]
        record_ids = values.get("record_ids") or values.get("记录编号") or []
        if isinstance(record_ids, (str, int)):
            record_ids = [record_ids]
        group_key = _as_text(values.get("group_key"))

        rows = list(store.rows("biodiversity_index"))
        group, selected, problems = comparability.resolve_selection(
            rows,
            area=area,
            years=[str(year) for year in years],
            record_ids=list(record_ids),
            group_key=group_key or None,
        )
        if group is None:
            return None, "未能确定可比区组：" + "；".join(problems), None

        approved, approved_problem = self._resolve_approved(report, values)
        if approved is None:
            return None, approved_problem, None

        approved_link = {
            "id": approved.get("id"),
            "报告标题": approved.get("报告标题"),
            "status": approved.get("status"),
            "评价海域": approved.get("评价海域"),
            "监测周期": approved.get("监测周期"),
        }
        selected = [dict(item, 审定稿=approved_link) for item in selected]
        paragraph = _build_paragraph(group, selected, approved)

        comparison = {
            "status": VALID_STATUS,
            "saved_at": _now(),
            "group_key": group["group_key"],
            "评估区域": group["评估区域"],
            "口径": dict(group["口径"]),
            "signature": selected[0]["signature"],
            "requested_years": [str(year) for year in years],
            "compared_years": [item["年度"] for item in selected],
            "indices": _indices(selected),
            "selected": selected,
            "approved": approved_link,
            "paragraph": paragraph,
            "sections": [
                _section(paragraph, ok=True, note="来源与选定口径一致")
            ],
        }

        report["比较年度"] = "、".join(item["年度"] for item in selected)
        report["对照口径"] = _caliber_text(group)
        report["Shannon指数对照"] = _index_pair("Shannon指数", selected)
        report["Simpson指数对照"] = _index_pair("Simpson指数", selected)
        report["对照段落"] = paragraph
        report["对照状态"] = comparison["status"]
        report[COMPARISON_FIELD] = comparison
        return report, (
            f"对照段落已生成，采用 {'、'.join(comparison['compared_years'])} 年可比区组"
        ), comparison

    def _resolve_approved(
        self, report: dict[str, Any], values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        reports = list(store.rows(self.MODULE))
        explicit = values.get("审定稿编号", values.get("审定稿id"))
        if explicit not in (None, ""):
            try:
                approved_id = int(explicit)
            except (TypeError, ValueError):
                return None, f"审定稿编号 {explicit!r} 不是有效整数"
            approved = next(
                (row for row in reports if int(row.get("id", 0)) == approved_id), None
            )
            if approved is None:
                return None, f"审定稿 {approved_id} 不存在"
            if approved.get("status") not in APPROVED_STATUSES:
                return None, (
                    f"报告档案 {approved_id} 当前为{approved.get('status') or '未设状态'}，"
                    "不是已审定的稿次"
                )
            if _as_text(approved.get("评价海域")) != _as_text(report.get("评价海域")):
                return None, "审定稿的评价海域与当前报告不一致"
            return approved, ""

        candidates = [
            row for row in reports
            if row.get("id") != report.get("id")
            and row.get("status") in APPROVED_STATUSES
            and _as_text(row.get("评价海域")) == _as_text(report.get("评价海域"))
        ]
        if not candidates:
            return None, (
                f"评价海域「{report.get('评价海域')}」没有已审定的报告可作为审定稿，"
                "请先完成审定或指定审定稿编号"
            )
        if len(candidates) > 1:
            listing = "；".join(
                f"{row.get('id')}《{row.get('报告标题')}》（{row.get('status')}）"
                for row in candidates
            )
            return None, f"同一评价海域有多份已审定稿，请指定审定稿编号：{listing}"
        return candidates[0], ""

    # ---------- 报告重新打开时的来源核对 ----------

    def comparison_state(self, report: dict[str, Any]) -> dict[str, Any]:
        comparison = report.get(COMPARISON_FIELD)
        if not isinstance(comparison, dict):
            return {
                "status": "未生成",
                "可提交": True,
                "affected_paragraphs": [],
                "changes": [],
                "sections": [],
                "message": "报告尚未生成对照段落，不涉及历史资料比对。",
            }

        rows = list(store.rows("biodiversity_index"))
        changes: list[str] = []
        for item in comparison.get("selected") or []:
            year = item.get("年度", "")
            record_id = item.get("record_id")
            current = next(
                (row for row in rows if str(row.get("id")) == str(record_id)), None
            )
            if current is None:
                changes.append(f"来源评估记录 {record_id}（{year} 年）已不存在")
                continue
            if current.get("status") != comparability.REVIEWED_STATUS:
                changes.append(
                    f"来源评估记录 {record_id}（{year} 年）状态由"
                    f"{comparability.REVIEWED_STATUS}变为{current.get('status') or '空'}"
                )
            saved_signature = item.get("signature") or []
            current_signature = comparability.caliber_signature(current)
            for note in comparability.describe_signature_change(saved_signature, current_signature):
                changes.append(f"来源评估记录 {record_id}（{year} 年）{note}")
            for field in comparability.INDEX_FIELDS:
                saved_value = item.get(field)
                current_value = comparability.index_number(current.get(field))
                if saved_value != current_value:
                    changes.append(
                        f"来源评估记录 {record_id}（{year} 年）{field}由"
                        f"{saved_value if saved_value is not None else '空'}更正为"
                        f"{current_value if current_value is not None else '空'}"
                    )

        approved = comparison.get("approved") or {}
        approved_id = approved.get("id")
        current_approved = next(
            (row for row in store.rows(self.MODULE) if str(row.get("id")) == str(approved_id)),
            None,
        )
        if current_approved is None:
            changes.append(f"关联审定稿（报告档案 {approved_id}）已不存在")
        elif current_approved.get("status") not in APPROVED_STATUSES:
            changes.append(
                f"关联审定稿（报告档案 {approved_id}）状态变为"
                f"{current_approved.get('status') or '空'}，不再是审定稿"
            )

        saved_sections = comparison.get("sections") or []
        invalidated = any(section.get("可提交") is False for section in saved_sections)
        if not changes and not invalidated:
            sections = saved_sections or [
                _section(
                    comparison.get("paragraph", ""),
                    ok=True,
                    note="来源与选定口径一致",
                )
            ]
            return {
                "status": VALID_STATUS,
                "可提交": True,
                "affected_paragraphs": [],
                "changes": [],
                "sections": sections,
                "message": "对照段落的来源、口径和指数与保存时一致，可提交审定。",
            }

        if changes:
            note = "来源记录或口径已被更正，需重新核对后再提交：" + "；".join(changes)
            paragraph = comparison.get("paragraph", "")
        else:
            note = "对照段落被手工修改，需重新生成后再提交"
            paragraph = next(
                (section.get("paragraph", "") for section in saved_sections), ""
            )
        sections = [_section(paragraph, ok=False, note=note)]
        return {
            "status": CHANGED_STATUS,
            "可提交": False,
            "affected_paragraphs": ["对照段落"],
            "changes": changes,
            "sections": sections,
            "message": (
                "对照段落受来源更正影响，暂不能提交审定。"
                if changes
                else "对照段落被手工修改，需重新生成后才能提交审定。"
            ),
        }

    def decorate(self, report: dict[str, Any]) -> dict[str, Any]:
        decorated = dict(report)
        state = self.comparison_state(report)
        decorated["对照状态"] = state["status"]
        decorated["对照可否提交"] = state["可提交"]
        decorated["comparison_state"] = state
        return decorated

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        entry = super().get_entry(entry_id)
        return self.decorate(entry) if entry is not None else None

    def list_entries(self, **kwargs: Any) -> tuple[list[dict[str, Any]], int]:
        items, total = super().list_entries(**kwargs)
        return [self.decorate(item) for item in items], total

    # ---------- 状态流转 ----------

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return super()._run_action(entry_id, action)
        if action == "提交报告":
            state = self.comparison_state(entry)
            if not state["可提交"]:
                return None, f"对照段落不能提交审定：{state['message']}"
        return super()._run_action(entry_id, action)

    def _update_entry(
        self, entry_id: int, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, list[str]]:
        entry, problems = super()._update_entry(entry_id, values)
        if entry is None:
            return None, problems
        # 手工改写对照段落会让已保存的来源快照失去对应关系，必须重新生成。
        comparison = entry.get(COMPARISON_FIELD)
        if (
            "对照段落" in values
            and isinstance(comparison, dict)
            and values["对照段落"] != comparison.get("paragraph")
        ):
            comparison["status"] = CHANGED_STATUS
            comparison["sections"] = [
                _section(
                    values["对照段落"],
                    ok=False,
                    note="对照段落被手工修改，需重新生成后再提交",
                )
            ]
            entry["对照状态"] = CHANGED_STATUS
        return entry, []
