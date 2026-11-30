"""生物多样性评估的可比性判定。

评估区名相同并不等于可比较：调查窗、取样覆盖和统计方法三项口径必须一致，
且只有已复核的评估记录能进入可比短名单。同名区域下的不同口径是平行方案，
各自成组，不能压成一年一条。

调查窗只比较月日，不比较年份：2019 年的 03-01/05-31 与 2024 年的
03-01/05-31 属于同一调查窗；一轮编制里通常会出现两到三个互不一致的取样窗，
它们各自成组，同名区域不会被合并成一条时间序列。
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any

# 判定可比时逐项核对的口径字段，顺序即报告里展示的顺序。
CALIBER_FIELDS: tuple[str, ...] = ("调查窗", "取样覆盖", "统计方法")

REVIEWED_STATUS = "已复核"
AREA_FIELD = "评估区域"
YEAR_FIELD = "年度"
INDEX_FIELDS: tuple[str, ...] = ("Shannon指数", "Simpson指数")

_RANGE_SEPARATOR = re.compile(r"\s*(?:至|～|~|—|–|\.\.|…|\s-\s)\s*")
_SLASH_SEPARATOR = re.compile(r"\s*[/／]\s*")
_TRAILING_NOTE = re.compile(r"[（(][^）)]*[）)]\s*$")
_ISO_DATE = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_MONTH_DAY = re.compile(r"^(\d{1,2})[-/.](\d{1,2})$")
_CHINESE_DAY = re.compile(r"^(\d{1,2})月(\d{1,2})日?$")
_CHINESE_MONTH = re.compile(r"^(\d{1,2})月$")


def text(value: Any) -> str:
    return str(value or "").strip()


def parse_date(value: Any) -> date | None:
    """接受 YYYY-MM-DD、YYYY-MM、YYYY，无法解析时返回 None。"""
    raw = text(value)
    if not raw:
        return None
    for length, suffix in ((10, ""), (7, "-01"), (4, "-01-01")):
        candidate = raw[:length] + suffix if len(raw) >= length else ""
        if not candidate:
            continue
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            continue
    return None


def _month_day(token: str) -> tuple[int, int] | None:
    token = token.strip()
    match = _ISO_DATE.match(token)
    if match:
        month, day = int(match.group(2)), int(match.group(3))
        return (month, day) if _valid_month_day(month, day) else None
    match = _MONTH_DAY.match(token)
    if match:
        month, day = int(match.group(1)), int(match.group(2))
        return (month, day) if _valid_month_day(month, day) else None
    match = _CHINESE_DAY.match(token)
    if match:
        month, day = int(match.group(1)), int(match.group(2))
        return (month, day) if _valid_month_day(month, day) else None
    match = _CHINESE_MONTH.match(token)
    if match:
        month = int(match.group(1))
        return (month, 1) if 1 <= month <= 12 else None
    return None


def _valid_month_day(month: int, day: int) -> bool:
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return False
    try:
        date(2000, month, day)  # 闰年，允许 02-29
        return True
    except ValueError:
        return False


def parse_window(value: Any) -> tuple[int, int, int, int] | None:
    """解析调查窗为 (起始月, 起始日, 结束月, 结束日)，只保留月日。

    先按 至/～/—/.. 等范围符切分；没有范围符时再按 `/` 切分，避免
    `3/1至5/31` 里的月日斜杠被误当成区间分隔。
    """
    raw = _TRAILING_NOTE.sub("", text(value))
    parts = [part for part in _RANGE_SEPARATOR.split(raw) if part.strip()]
    if len(parts) != 2:
        parts = [part for part in _SLASH_SEPARATOR.split(raw) if part.strip()]
    if len(parts) != 2:
        return None
    start, end = _month_day(parts[0]), _month_day(parts[1])
    if start is None or end is None or start > end:
        return None
    return (*start, *end)


def normalize_window(value: Any) -> str:
    window = parse_window(value)
    if window is None:
        return text(value)
    return "{:02d}-{:02d}/{:02d}-{:02d}".format(*window)


def survey_year(row: dict[str, Any]) -> str:
    """取评估所属年度：优先评估日期，其次记录里显式写的评估年度。"""
    assessment = parse_date(row.get("评估日期"))
    if assessment is not None:
        return str(assessment.year)
    explicit = text(row.get("评估年度"))
    return explicit if explicit.isdigit() else ""


def normalize_caliber(row: dict[str, Any], field: str) -> str:
    """规范口径值；调查窗按月日比较，其余去首尾空白。"""
    if field == "调查窗":
        return normalize_window(row.get(field))
    return text(row.get(field))


def caliber_signature(row: dict[str, Any]) -> tuple[str, str, str]:
    return tuple(normalize_caliber(row, field) for field in CALIBER_FIELDS)  # type: ignore[return-value]


def caliber(row: dict[str, Any], *, normalized: bool = False) -> dict[str, str]:
    if normalized:
        return {field: normalize_caliber(row, field) for field in CALIBER_FIELDS}
    return {field: text(row.get(field)) for field in CALIBER_FIELDS}


def caliber_issues(row: dict[str, Any]) -> list[str]:
    """返回妨碍进入可比短名单的口径问题，空列表表示口径齐全。"""
    issues: list[str] = []
    if not text(row.get(AREA_FIELD)):
        issues.append("缺少评估区域")
    for field in CALIBER_FIELDS:
        if not text(row.get(field)):
            issues.append(f"缺少{field}")
    if text(row.get("调查窗")) and parse_window(row.get("调查窗")) is None:
        issues.append("调查窗无法解析（应写成 MM-DD/MM-DD）")
    if text(row.get("评估日期")) and parse_date(row.get("评估日期")) is None:
        issues.append("评估日期无法解析")
    if not survey_year(row):
        issues.append("无法确定评估年度")
    return issues


def is_reviewed(row: dict[str, Any]) -> bool:
    return text(row.get("status")) == REVIEWED_STATUS


def is_comparable(row: dict[str, Any]) -> bool:
    """已复核且口径齐全可规范化，才进入可比短名单。"""
    return is_reviewed(row) and not caliber_issues(row)


def exclude_reason(row: dict[str, Any]) -> str:
    status = text(row.get("status")) or "空"
    if not is_reviewed(row):
        return f"状态为{status}，未复核"
    return "；".join(caliber_issues(row))


def index_number(value: Any) -> float | None:
    try:
        return float(text(value))
    except (TypeError, ValueError):
        return None


def snapshot_source(row: dict[str, Any], report_link: dict[str, Any] | None = None) -> dict[str, Any]:
    """报告保存来源时使用的快照；signature 用于之后判断口径是否被更正。"""
    year = survey_year(row)
    snapshot: dict[str, Any] = {
        "record_id": row.get("id"),
        YEAR_FIELD: year,
        AREA_FIELD: text(row.get(AREA_FIELD)),
        "调查窗": text(row.get("调查窗")),
        "取样覆盖": text(row.get("取样覆盖")),
        "统计方法": text(row.get("统计方法")),
        "评估日期": text(row.get("评估日期")),
        "status": text(row.get("status")),
        "signature": list(caliber_signature(row)),
    }
    for field in INDEX_FIELDS:
        snapshot[field] = index_number(row.get(field))
    if report_link is not None:
        # 每个区组都挂到报告（审定稿）上，便于追溯这次比较用了哪份稿。
        snapshot["审定稿"] = dict(report_link)
    return snapshot


def describe_signature_change(
    saved: list[str] | tuple[str, ...] | None, current: tuple[str, str, str]
) -> list[str]:
    changes: list[str] = []
    if not saved:
        return changes
    for field, before, after in zip(CALIBER_FIELDS, saved, current):
        if before != after:
            changes.append(f"{field}由 {before or '空'} 更正为 {after or '空'}")
    return changes


def build_shortlist(
    rows: list[dict[str, Any]],
    area: str | None = None,
    years: list[str] | None = None,
) -> dict[str, Any]:
    """单次遍历按「评估区域 + 口径」归并可比区组。

    - groups：每个可比口径方案一组，组内一年一条，按年度倒序；
    - excluded：未进入短名单的记录及原因（未复核、口径缺失、同年重复）；
    - 同名区域的不同口径各自成组，不合并。
    """
    wanted_area = text(area)
    wanted_years = [text(year) for year in (years or []) if text(year)]

    buckets: dict[tuple[str, tuple[str, str, str]], dict[str, Any]] = {}
    excluded: list[dict[str, Any]] = []
    for row in rows:
        if wanted_area and text(row.get(AREA_FIELD)) != wanted_area:
            continue
        if not is_comparable(row):
            excluded.append(_excluded_row(row, exclude_reason(row)))
            continue
        year = survey_year(row)
        key = (text(row.get(AREA_FIELD)), caliber_signature(row))
        group = buckets.setdefault(
            key,
            {
                "group_key": f"{key[0]}||{'|'.join(key[1])}",
                AREA_FIELD: key[0],
                "口径": caliber(row),
                "区组": [],
                "_duplicates": [],
            },
        )
        occupied = next((item for item in group["区组"] if item[YEAR_FIELD] == year), None)
        if occupied is not None:
            # 同口径同一年出现多条，是无法自动裁定的平行方案。
            group["_duplicates"].append(year)
            excluded.append(_excluded_row(
                row,
                f"{year} 年同口径已有可比记录（记录 {occupied['record_id']}），"
                "本条属于平行方案，需人工裁定",
            ))
            continue
        group["区组"].append(snapshot_source(row))

    groups: list[dict[str, Any]] = []
    for group in buckets.values():
        if not group["区组"]:
            continue
        group["区组"].sort(key=lambda item: item[YEAR_FIELD], reverse=True)
        all_years = [item[YEAR_FIELD] for item in group["区组"]]
        group["平行方案年份"] = sorted(set(group.pop("_duplicates")))
        group["全部年份"] = all_years
        if wanted_years:
            group["区组"] = [item for item in group["区组"] if item[YEAR_FIELD] in wanted_years]
        if not group["区组"]:
            continue
        group["年份"] = [item[YEAR_FIELD] for item in group["区组"]]
        # 可比性看完整口径组，而不是本次筛选出的年份。
        group["可比"] = len(all_years) >= 2
        groups.append(group)

    groups.sort(key=lambda item: (item[AREA_FIELD], -len(item["全部年份"]), item["group_key"]))
    return {"groups": groups, "excluded": excluded}


def _excluded_row(row: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "record_id": row.get("id"),
        AREA_FIELD: text(row.get(AREA_FIELD)),
        "评估日期": text(row.get("评估日期")),
        "调查窗": text(row.get("调查窗")),
        "取样覆盖": text(row.get("取样覆盖")),
        "统计方法": text(row.get("统计方法")),
        "status": text(row.get("status")),
        "原因": reason,
    }


def missing_notes(
    groups: list[dict[str, Any]],
    excluded: list[dict[str, Any]],
    years: list[str],
    area: str | None = None,
    all_rows: list[dict[str, Any]] | None = None,
) -> list[str]:
    """说明为什么凑不齐：缺哪一年的评估，或缺哪一项口径。"""
    requested = [text(year) for year in years if text(year)]
    rows = all_rows or []
    wanted_area = text(area)
    names = sorted({g[AREA_FIELD] for g in groups})
    if not names and wanted_area:
        names = [wanted_area]
    if not names and rows:
        names = sorted({text(r.get(AREA_FIELD)) for r in rows if text(r.get(AREA_FIELD))})

    notes: list[str] = []
    for name in names:
        area_groups = [g for g in groups if g[AREA_FIELD] == name]
        present = {year for g in area_groups for year in g["全部年份"]}
        absent = [year for year in requested if year not in present]
        for year in absent:
            same_year = [
                row for row in rows
                if text(row.get(AREA_FIELD)) == name and survey_year(row) == year
            ]
            if not same_year:
                notes.append(f"{name} 缺少 {year} 年度评估")
                continue
            detail = "；".join(
                f"记录 {row.get('id')}：{text(row.get('调查窗')) or '调查窗空'}"
                f"/{text(row.get('取样覆盖')) or '取样覆盖空'}"
                f"/{text(row.get('统计方法')) or '统计方法空'}（{_reason_for_row(row)}）"
                for row in same_year
            )
            notes.append(f"{name} 的 {year} 年记录未进入可比短名单：{detail}")
        if len(requested) >= 2 and area_groups and not absent:
            covers_all = [
                g for g in area_groups
                if all(year in g["全部年份"] for year in requested)
            ]
            if not covers_all:
                variants = "；".join(
                    f"{_signature_text(g)}（{ '、'.join(g['全部年份']) }）"
                    for g in area_groups
                )
                notes.append(
                    f"{name} 的 {'、'.join(requested)} 年分属不同口径，"
                    f"没有同一口径的连续区组：{variants}"
                )
    if not groups and not notes:
        for item in excluded:
            if "缺少" in item["原因"] or "无法" in item["原因"]:
                notes.append(
                    f"{item[AREA_FIELD]}（记录 {item['record_id']}）：{item['原因']}"
                )
        notes.append("没有评估记录能进入可比短名单（仅已复核且三项口径齐全的记录可入选）")
    return list(dict.fromkeys(notes))


def _signature_text(group: dict[str, Any]) -> str:
    cal = group["口径"]
    return "/".join(cal.get(field) or f"{field}空" for field in CALIBER_FIELDS)


def _reason_for_row(row: dict[str, Any]) -> str:
    if not is_reviewed(row):
        return exclude_reason(row)
    issues = caliber_issues(row)
    return "；".join(issues) if issues else "与所选口径不一致"


def resolve_selection(
    rows: list[dict[str, Any]],
    *,
    area: str | None = None,
    years: list[str] | None = None,
    record_ids: list[Any] | None = None,
    group_key: str | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], list[str]]:
    """把报告圈选的记录解析成一个可比口径组。

    返回 (group, selected_snapshots, problems)。selected_snapshots 是同口径、
    一年一条的区组快照；problems 非空时不应保存对照段落。
    """
    requested = [text(year) for year in (years or []) if text(year)]
    ids: list[int] = []
    for raw in record_ids or []:
        try:
            ids.append(int(raw))
        except (TypeError, ValueError):
            return None, [], [f"记录编号 {raw!r} 不是有效整数"]

    wanted_area = text(area)
    shortlist = build_shortlist(rows, area=wanted_area or None)
    groups = shortlist["groups"]

    group: dict[str, Any] | None = None
    if text(group_key):
        group = next((g for g in groups if g["group_key"] == text(group_key)), None)
        if group is None:
            return None, [], [f"找不到口径组合 {group_key}，可能尚未复核或口径不完整"]
    elif ids:
        memberships = {
            rid: [g for g in groups if any(item["record_id"] == rid for item in g["区组"])]
            for rid in ids
        }
        found = {g["group_key"] for rid in ids for g in memberships.get(rid, [])}
        if ids and all(memberships.get(rid) for rid in ids) and len(found) == 1:
            group = next(g for g in groups if g["group_key"] == next(iter(found)))
        elif len(found) > 1:
            variants = "；".join(
                f"记录 {rid}：" + "/".join(
                    (memberships[rid][0]["口径"].get(field) or "空")
                    for field in CALIBER_FIELDS
                )
                for rid in ids if memberships.get(rid)
            )
            return None, [], [
                "圈选记录跨多个口径方案，不能混成同一次比较，请只选同一口径的区组：" + variants
            ]
        else:
            return None, [], [_why_not_selectable(rows, ids, wanted_area)]
    elif wanted_area and requested:
        matches = [g for g in groups if all(year in g["年份"] for year in requested)]
        if len(matches) == 1:
            group = matches[0]
        elif len(matches) > 1:
            variants = "；".join(
                f"{_signature_text(g)}（{'、'.join(g['全部年份'])}）" for g in matches
            )
            return None, [], [
                f"{wanted_area} 在 {'、'.join(requested)} 年有多个口径方案，"
                f"请指定要采用的一组：{variants}"
            ]
        else:
            return None, [], missing_notes(
                groups, shortlist["excluded"], requested,
                area=wanted_area, all_rows=rows,
            )
    else:
        return None, [], ["请先筛出评估区域和年度，再圈选可比区组"]

    if ids:
        chosen = []
        for rid in ids:
            item = next((row for row in group["区组"] if row["record_id"] == rid), None)
            if item is None:
                return None, [], [_why_not_selectable(rows, [rid], wanted_area, group)]
            chosen.append(item)
    else:
        # 用完整口径组来查年份，再按要求的年度挑选，避免先筛选后丢年份。
        chosen = []
        for year in requested:
            item = next(
                (row for row in group["区组"] if row[YEAR_FIELD] == year), None
            )
            if item is None:
                elsewhere = [
                    other for other in groups
                    if other["group_key"] != group["group_key"] and year in other["年份"]
                ]
                if elsewhere:
                    return None, [], [
                        f"{group[AREA_FIELD]} 的 {year} 年区组属于另一口径，"
                        f"不能与所选口径 {_signature_text(group)} 合并比较："
                        + "；".join(
                            f"记录 {next(i['record_id'] for i in other['区组'] if i[YEAR_FIELD] == year)}"
                            f" 为 {_signature_text(other)}"
                            for other in elsewhere
                        )
                    ]
                return None, [], missing_notes(
                    [group], shortlist["excluded"], [year],
                    area=group[AREA_FIELD], all_rows=rows,
                )
            chosen.append(item)

    seen_years: dict[str, int] = {}
    for item in chosen:
        year = item[YEAR_FIELD]
        if year in seen_years:
            return None, [], [f"{year} 年圈选了多条区组，无法确定采用哪一条"]
        seen_years[year] = item["record_id"]

    selected_years = sorted(seen_years)
    if requested and sorted(set(requested)) != selected_years:
        absent = [year for year in requested if year not in seen_years]
        if absent:
            return None, [], missing_notes(
                [group], shortlist["excluded"], absent,
                area=group[AREA_FIELD], all_rows=rows,
            )
        return None, [], [
            f"圈选年度 {'、'.join(selected_years)} 与要求的 {'、'.join(sorted(set(requested)))} 不一致"
        ]
    if len(selected_years) < 2:
        return None, [], [
            f"只选到 {'、'.join(selected_years)} 年一条区组，历年比较至少需要两个年度"
        ]

    chosen.sort(key=lambda item: item[YEAR_FIELD])
    return group, chosen, []


def _why_not_selectable(
    rows: list[dict[str, Any]],
    ids: list[int],
    area: str,
    group: dict[str, Any] | None = None,
) -> str:
    details: list[str] = []
    for rid in ids:
        row = next((item for item in rows if str(item.get("id")) == str(rid)), None)
        if row is None:
            details.append(f"记录 {rid} 不存在")
            continue
        name = text(row.get(AREA_FIELD))
        if area and name != area:
            details.append(f"记录 {rid} 属于「{name or '未填区域'}」，与报告海域「{area}」不一致")
            continue
        year = survey_year(row)
        if not is_reviewed(row):
            details.append(f"记录 {rid}（{year or '年度未知'}）{exclude_reason(row)}")
            continue
        issues = caliber_issues(row)
        if issues:
            details.append(f"记录 {rid}（{year or '年度未知'}）{'；'.join(issues)}")
            continue
        signature = caliber_signature(row)
        if group is not None and signature != tuple(group["区组"][0]["signature"]):
            details.append(
                f"记录 {rid}（{year}）的口径 {_signature_text({'口径': caliber(row)})} "
                f"与所选区组 {_signature_text(group)} 不一致"
            )
            continue
        # 口径本身没问题，但不在短名单里；多半是被同年的重复口径顶掉了。
        peer = next(
            (
                other for other in rows
                if other is not row
                and text(other.get(AREA_FIELD)) == name
                and survey_year(other) == year
                and is_comparable(other)
                and caliber_signature(other) == signature
            ),
            None,
        )
        if peer is not None:
            details.append(
                f"记录 {rid}（{year}）与记录 {peer.get('id')} 同年度同口径，"
                "属于平行方案，需先人工裁定采用哪一条"
            )
            continue
        details.append(f"记录 {rid} 未进入可比短名单")
    return "；".join(details) or "圈选记录不在可比短名单内"
