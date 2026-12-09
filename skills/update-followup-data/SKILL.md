---
name: update-followup-data
description: "Use when the user says '更新随访数据' or requests new follow-up lab entries that should be appended to an existing workbook timeline, with optional case-aware synthesis."
---

# Update Followup Data

## Goal

Maintain longitudinal lab follow-up data in a single worksheet: append one new column each time on the first tab so opening the file always shows the latest timeline.

## Default Workbook

- `data/血常规.xlsx`
- Allow override only when the user explicitly provides a different file path.

## Workflow

1. Ask the case-confirmation question before any workbook work starts:

   `这次是否提供病例材料用于综合分析？可选：提供新病例 / 沿用已有病例上下文 / 仅更新数据不分析`

   - Even if the current turn already includes a case file path or case narrative, still ask this question and let the user confirm one of the three modes.
   - If the user chooses `提供新病例`, read the newly provided material first.
   - If the user chooses `沿用已有病例上下文`, read any user-specified case file if provided; otherwise fall back to `references/patient-context.local.md` if it exists.
   - If the user chooses `仅更新数据不分析`, skip the analysis branch entirely and only do update + backup + validation.

2. Read the latest report and extract values into a JSON payload.
3. Use the correct row mapping reference for the target workbook.
4. Run update:

```zsh
uv run --with openpyxl python scripts/update_followup_xlsx.py \
  --workbook data/血常规.xlsx \
  --date-label 2026-04-02 \
  --values-file examples/values-cbc.json
```

5. Run grouped backup (always):

```zsh
uv run --with openpyxl python scripts/backup_followup_files.py
```

6. Validate after write:
- First tab remains the working/latest timeline sheet; existing auxiliary trend/chart sheets may remain.
- New column has the right date header.
- Key rows from the report match the worksheet values.
- CBC scenes auto-calculate `NLR/PLR/MLR`; other workbook types do not.
- Formula rows propagate from the previous column unless explicitly overwritten.
- Conditional formatting such as high/low arrows is extended to the new column when it applies to the previous column.
- Linked auxiliary timeline/chart sheets stay aligned with the latest appended column.
- Trend chart titles and date x-axis ranges stay bound to the latest data.
- Backup output goes to `data/备份/` with same-name overwrite behavior.

7. If the user enabled analysis, output a case-aware synthesis:
- Use context priority from `references/case-analysis-input.md`:
  - current-turn case material
  - user-specified local case file
  - `references/patient-context.local.md` if it exists
- Keep `事实` and `推断` separate.
- Provide:
  - `事实`
  - `推断`
  - `需要警惕的风险`
  - `下次复查重点`
- For 血生化 or 肿瘤指标 updates, connect latest lab trends with imaging and treatment benefit/risk.
- For CBC-only updates, focus on marrow suppression, infection risk, anemia/reticulocyte trends, and treatment tolerance.
- If the user explicitly asks for the latest research, guidelines, or current evidence, verify against current primary sources before answering.

## Script Behavior

- Source worksheet: default is the first sheet, or `--source-sheet` when specified.
- Default mode is `inplace`: append directly on the current sheet without creating new tabs.
- Optional `--mode copy` keeps legacy behavior: copy a source sheet and append into the copy.
- Appends one new column after the last date column in row 2.
- Copies style, column width, formulas, and applicable conditional formatting rules into the new column.
- Writes input values to mapped rows.
- Auto-calculates CBC ratios:
  - `NLR = row9 / row10`
  - `PLR = row21 / row10`
  - `MLR = row11 / row10`
- Date label input supports `YYYY-MM-DD`, `MM-DD`, or numeric Excel serial.
- Trend chart sync mode:
  - default `--sync-biochem-charts auto`: enable on blood biochemistry and tumor-marker workbooks.
  - `--sync-biochem-charts on`: always sync chart series and date x-axis.
  - `--sync-biochem-charts off`: never sync chart series.
- External links cleanup: removes workbook external links on save to avoid Excel unsafe-link prompts.

## Input Format

Use a JSON object with row numbers or item names as keys.

```json
{
  "3": 2.1,
  "中性粒细胞绝对值": 1.1,
  "10": 0.9,
  "14": 3.52,
  "15": 130
}
```

Array input is also supported in row order `3..31`.

## Guardrails

- Always ask the case-confirmation question first on every invocation.
- Keep single-sheet workflow as the default.
- Do not create additional working tabs unless the user explicitly asks for `--mode copy`.
- Existing auxiliary trend/chart tabs are allowed, but they must stay in sync with the latest appended column.
- Do not assume saved baseline context is sufficient unless the user explicitly chooses `沿用已有病例上下文`.
- Never commit real patient workbooks, screenshots, or private baseline context into git.

## Iteration Rule

- If the user manually adjusts workbook layout, row mapping, formulas, or validation rules, sync this skill immediately:
  - update `references/case-analysis-input.md` if case-confirmation modes or source priority changes;
  - update the matching `references/row-mapping*.md`;
  - update `scripts/update_followup_xlsx.py`;
  - update `scripts/backup_followup_files.py` if backup policy changes;
  - rerun validation and one dry-run test.

## Files

- Script: `scripts/update_followup_xlsx.py`
- Script (grouped backup): `scripts/backup_followup_files.py`
- Mapping reference (血常规): `references/row-mapping.md`
- Mapping reference (血生化): `references/row-mapping-血生化.md`
- Mapping reference (肿瘤指标): `references/row-mapping-肿瘤指标.md`
- Case input reference: `references/case-analysis-input.md`
- Example patient context: `references/patient-context.example.md`
