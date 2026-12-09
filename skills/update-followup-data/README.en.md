# update-followup-data

The JSON examples use synthetic numbers to demonstrate the input format.

[中文](README.md) | English

`update-followup-data` is an agent skill for maintaining longitudinal lab follow-up workbooks: it appends new CBC, biochemistry, or tumor-marker results into an existing Excel timeline while preserving formulas, styles, trend sheets, and backups.

## Features

- Append one new follow-up column to an existing workbook
- Support CBC, blood biochemistry, and tumor-marker row mappings
- Auto-calculate CBC ratios: `NLR`, `PLR`, and `MLR`
- Preserve style, formulas, conditional formatting, and date formatting
- Synchronize linked trend sheets and charts
- Remove Excel external-link prompts where possible
- Keep grouped backups under `data/备份/`
- Optionally generate case-aware synthesis with facts separated from inferences

## Install

```bash
npx skills add Ghibli1024/update-followup-data -g -a codex
```

For local development, inspect the exposed skill first:

```bash
npx skills add . --list
```

Expected result: one skill named `update-followup-data`.

## Quick Start

### 1. Prepare local workbooks

Create `data/` and place the workbooks you want to maintain:

```text
update-followup-data/
└── data/
    ├── 血常规.xlsx
    ├── 血生化.xlsx
    ├── 肿瘤指标.xlsx
    └── 备份/
```

The default workbook is `data/血常规.xlsx`. Pass `--workbook` when using another path.

### 2. Prepare a lab-value JSON file

Use row numbers or item names as keys:

```json
{
  "3": 2.1,
  "中性粒细胞绝对值": 1.1,
  "10": 0.9,
  "14": 3.52,
  "15": 130
}
```

Example payloads:

- `examples/values-cbc.json`
- `examples/values-biochem.json`
- `examples/values-tumor-markers.json`

### 3. Append a new follow-up column

```zsh
uv run --with openpyxl python scripts/update_followup_xlsx.py \
  --workbook data/血常规.xlsx \
  --date-label 2026-04-02 \
  --values-file examples/values-cbc.json
```

### 4. Run grouped backup

```zsh
uv run --with openpyxl python scripts/backup_followup_files.py
```

## Agent Usage

Ask naturally:

```text
Use update-followup-data to append this CBC result into data/血常规.xlsx.
Use update-followup-data to update biochemistry data only, without analysis.
Use update-followup-data to update tumor markers and synthesize with local case context.
```

The skill asks first:

```text
这次是否提供病例材料用于综合分析？可选：提供新病例 / 沿用已有病例上下文 / 仅更新数据不分析
```

If the user chooses `沿用已有病例上下文`, the skill can use a user-specified local case file; when none is provided, it attempts `references/patient-context.local.md`.

## CLI Options

Common options:

| Option | Description |
|---|---|
| `--workbook` | Target workbook path. Defaults to `data/血常规.xlsx` |
| `--source-sheet` | Source worksheet name. Defaults to the first sheet |
| `--date-label` | New column date. Supports `YYYY-MM-DD`, `MM-DD`, or an Excel serial date |
| `--cycle-label` | Optional cycle label written to row 1 |
| `--values-file` | Lab-value JSON file |
| `--values-json` | Inline JSON string |
| `--derived-mode` | `auto` / `on` / `off` for `NLR/PLR/MLR` calculation |
| `--sync-biochem-charts` | `auto` / `on` / `off` for trend chart synchronization |

## Local Data Convention

- `data/` stores real workbooks and backups; it is gitignored by default.
- `references/patient-context.local.md` stores local case context; it is gitignored by default.
- `examples/` contains example JSON payloads only.
- `references/row-mapping*.md` describes workbook row mappings only.

## Skill Layout

```text
update-followup-data/
├── SKILL.md
├── README.md
├── README.en.md
├── pyproject.toml
├── scripts/
│   ├── update_followup_xlsx.py
│   └── backup_followup_files.py
├── references/
│   ├── case-analysis-input.md
│   ├── patient-context.example.md
│   ├── row-mapping.md
│   ├── row-mapping-血生化.md
│   └── row-mapping-肿瘤指标.md
├── examples/
│   ├── values-cbc.json
│   ├── values-biochem.json
│   └── values-tumor-markers.json
└── tests/
```

## Verify

```zsh
python3 - <<'PY'
from pathlib import Path
for path in ["scripts/update_followup_xlsx.py", "scripts/backup_followup_files.py"]:
    compile(Path(path).read_text(encoding="utf-8"), path, "exec")
print("syntax ok")
PY

npx skills add . --list
```
