"""跨模块分析接口：可比短名单查询、报告对照段落生成与来源核对。

这些固定路径必须比通用资源路由先注册，否则 `/{module}/{entry_id}` 会把
`comparability` 之类静态段当成 entry_id。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query

from app.schemas import ActionResult
from app.services import service_for
from app.services.assessment_report import AssessmentReportService
from app.services.biodiversity_index import BiodiversityIndexService

router = APIRouter(prefix="/api", tags=["跨模块分析"])


def _years(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [
        part.strip()
        for part in raw.replace("，", ",").replace("、", ",").split(",")
        if part.strip()
    ]


@router.get("/biodiversity_index/comparability", response_model=dict)
def comparability(
    area: str | None = Query(default=None),
    years: str | None = Query(default=None),
) -> dict[str, Any]:
    service = service_for("biodiversity_index")
    assert isinstance(service, BiodiversityIndexService)
    result = service.comparability(area=area, years=_years(years))
    result["ok"] = True
    result["message"] = (
        f"可比短名单共 {len(result['groups'])} 组"
        if result["groups"]
        else "没有可进入短名单的评估记录"
    )
    return result


@router.get("/assessment_report/{report_id}/comparison", response_model=dict)
def comparison_state(report_id: int) -> dict[str, Any]:
    service = service_for("assessment_report")
    assert isinstance(service, AssessmentReportService)
    report = service.get_entry(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"报告档案 {report_id} 不存在或已归档")
    state = report["comparison_state"]
    return {
        "ok": True,
        "report_id": report_id,
        "比较年度": report.get("比较年度", ""),
        "对照状态": state["status"],
        "可提交": state["可提交"],
        "changes": state["changes"],
        "affected_paragraphs": state["affected_paragraphs"],
        "sections": state["sections"],
        "message": state["message"],
        "comparison": report.get("comparison"),
    }


@router.post("/assessment_report/{report_id}/comparison", response_model=ActionResult)
def generate_comparison(report_id: int, payload: dict[str, Any]) -> ActionResult:
    service = service_for("assessment_report")
    assert isinstance(service, AssessmentReportService)
    report, message, comparison = service.generate_comparison(report_id, payload)
    return ActionResult(
        ok=report is not None,
        message=message,
        entry={"report": report, "comparison": comparison} if report is not None else None,
    )
