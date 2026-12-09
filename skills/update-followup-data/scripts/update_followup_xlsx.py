#!/usr/bin/env python3
"""
Append one new follow-up data column to the working sheet (single-sheet workflow by default).

Usage example:
  uv run --with openpyxl python scripts/update_followup_xlsx.py \
    --workbook data/血常规.xlsx \
    --source-sheet "初始" \
    --date-label "03-03" \
    --values-file examples/values-cbc.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
from copy import copy
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.chart.data_source import AxDataSource, NumRef
from openpyxl.chart.label import DataLabelList
from openpyxl.formula.translate import Translator
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.utils.datetime import from_excel, to_excel


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKBOOK = REPO_ROOT / "data" / "血常规.xlsx"

DERIVED_ROWS = {
    33: (9, 10),   # NLR = 中性粒细胞绝对值 / 淋巴细胞绝对值
    34: (21, 10),  # PLR = 血小板 / 淋巴细胞绝对值
    35: (11, 10),  # MLR = 单核细胞绝对值 / 淋巴细胞绝对值
}


def normalize_name(text: str) -> str:
    value = text.strip()
    value = value.replace("（", "(").replace("）", ")")
    value = re.sub(r"\([^)]*\)", "", value)
    value = value.replace(" ", "")
    return value.lower()


def to_scalar(value: Any) -> Any:
    if isinstance(value, (int, float)) or value is None:
        return value
    if isinstance(value, str):
        raw = value.strip()
        if raw == "":
            return None
        try:
            if "." in raw:
                return float(raw)
            return int(raw)
        except ValueError:
            return raw
    return value


def build_row_lookup(ws) -> dict[str, int]:
    lookup: dict[str, int] = {}
    for row in range(3, ws.max_row + 1):
        label = ws.cell(row, 1).value
        if not isinstance(label, str):
            continue
        label = label.strip()
        if not label:
            continue
        lookup[normalize_name(label)] = row
        plain = re.sub(r"[（(].*[）)]", "", label).strip()
        lookup[normalize_name(plain)] = row
    return lookup


def resolve_row(key: Any, lookup: dict[str, int]) -> int:
    if isinstance(key, int):
        return key
    key_str = str(key).strip()
    if key_str.isdigit():
        return int(key_str)
    normalized = normalize_name(key_str)
    if normalized in lookup:
        return lookup[normalized]
    raise ValueError(f"Cannot map key '{key}' to a worksheet row.")


def parse_values_payload(payload: Any, lookup: dict[str, int]) -> dict[int, Any]:
    rows: dict[int, Any] = {}

    if isinstance(payload, list):
        row_index = 3
        for item in payload:
            rows[row_index] = to_scalar(item)
            row_index += 1
        return rows

    if not isinstance(payload, dict):
        raise ValueError("Values payload must be a JSON object or array.")

    for key, value in payload.items():
        row = resolve_row(key, lookup)
        rows[row] = to_scalar(value)
    return rows


def find_last_data_col(ws) -> int:
    last_col = 1
    max_scan = max(ws.max_column, 2) + 3
    for col in range(2, max_scan + 1):
        value = ws.cell(2, col).value
        if value not in (None, ""):
            last_col = col
    if last_col < 2:
        raise ValueError("Cannot find existing date columns in row 2.")
    return last_col


def chinese_numeral_to_int(value: str) -> int | None:
    digits = {
        "零": 0,
        "〇": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }
    if value in digits:
        return digits[value]
    if value == "十":
        return 10
    if "十" in value:
        left, right = value.split("十", 1)
        if left == "":
            tens = 1
        elif left in digits:
            tens = digits[left]
        else:
            return None
        if right == "":
            ones = 0
        elif right in digits:
            ones = digits[right]
        else:
            return None
        return tens * 10 + ones
    return None


def int_to_chinese_numeral(number: int) -> str:
    digits = {0: "零", 1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九"}
    if 0 <= number <= 9:
        return digits[number]
    if number == 10:
        return "十"
    if 11 <= number <= 19:
        return "十" + digits[number % 10]
    if 20 <= number <= 99:
        tens, ones = divmod(number, 10)
        if ones == 0:
            return digits[tens] + "十"
        return digits[tens] + "十" + digits[ones]
    return str(number)


def infer_next_cycle_label(prev_value: Any) -> str:
    prev = str(prev_value).strip() if prev_value is not None else ""
    match = re.search(r"第\s*(\d+)\s*周期", prev)
    if match:
        return f"第{int(match.group(1)) + 1}周期"
    match_cn = re.search(r"第\s*([零〇一二两三四五六七八九十]+)\s*周期", prev)
    if match_cn:
        number = chinese_numeral_to_int(match_cn.group(1))
        if number is not None:
            return f"第{int_to_chinese_numeral(number + 1)}周期"
    if prev:
        return f"{prev}-续"
    return "新增周期"


def detect_cbc_sheet(ws, workbook_path: Path) -> bool:
    title_cell = str(ws.cell(2, 1).value or "").strip()
    if "血常规" in title_cell:
        return True

    if "血常规" in workbook_path.stem:
        return True

    labels = []
    for row in (33, 34, 35):
        labels.append(normalize_name(str(ws.cell(row, 1).value or "")))
    return labels == ["nlr", "plr", "mlr"]


def detect_biochem_sheet(ws, workbook_path: Path) -> bool:
    title_cell = str(ws.cell(2, 1).value or "").strip()
    return ("血生化" in title_cell) or ("血生化" in workbook_path.stem)


def detect_tumor_marker_sheet(ws, workbook_path: Path) -> bool:
    title_cell = str(ws.cell(2, 1).value or "").strip()
    return ("肿瘤指标" in title_cell) or ("肿瘤指标" in workbook_path.stem)


def copy_existing_conditional_formats(source_ws, target_ws) -> None:
    for cf_obj, rules in list(source_ws.conditional_formatting._cf_rules.items()):
        sqref = str(cf_obj.sqref)
        for rule in rules:
            target_ws.conditional_formatting.add(sqref, copy(rule))


def extend_conditional_formats_for_new_col(source_ws, target_ws, src_col: int, dst_col: int) -> int:
    dst_letter = get_column_letter(dst_col)
    added = 0

    for cf_obj, rules in list(source_ws.conditional_formatting._cf_rules.items()):
        sqref = str(cf_obj.sqref)
        for token in sqref.split():
            try:
                min_col, min_row, max_col, max_row = range_boundaries(token.replace("$", ""))
            except ValueError:
                continue

            if not (min_col <= src_col <= max_col):
                continue
            if min_col <= dst_col <= max_col:
                continue

            if min_row == max_row:
                new_sqref = f"{dst_letter}{min_row}"
            else:
                new_sqref = f"{dst_letter}{min_row}:{dst_letter}{max_row}"
            for rule in rules:
                target_ws.conditional_formatting.add(new_sqref, copy(rule))
                added += 1
    return added


def propagate_formulas_from_previous_col(ws, src_col: int, dst_col: int, skip_rows: set[int]) -> int:
    src_letter = get_column_letter(src_col)
    dst_letter = get_column_letter(dst_col)
    copied = 0

    for row in range(1, ws.max_row + 1):
        if row in skip_rows:
            continue
        src_cell = ws.cell(row, src_col)
        src_value = src_cell.value
        if not (isinstance(src_value, str) and src_value.startswith("=")):
            continue
        try:
            translated = Translator(src_value, origin=f"{src_letter}{row}").translate_formula(
                f"{dst_letter}{row}"
            )
        except Exception:
            translated = src_value
        ws.cell(row, dst_col).value = translated
        copied += 1
    return copied


def sync_trend_charts(chart_ws, last_col: int) -> int:
    last_letter = get_column_letter(last_col)
    updated = 0
    pattern = re.compile(r"^(?:'([^']+)'|([^!]+))!\$([A-Z]+)\$(\d+):\$([A-Z]+)\$(\d+)$")

    charts = getattr(chart_ws, "_charts", [])
    for chart in charts:
        for series in chart.series:
            try:
                old_formula = series.val.numRef.f
            except Exception:
                continue
            if not isinstance(old_formula, str):
                continue
            match = pattern.match(old_formula.strip())
            if not match:
                continue
            sheet_name = match.group(1) or match.group(2) or chart_ws.title
            start_col = match.group(3)
            start_row = match.group(4)
            end_row = match.group(6)

            if start_row == end_row:
                new_formula = f"'{sheet_name}'!${start_col}${start_row}:${last_letter}${start_row}"
            else:
                new_formula = f"'{sheet_name}'!${start_col}${start_row}:${last_letter}${end_row}"
            series.val.numRef.f = new_formula

            cat_formula = None
            try:
                old_cat_formula = series.cat.numRef.f
            except Exception:
                old_cat_formula = None
            if isinstance(old_cat_formula, str):
                cat_match = pattern.match(old_cat_formula.strip())
                if cat_match:
                    cat_sheet_name = cat_match.group(1) or cat_match.group(2) or sheet_name
                    cat_start_col = cat_match.group(3)
                    cat_start_row = cat_match.group(4)
                    cat_end_row = cat_match.group(6)
                    cat_formula = (
                        f"'{cat_sheet_name}'!${cat_start_col}${cat_start_row}:${last_letter}${cat_end_row}"
                    )
            if cat_formula is None:
                cat_formula = f"'{sheet_name}'!${start_col}$2:${last_letter}$2"
            series.cat = AxDataSource(numRef=NumRef(f=cat_formula))

            if series.title and series.title.strRef:
                series.title.strRef.f = f"'{sheet_name}'!$A${start_row}"

            try:
                label = chart_ws.parent[sheet_name].cell(int(start_row), 1).value
                if label not in (None, ""):
                    chart.title = str(label)
            except Exception:
                pass

            # Keep each point visible and show value labels, without forcing marker size.
            try:
                series.marker.symbol = "circle"
            except Exception:
                pass
            try:
                labels = series.dLbls if series.dLbls is not None else DataLabelList()
                labels.showVal = True
                labels.showCatName = False
                labels.showSerName = False
                labels.showLegendKey = False
                labels.showPercent = False
                labels.showBubbleSize = False
                series.dLbls = labels
            except Exception:
                pass

            updated += 1

        # Force category axis to text mode: one label per actual date cell.
        try:
            chart.x_axis.auto = False
            chart.x_axis.noMultiLvlLbl = True
            chart.x_axis.tickLblSkip = 1
            chart.x_axis.tickMarkSkip = 1
            chart.x_axis.number_format = "yyyy-mm-dd"
            if getattr(chart.x_axis, "numFmt", None) is not None:
                chart.x_axis.numFmt.formatCode = "yyyy-mm-dd"
                chart.x_axis.numFmt.sourceLinked = False
        except Exception:
            pass
    return updated


def sheet_has_linked_timeline(ws, src_col: int, source_sheet_name: str) -> bool:
    source_name_variants = {
        f"{source_sheet_name}!",
        f"'{source_sheet_name}'!",
    }
    if ws.max_column < src_col:
        return False
    for row in range(1, ws.max_row + 1):
        value = ws.cell(row, src_col).value
        if not (isinstance(value, str) and value.startswith("=")):
            continue
        if any(name in value for name in source_name_variants):
            return True
    return False


def extend_linked_sheet(ws, src_col: int, dst_col: int) -> tuple[int, int]:
    if ws.max_column < src_col:
        return 0, 0

    src_letter = get_column_letter(src_col)
    dst_letter = get_column_letter(dst_col)

    for row in range(1, ws.max_row + 1):
        ws.cell(row, dst_col)._style = copy(ws.cell(row, src_col)._style)
        src_value = ws.cell(row, src_col).value
        if isinstance(src_value, str) and src_value.startswith("="):
            try:
                translated = Translator(src_value, origin=f"{src_letter}{row}").translate_formula(
                    f"{dst_letter}{row}"
                )
            except Exception:
                translated = src_value
            ws.cell(row, dst_col).value = translated
        else:
            ws.cell(row, dst_col).value = src_value

    if ws.column_dimensions[src_letter].width is not None:
        ws.column_dimensions[dst_letter].width = ws.column_dimensions[src_letter].width

    cf_added = extend_conditional_formats_for_new_col(ws, ws, src_col, dst_col)
    return ws.max_row, cf_added


def clear_chart_caches(chart_ws) -> int:
    """Clear chart caches so Excel recalculates from latest references on open."""
    cleared = 0
    for chart in getattr(chart_ws, "_charts", []):
        for series in chart.series:
            try:
                if series.val and series.val.numRef and series.val.numRef.numCache is not None:
                    series.val.numRef.numCache = None
                    cleared += 1
            except Exception:
                pass
            try:
                if series.cat and series.cat.numRef and series.cat.numRef.numCache is not None:
                    series.cat.numRef.numCache = None
                    cleared += 1
            except Exception:
                pass
            try:
                if series.title and series.title.strRef and series.title.strRef.strCache is not None:
                    series.title.strRef.strCache = None
                    cleared += 1
            except Exception:
                pass
    return cleared


def to_number(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def load_payload(values_file: Path | None, values_json: str | None) -> Any:
    if values_file is None and values_json is None:
        return {}

    payload: Any = {}
    if values_file is not None:
        payload = json.loads(values_file.read_text(encoding="utf-8"))
    if values_json is not None:
        payload = json.loads(values_json)
    return payload


def parse_ymd_date(value: str) -> datetime.date | None:
    patterns = [
        r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$",
        r"^(\d{4})年(\d{1,2})月(\d{1,2})日?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, value)
        if not match:
            continue
        year, month, day = map(int, match.groups())
        return datetime.date(year, month, day)
    return None


def parse_md_date(value: str, default_year: int) -> datetime.date | None:
    patterns = [
        r"^(\d{1,2})[-/](\d{1,2})$",
        r"^(\d{1,2})月(\d{1,2})日?$",
    ]
    for pattern in patterns:
        match = re.match(pattern, value)
        if not match:
            continue
        month, day = map(int, match.groups())
        return datetime.date(default_year, month, day)
    return None


def coerce_date_label(raw_label: str, previous_value: Any) -> Any:
    parsed_scalar = to_scalar(raw_label)
    if isinstance(parsed_scalar, (int, float)):
        return parsed_scalar

    label = str(raw_label).strip()
    if label == "":
        return label

    parsed_full = parse_ymd_date(label)
    if parsed_full:
        if isinstance(previous_value, (int, float)):
            return int(to_excel(datetime.datetime.combine(parsed_full, datetime.time.min)))
        return parsed_full

    if isinstance(previous_value, (int, float)):
        try:
            prev_year = from_excel(previous_value).year
        except Exception:
            prev_year = datetime.date.today().year
        parsed_md = parse_md_date(label, prev_year)
        if parsed_md:
            return int(to_excel(datetime.datetime.combine(parsed_md, datetime.time.min)))

    return label


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Append one follow-up data column (in-place by default).",
    )
    parser.add_argument("--workbook", default=str(DEFAULT_WORKBOOK), help="Path to the workbook.")
    parser.add_argument(
        "--source-sheet",
        default="",
        help="Working sheet name; defaults to the first sheet (index 0).",
    )
    parser.add_argument(
        "--mode",
        choices=["inplace", "copy"],
        default="inplace",
        help="inplace: append to current sheet; copy: copy sheet then append.",
    )
    parser.add_argument("--new-sheet", default="", help="Required only when --mode copy.")
    parser.add_argument("--date-label", required=True, help="Date label for row 2, e.g. 03-03.")
    parser.add_argument("--cycle-label", default="", help="Cycle label for row 1, e.g. 第七周期.")
    parser.add_argument("--values-file", default="", help="JSON file path for row values.")
    parser.add_argument("--values-json", default="", help="Inline JSON string for row values.")
    parser.add_argument(
        "--derived-mode",
        choices=["auto", "on", "off"],
        default="auto",
        help="Derived metric calculation mode for NLR/PLR/MLR.",
    )
    parser.add_argument(
        "--sync-biochem-charts",
        choices=["auto", "on", "off"],
        default="auto",
        help="Whether to sync trend charts (biochemistry/tumor markers) to latest sheet and date x-axis.",
    )
    parser.add_argument(
        "--replace-target",
        action="store_true",
        help="Replace target sheet if it already exists.",
    )
    args = parser.parse_args()

    workbook_path = Path(args.workbook).expanduser()
    if not workbook_path.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook_path}")

    wb = load_workbook(workbook_path)
    external_links_removed = len(getattr(wb, "_external_links", []))
    if external_links_removed:
        wb._external_links = []

    source_ws = wb[args.source_sheet] if args.source_sheet else wb.worksheets[0]
    target_ws = source_ws
    target_name = source_ws.title

    if args.mode == "copy":
        target_name = args.new_sheet.strip()
        if not target_name:
            raise ValueError("--new-sheet is required when --mode copy.")
        if target_name in wb.sheetnames:
            if args.replace_target:
                del wb[target_name]
            else:
                raise ValueError(
                    f"Target sheet '{target_name}' already exists. Use --replace-target to overwrite it."
                )
        target_ws = wb.copy_worksheet(source_ws)
        target_ws.title = target_name
        # copy_worksheet does not preserve conditional formatting.
        copy_existing_conditional_formats(source_ws, target_ws)

    last_col = find_last_data_col(target_ws)
    new_col = last_col + 1
    last_letter = get_column_letter(last_col)
    new_letter = get_column_letter(new_col)

    for row in range(1, target_ws.max_row + 1):
        target_ws.cell(row, new_col)._style = copy(target_ws.cell(row, last_col)._style)

    if target_ws.column_dimensions[last_letter].width is not None:
        target_ws.column_dimensions[new_letter].width = target_ws.column_dimensions[last_letter].width

    cycle_label = args.cycle_label.strip() or infer_next_cycle_label(target_ws.cell(1, last_col).value)
    target_ws.cell(1, new_col).value = cycle_label
    target_ws.cell(2, new_col).value = coerce_date_label(args.date_label, target_ws.cell(2, last_col).value)

    values_file = Path(args.values_file).expanduser() if args.values_file else None
    payload = load_payload(values_file, args.values_json or None)
    lookup = build_row_lookup(target_ws)
    row_values = parse_values_payload(payload, lookup)

    written_rows = []
    for row, value in row_values.items():
        target_ws.cell(row, new_col).value = value
        written_rows.append(row)

    if args.derived_mode == "on":
        should_derive = True
    elif args.derived_mode == "off":
        should_derive = False
    else:
        should_derive = detect_cbc_sheet(target_ws, workbook_path)

    derived_written = 0
    derived_rows_written: set[int] = set()
    if should_derive:
        for result_row, (numerator_row, denominator_row) in DERIVED_ROWS.items():
            numerator = to_number(target_ws.cell(numerator_row, new_col).value)
            denominator = to_number(target_ws.cell(denominator_row, new_col).value)
            if numerator is None or denominator in (None, 0):
                continue
            target_ws.cell(result_row, new_col).value = numerator / denominator
            derived_written += 1
            derived_rows_written.add(result_row)

    formula_copied = propagate_formulas_from_previous_col(
        target_ws,
        last_col,
        new_col,
        skip_rows=set(written_rows).union(derived_rows_written),
    )

    if args.sync_biochem_charts == "on":
        should_sync_charts = True
    elif args.sync_biochem_charts == "off":
        should_sync_charts = False
    else:
        should_sync_charts = detect_biochem_sheet(target_ws, workbook_path) or detect_tumor_marker_sheet(
            target_ws, workbook_path
        )

    linked_sheets_extended = 0
    linked_sheet_rows_copied = 0
    linked_sheet_cf_added = 0
    for ws in wb.worksheets:
        if ws.title == target_ws.title:
            continue
        if not sheet_has_linked_timeline(ws, last_col, target_ws.title):
            continue
        linked_sheets_extended += 1
        rows_copied, cf_added = extend_linked_sheet(ws, last_col, new_col)
        linked_sheet_rows_copied += rows_copied
        linked_sheet_cf_added += cf_added

    chart_synced = 0
    chart_cache_cleared = 0
    if should_sync_charts:
        for ws in wb.worksheets:
            if not getattr(ws, "_charts", []):
                continue
            chart_synced += sync_trend_charts(ws, new_col)
            chart_cache_cleared += clear_chart_caches(ws)

    cf_source = source_ws if args.mode == "copy" else target_ws
    cf_added = extend_conditional_formats_for_new_col(cf_source, target_ws, last_col, new_col)

    wb.save(workbook_path)

    print(f"Saved workbook: {workbook_path}")
    print(f"Mode: {args.mode}")
    print(f"Source sheet: {source_ws.title}")
    print(f"Target sheet: {target_name}")
    print(f"Appended column: {new_letter} (after {last_letter})")
    print(f"Cycle label/date: {cycle_label} / {args.date_label}")
    print(f"Data rows written: {len(written_rows)}")
    print(f"Derived mode: {args.derived_mode} -> {'enabled' if should_derive else 'disabled'}")
    print(f"Derived cells written: {derived_written}")
    print(f"Formula cells propagated: {formula_copied}")
    print(f"Linked timeline sheets extended: {linked_sheets_extended}")
    print(f"Linked sheet rows copied: {linked_sheet_rows_copied}")
    print(f"Linked sheet conditional formatting rules added: {linked_sheet_cf_added}")
    print(
        f"Trend chart sync: {args.sync_biochem_charts} -> "
        f"{'enabled' if should_sync_charts else 'disabled'}"
    )
    print(f"Trend chart series updated: {chart_synced}")
    print(f"Trend chart cache entries cleared: {chart_cache_cleared}")
    print(f"External links removed: {external_links_removed}")
    print(f"Conditional formatting rules added for {new_letter}: {cf_added}")


if __name__ == "__main__":
    main()
