# update-followup-data

中文 | [English](README.en.md)

`update-followup-data` 是一个用于维护纵向化验随访表的 agent skill：把新的血常规、血生化或肿瘤标志物结果追加到现有 Excel 时间轴，并同步公式、样式、趋势页和备份。

## 功能

- 向现有随访工作簿追加一列新化验数据
- 支持血常规、血生化、肿瘤标志物三类行映射
- 自动计算血常规衍生指标：`NLR`、`PLR`、`MLR`
- 继承新列样式、公式、条件格式和日期格式
- 同步依赖主数据页的趋势页和图表
- 清理 Excel 外部链接提示，减少打开文件时的干扰
- 将备份统一写入 `data/备份/`
- 可选生成病例上下文分析，并保持 `事实` 与 `推断` 分离

## 安装

```bash
npx skills add Ghibli1024/update-followup-data -g -a codex
```

本地开发时可以先检查 skill 暴露面：

```bash
npx skills add . --list
```

预期只看到一个 skill：`update-followup-data`。

## 快速开始

### 1. 准备本地工作簿

在项目下创建 `data/`，把需要维护的工作簿放进去：

```text
update-followup-data/
└── data/
    ├── 血常规.xlsx
    ├── 血生化.xlsx
    ├── 肿瘤指标.xlsx
    └── 备份/
```

默认工作簿是 `data/血常规.xlsx`。如果文件在别处，运行时传入 `--workbook`。

### 2. 准备化验值 JSON

可以用行号或项目名称作为 key：

```json
{
  "3": 2.1,
  "中性粒细胞绝对值": 1.1,
  "10": 0.9,
  "14": 3.52,
  "15": 130
}
```

仓库内提供了示例：

- `examples/values-cbc.json`
- `examples/values-biochem.json`
- `examples/values-tumor-markers.json`

### 3. 追加一列新随访数据

```zsh
uv run --with openpyxl python scripts/update_followup_xlsx.py \
  --workbook data/血常规.xlsx \
  --date-label 2026-04-02 \
  --values-file examples/values-cbc.json
```

### 4. 统一备份

```zsh
uv run --with openpyxl python scripts/backup_followup_files.py
```

## Agent 用法

直接对 agent 说：

```text
用 update-followup-data 把这次血常规结果追加到 data/血常规.xlsx。
用 update-followup-data 更新血生化，只更新数据不分析。
用 update-followup-data 更新肿瘤指标，并结合本地病例上下文做分析。
```

skill 每次都会先确认：

```text
这次是否提供病例材料用于综合分析？可选：提供新病例 / 沿用已有病例上下文 / 仅更新数据不分析
```

如果选择 `沿用已有病例上下文`，可使用用户显式指定的本地病例文件；未指定时会尝试读取 `references/patient-context.local.md`。

## 命令参数

常用参数：

| 参数 | 说明 |
|---|---|
| `--workbook` | 目标工作簿路径，默认 `data/血常规.xlsx` |
| `--source-sheet` | 工作表名称，默认第一个 sheet |
| `--date-label` | 新增列日期，支持 `YYYY-MM-DD`、`MM-DD` 或 Excel 数字日期 |
| `--cycle-label` | 可选周期标签，写入第 1 行 |
| `--values-file` | 化验值 JSON 文件 |
| `--values-json` | 内联 JSON 字符串 |
| `--derived-mode` | `auto` / `on` / `off`，控制 `NLR/PLR/MLR` 计算 |
| `--sync-biochem-charts` | `auto` / `on` / `off`，控制趋势图同步 |

## 本地数据约定

- `data/` 用来放真实工作簿和备份，默认不进入 git。
- `references/patient-context.local.md` 用来放本地病例上下文，默认不进入 git。
- `examples/` 内的 JSON 使用模拟数字，仅供验证输入格式。
- `references/row-mapping*.md` 只描述工作簿行映射。

## Skill 结构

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

## 验证

```zsh
python3 - <<'PY'
from pathlib import Path
for path in ["scripts/update_followup_xlsx.py", "scripts/backup_followup_files.py"]:
    compile(Path(path).read_text(encoding="utf-8"), path, "exec")
print("syntax ok")
PY

npx skills add . --list
```
