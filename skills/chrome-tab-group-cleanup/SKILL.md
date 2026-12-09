---
name: chrome-tab-group-cleanup
description: Use this skill when Chrome saved tab groups are messy, bookmark bar shows many colorful tab group chips, chrome://settings tab group UI is hard to manage, or the user asks to inspect, export, unpin, merge, delete, or verify Chrome saved_tab_groups from the local Sync Data LevelDB.
metadata:
  short-description: Clean Chrome saved tab groups
---

# Chrome Tab Group Cleanup

## Workflow

Use the bundled CLI instead of scraping the Chrome UI. The source of truth is the current LevelDB view under the Chrome profile, not raw `.ldb` string scans and not ordinary `Bookmarks`.

On macOS, use Python 3.10 or newer, a C++17 compiler, and Homebrew LevelDB and Snappy (`brew install leveldb snappy`). Set `skill` to the directory containing this `SKILL.md`. Confirm the profile path in `chrome://version` before running commands.

```sh
profile="$HOME/Library/Application Support/Google/Chrome/Default"
skill="/path/to/chrome-tab-group-cleanup"
```

Start read-only:

```sh
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" inventory --out /tmp/chrome-tab-groups
python3 "$skill/scripts/chrome_tab_groups.py" plan --inventory /tmp/chrome-tab-groups/chrome-saved-tab-groups.csv --out /tmp/chrome-tab-groups
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

For writes, first ask the user to quit Chrome. The CLI refuses `--apply` while Chrome holds the Sync Data LevelDB lock.

```sh
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" unpin-all --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" merge-duplicate-titles --out /tmp/chrome-tab-groups --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" delete-groups --guids /tmp/delete-group-guids.txt --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" clean-orphans --out /tmp/chrome-tab-groups --apply
python3 "$skill/scripts/chrome_tab_groups.py" --profile "$profile" verify
```

## Safety Rules

- Default to dry-run; only mutate with explicit `--apply`.
- Never delete by fuzzy title. Generate and inspect GUID lists.
- Default policy is no pinned saved groups; the user can manually pin later.
- Treat `file://...`, `/Users/...`, empty, URL-like, and `newtab/` titles as delete candidates, not automatic deletion.
- Every write creates a `CodexTabGroupSkillBackup-*` folder inside the profile.
- The C++ helper opens LevelDB through the LevelDB API so stale historical `.ldb` records are ignored.

## References

Read `references/chrome-saved-tab-groups.md` when you need field details, rollback notes, or the exact Preferences/LevelDB boundary.
