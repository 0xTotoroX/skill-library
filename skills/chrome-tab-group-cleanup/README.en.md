# chrome-tab-group-cleanup

[中文](README.md) | English

`chrome-tab-group-cleanup` is a local-first agent skill for inspecting and cleaning Chrome saved tab groups from a local Chrome profile.

It is not for clicking through Chrome's UI one group at a time. It turns the colorful saved tab group chips on the bookmark bar into an auditable, backed-up, repeatable local cleanup workflow. Give the agent a Chrome profile; `chrome-tab-group-cleanup` reads the current LevelDB state through the LevelDB API, exports inventories, builds cleanup plans, and can unpin, merge duplicate names, delete groups, clean orphan tab entities, and verify the result after explicit approval.

```text
Chrome saved tab groups
        -> chrome-tab-group-cleanup
        -> inventory / plan / unpin / merge / delete / verify
```

[Install](#install) · [Use it](#use-it) · [Core behavior](#core-behavior) · [Output preview](#output-preview) · [Develop](#develop)

---

## Install

Install the skill with the open agent skills CLI:

```bash
npx skills add Ghibli1024/chrome-tab-group-cleanup -g -a codex
```

Useful variants:

```bash
# List what the repository exposes before installing
npx skills add Ghibli1024/chrome-tab-group-cleanup --list

# Install for every detected compatible agent
npx skills add Ghibli1024/chrome-tab-group-cleanup --all
```

Restart Codex or your target agent after installation so the new `chrome-tab-group-cleanup` skill is discovered.

## Use It

Ask naturally:

```text
Use chrome-tab-group-cleanup to inventory my Chrome tab groups.
Use chrome-tab-group-cleanup to generate keep, unpin, and confirm-delete lists.
Use chrome-tab-group-cleanup to merge groups with duplicate names.
Use chrome-tab-group-cleanup to unpin all saved tab groups.
Use chrome-tab-group-cleanup to delete these groups by GUID.
Use chrome-tab-group-cleanup to verify there are no pinned groups, duplicate titles, or orphan refs.
```

The root [SKILL.md](SKILL.md) is the agent entry. Chrome storage notes live in [references/chrome-saved-tab-groups.md](references/chrome-saved-tab-groups.md) and only need to be loaded when LevelDB / Preferences details matter.

You can also run the CLI directly:

```bash
skill="/path/to/chrome-tab-group-cleanup"
profile="$HOME/Library/Application Support/Google/Chrome/Default"
out="/tmp/chrome-tab-groups"

python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" inventory --out "$out"
python3 "$skill/scripts/chrome_tab_groups.py" plan --inventory "$out/chrome-saved-tab-groups.csv" --out "$out"
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

Quit Chrome before any write:

```bash
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" unpin-all --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" merge-duplicate-titles --out "$out" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" delete-groups --guids "$out/delete-group-guids.txt" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" clean-orphans --out "$out" --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

## Core Behavior

| Action | Input | Main output | Best for |
|---|---|---|---|
| `inventory` | Chrome profile | Group CSV, tab CSV, Markdown inventory | Understanding the full state |
| `plan` | `chrome-saved-tab-groups.csv` | Keep, unpin, confirm-delete plan | Human review before cleanup |
| `unpin-all` | Chrome profile | Removes all `pinned_position` fields | Clearing bookmark-bar chips |
| `merge-duplicate-titles` | Chrome profile | Duplicate-title merge plan and write result | Compressing repeated groups |
| `delete-groups` | GUID file | Deletes groups and their tab entities | Precise deletion |
| `clean-orphans` | Chrome profile | Deletes orphan tab entities | Post-merge/delete cleanup |
| `verify` | Chrome profile | JSON verification summary | Final proof |

## Output Preview

A read-only inventory generates:

```text
<out>/
├── chrome-saved-tab-groups.csv
├── chrome-saved-tab-group-tabs.csv
├── chrome-saved-tab-groups.md
├── chrome-tab-group-cleanup-plan.csv
└── chrome-tab-group-cleanup-plan.md
```

Example verification shape:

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

## Core Rules

### Current LevelDB View Is Truth

Do not scan raw `.ldb` strings. Chrome LevelDB files can retain stale historical records, so string search can mistake deleted or old values for current state.

The C++ helper opens the current key/value view through the LevelDB API. The Python CLI then parses, plans, backs up, and writes.

### Delete By GUID Only

Titles are only for planning and review. Mutating deletion must use a GUID list to avoid deleting the wrong group when titles are identical or similar.

### Default To Unpinned Groups

The default cleanup policy is that saved tab groups should not be pinned. Users can manually pin important groups later in Chrome.

### Quit Chrome Before Writes

The script refuses to write while Chrome holds the Sync Data LevelDB lock. Do not delete the `LOCK` file.

## Privacy And Safety

`chrome-tab-group-cleanup` is intentionally local-first.

- Chrome profiles, URLs, tab titles, and browsing history may be sensitive.
- Do not commit exported CSV/Markdown inventories, backup folders, or personal profile paths to a public repository.
- Every write creates a `CodexTabGroupSkillBackup-*` folder inside the profile.
- This tool does not read Chrome passwords, cookies, or session credentials.
- Ordinary Chrome `Bookmarks` are not the saved tab group database.

## Repository Layout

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

Important files:

| Path | Purpose |
|---|---|
| `SKILL.md` | Agent entry and workflow |
| `references/chrome-saved-tab-groups.md` | Chrome Preferences, LevelDB, and protobuf notes |
| `scripts/chrome_tab_groups.py` | CLI layer for helper compilation, export, planning, backups, and writes |
| `scripts/leveldb_saved_tab_groups.cc` | LevelDB read/write helper |
| `agents/openai.yaml` | Codex UI metadata |

## Develop

Requirements:

- macOS Chrome profile data
- Python 3
- C++ compiler
- Homebrew LevelDB and Snappy, usually under `/opt/homebrew`

Validation:

```bash
python3 -m py_compile scripts/chrome_tab_groups.py
c++ -std=c++17 -O2 -I/opt/homebrew/include scripts/leveldb_saved_tab_groups.cc \
  -o /tmp/leveldb_saved_tab_groups_check \
  -L/opt/homebrew/lib -lleveldb -lsnappy
```

Verify skill discovery:

```bash
npx skills add . --list
```

Expected result: one available skill named `chrome-tab-group-cleanup`.

## Limitations

- Currently targets local macOS Chrome profiles.
- Writes require Chrome to be fully closed.
- Protobuf parsing covers the fields needed for saved tab group cleanup; unknown fields are preserved.
- It does not solve cross-device sync conflicts. It only edits the local Sync Data state for the current profile.
