"""生物多样性评估领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

除常规登记和状态流转外，还负责把已复核的评估整理成可比短名单，
供评价报告挑选历史区组。
"""
from __future__ import annotations

from typing import Any

from app.services import comparability
from app.services.base import BaseModuleService
from app.store import store


class BiodiversityIndexService(BaseModuleService):
    MODULE = "biodiversity_index"
    ENTITY = "评估记录"
    OPERATION_TERM = "提交评估"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "评估区域", "评估年度", "调查窗", "取样覆盖", "统计方法",
        "Shannon指数", "Simpson指数", "物种丰富度", "均匀度指数",
        "评估人", "评估日期", "备注说明",
    ]
    REQUIRED_FIELDS = [
        "评估区域", "调查窗", "取样覆盖", "统计方法", "Shannon指数", "Simpson指数",
    ]
    STATUS_ORDER = ["待评估", "已评估", "已复核", "需重算"]
    ACTION_RULES = {"提交评估": "已评估", "复核通过": "已复核", "申请重算": "需重算"}
    NEGATIVE_ACTIONS = []

    def _run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = store.find(self.MODULE, entry_id)
        if entry is not None and action == "复核通过":
            issues = comparability.caliber_issues(entry)
            if issues:
                return None, f"口径不完整，无法复核：{'；'.join(issues)}"
        return super()._run_action(entry_id, action)

    def _update_entry(
        self, entry_id: int, values: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, list[str]]:
        entry, problems = super()._update_entry(entry_id, values)
        if entry is None:
            return None, problems
        # 已完成复核的记录若被更正口径，必须重新复核，不能带着旧结论进入比对。
        reviewed_fields = [
            field for field in comparability.CALIBER_FIELDS + ("评估日期", "评估年度")
            if field in values
        ]
        if entry.get("status") == comparability.REVIEWED_STATUS and reviewed_fields:
            entry["status"] = "已评估"
            entry["pending"] = True
            entry["revision_note"] = f"更正{'、'.join(reviewed_fields)}，需重新复核"
        return entry, []

    def comparability(
        self,
        *,
        area: str | None = None,
        years: list[str] | None = None,
    ) -> dict[str, Any]:
        """返回可比短名单，以及未入选记录和缺失说明。"""
        rows = list(store.rows(self.MODULE))
        wanted_years = [str(year).strip() for year in (years or []) if str(year).strip()]
        report = comparability.build_shortlist(rows, area=area, years=wanted_years)
        report["missing"] = comparability.missing_notes(
            report["groups"], report["excluded"], wanted_years, area=area, all_rows=rows
        )
        report["requested"] = wanted_years
        return report
