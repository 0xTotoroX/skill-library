# chrome-tab-group-cleanup

中文 | [English](README.en.md)

`chrome-tab-group-cleanup` 是一个本地优先的 agent skill，用来从 Chrome Profile 盘点并清理已保存的标签页分组。

它解决的不是“手动点几下 UI”，而是把 Chrome 书签栏上一排五颜六色的 saved tab group chip 转成可审计、可备份、可重复执行的本地整理流程。给 agent 一个 Chrome Profile，`chrome-tab-group-cleanup` 会通过 LevelDB API 读取当前有效记录，导出清单，生成清理计划，并在显式授权后取消固定、合并同名分组、删除分组、清理孤儿 tab entity。

```text
Chrome saved tab groups
        -> chrome-tab-group-cleanup
        -> inventory / plan / unpin / merge / delete / verify
```

[安装](#安装) · [使用](#使用) · [核心行为](#核心行为) · [输出预览](#输出预览) · [开发](#开发)

---

## 安装

用 open agent skills CLI 安装：

```bash
npx skills add Ghibli1024/chrome-tab-group-cleanup -g -a codex
```

常用变体：

```bash
# 安装前先看这个仓库会暴露哪些 skill
npx skills add Ghibli1024/chrome-tab-group-cleanup --list

# 安装到所有检测到的兼容 agent
npx skills add Ghibli1024/chrome-tab-group-cleanup --all
```

安装后重启 Codex 或目标 agent，让新的 `chrome-tab-group-cleanup` skill 被重新发现。

## 使用

直接说自然语言：

```text
用 chrome-tab-group-cleanup 盘点我的 Chrome 标签页分组。
用 chrome-tab-group-cleanup 生成一份保留、取消固定、需确认删除清单。
用 chrome-tab-group-cleanup 把重复名称的分组合并。
用 chrome-tab-group-cleanup 取消所有 saved tab group 固定。
用 chrome-tab-group-cleanup 按 GUID 删除这些分组。
用 chrome-tab-group-cleanup 验证当前是否还有固定分组、重复标题或孤儿引用。
```

根目录 [SKILL.md](SKILL.md) 是 agent 入口。Chrome 存储细节和字段说明放在 [references/chrome-saved-tab-groups.md](references/chrome-saved-tab-groups.md)，只有需要解释 LevelDB / Preferences 边界时再读。

也可以直接运行脚本：

```bash
skill="/path/to/chrome-tab-group-cleanup"
profile="$HOME/Library/Application Support/Google/Chrome/Default"
out="/tmp/chrome-tab-groups"

python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" inventory --out "$out"
python3 "$skill/scripts/chrome_tab_groups.py" plan --inventory "$out/chrome-saved-tab-groups.csv" --out "$out"
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

真正写入前必须退出 Chrome：

```bash
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" unpin-all --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" merge-duplicate-titles --out "$out" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" delete-groups --guids "$out/delete-group-guids.txt" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" clean-orphans --out "$out" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

## 核心行为

| 动作 | 输入 | 主要输出 | 最适合 |
|---|---|---|---|
| `inventory` | Chrome Profile | 分组 CSV、tab CSV、Markdown 清单 | 看清完整状态 |
| `plan` | `chrome-saved-tab-groups.csv` | 保留、取消固定、需确认删除计划 | 人工确认整理策略 |
| `unpin-all` | Chrome Profile | 移除所有 `pinned_position` | 清空书签栏彩色 chip |
| `merge-duplicate-titles` | Chrome Profile | 同名分组合并计划和写入结果 | 压缩重复分组 |
| `delete-groups` | GUID 文件 | 删除 group 和其 tab entity | 精确删除 |
| `clean-orphans` | Chrome Profile | 删除孤儿 tab entity | 合并/删除后收尾 |
| `verify` | Chrome Profile | JSON 验收摘要 | 最终证明 |

## 输出预览

一次只读盘点会生成：

```text
<out>/
├── chrome-saved-tab-groups.csv
├── chrome-saved-tab-group-tabs.csv
├── chrome-saved-tab-groups.md
├── chrome-tab-group-cleanup-plan.csv
└── chrome-tab-group-cleanup-plan.md
```

一次验收摘要大致长这样：

```json
{
  "groups": 85,
  "tabs": 1426,
  "duplicate_non_empty_titles": 0,
  "orphan_tab_refs": 0,
  "pinned_groups": 0,
  "auto_pin_new_tab_groups": false
}
```

## 核心规则

### 当前 LevelDB 视图才是真相

不要直接扫 `.ldb` 字符串。Chrome LevelDB 文件会保留历史旧记录，直接字符串搜索容易把已删除或旧版本数据当成当前状态。

`chrome-tab-group-cleanup` 的 C++ helper 通过 LevelDB API 打开当前有效 key/value，再交给 Python CLI 解析和规划。

### 删除只认 GUID

标题只用于生成计划和辅助审查。真正写入时，删除必须基于 GUID 文件，避免因为同名或相似标题误删。

### 默认不固定任何分组

默认整理策略是所有 saved tab group 都不固定。用户需要固定时，再通过 Chrome UI 手动固定。

### 写入前必须退出 Chrome

Chrome 持有 Sync Data LevelDB 锁时，脚本会拒绝写入。不要强删 `LOCK` 文件。

## 隐私与安全

`chrome-tab-group-cleanup` 是本地优先工具。

- Chrome Profile、URL、tab 标题、浏览记录都可能包含隐私信息。
- 不要把导出的 CSV、Markdown 清单、备份目录或个人 Profile 路径提交到公开仓库。
- 每次写入都会在 Profile 内创建 `CodexTabGroupSkillBackup-*` 备份目录。
- 这个工具不读取 Chrome 密码、cookie 或会话凭据。
- 普通 Chrome `Bookmarks` 不是 saved tab group 的真实数据库。

## 仓库结构

```text
chrome-tab-group-cleanup/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   └── chrome-saved-tab-groups.md
└── scripts/
    ├── chrome_tab_groups.py
    └── leveldb_saved_tab_groups.cc
```

关键文件：

| 路径 | 用途 |
|---|---|
| `SKILL.md` | agent 入口和工作流 |
| `references/chrome-saved-tab-groups.md` | Chrome Preferences、LevelDB 和 protobuf 字段说明 |
| `scripts/chrome_tab_groups.py` | CLI 门面，负责编译 helper、导出、计划、备份和写入 |
| `scripts/leveldb_saved_tab_groups.cc` | LevelDB 读写 helper |
| `agents/openai.yaml` | Codex UI 元数据 |

## 开发

依赖：

- macOS Chrome Profile 数据
- Python 3
- C++ 编译器
- Homebrew LevelDB 和 Snappy，通常位于 `/opt/homebrew`

验证：

```bash
python3 -m py_compile scripts/chrome_tab_groups.py
c++ -std=c++17 -O2 -I/opt/homebrew/include scripts/leveldb_saved_tab_groups.cc \
  -o /tmp/leveldb_saved_tab_groups_check \
  -L/opt/homebrew/lib -lleveldb -lsnappy
```

验证 skill 发现面：

```bash
npx skills add . --list
```

预期结果：只看到一个名为 `chrome-tab-group-cleanup` 的 skill。

## 当前限制

- 目前只面向 macOS 本地 Chrome Profile。
- 写入时要求 Chrome 完全退出。
- protobuf 解析只覆盖 saved tab group 清理所需字段，未知字段会原样保留。
- 不提供跨设备同步冲突解决；它只修改当前 Profile 的本地 Sync Data 状态。
