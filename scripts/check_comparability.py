"""生物多样性可比性判定与报告对照段落的端到端检查。

运行：cd backend && WORKBENCH_DB=/tmp/wb-check.sqlite3 .venv/bin/python ../scripts/check_comparability.py
脚本只做接口级的顺序检查，失败即退出非零。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(ROOT))

os.environ.setdefault("WORKBENCH_DB", "/tmp/workbench-check.sqlite3")
Path(os.environ["WORKBENCH_DB"]).unlink(missing_ok=True)

from app.services.assessment_report import AssessmentReportService  # noqa: E402
from app.services.biodiversity_index import BiodiversityIndexService  # noqa: E402


def main() -> int:
    biodiversity = BiodiversityIndexService()
    reports = AssessmentReportService()

    shortlist = biodiversity.comparability(area="七洲列岛礁区", years=["2019", "2024"])
    assert shortlist["missing"] == [], shortlist["missing"]
    assert len(shortlist["groups"]) == 2, shortlist["groups"]
    primary = shortlist["groups"][0]
    assert primary["年份"] == ["2024", "2019"], primary["年份"]
    assert primary["口径"]["调查窗"] == "03-01/05-31"
    assert [item["Shannon指数"] for item in primary["区组"]] == [1.8, 1.2]

    report, message, comparison = reports.generate_comparison(1, {"years": ["2019", "2024"]})
    assert report is not None, message
    assert comparison["compared_years"] == ["2019", "2024"]
    assert comparison["indices"]["Shannon指数"] == {"2019": 1.2, "2024": 1.8}
    assert comparison["approved"]["id"] == 2

    state = reports.get_entry(1)["comparison_state"]
    assert state["status"] == "有效" and state["可提交"], state

    entry, problems = biodiversity.update_entry(2, {"调查窗": "04-01/06-30"})
    assert entry is not None and not problems
    assert entry["status"] == "已评估", entry["status"]

    state = reports.get_entry(1)["comparison_state"]
    assert state["status"] == "来源已变更" and not state["可提交"], state
    assert state["affected_paragraphs"] == ["对照段落"]
    assert any("调查窗由 03-01/05-31 更正为 04-01/06-30" in item for item in state["changes"])
    rejected, reason = reports.run_action(1, "提交报告")
    assert rejected is None and "暂不能提交审定" in reason, reason

    missing_report, missing_message, _ = reports.generate_comparison(1, {"years": ["2019", "2020"]})
    assert missing_report is None and "缺少 2020 年度" in missing_message, missing_message

    print("check_comparability: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
