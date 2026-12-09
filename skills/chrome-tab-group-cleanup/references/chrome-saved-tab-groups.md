# Chrome Saved Tab Groups Reference

## Source Of Truth

Profile default:

```text
~/Library/Application Support/Google/Chrome/Default
```

Relevant files:

```text
Preferences
Sync Data/LevelDB
Sessions/
```

Do not treat ordinary `Bookmarks` as the saved tab group database. The colorful chips on the bookmark bar are saved tab groups, backed by Sync Data LevelDB plus Preferences flags.

## LevelDB Keys

Current records must be read through the LevelDB API. Raw `.ldb` string scans can include deleted or stale historical values.

Known key prefixes:

```text
saved_tab_group-dt-<guid>
saved_tab_group-md-<guid>
saved_tab_group-GlobalMetadata
```

`dt` records contain either group data or tab data. `md` records are sync metadata and should be deleted together with their matching `dt` entity when deleting a group or orphan tab.

## Entity Shape

The helper keeps unknown protobuf fields intact and only rewrites the fields it owns.

Outer specifics:

```text
field 2: specifics message
specifics field 1: entity guid
specifics field 2: creation time
specifics field 3: update time
specifics field 4: group data
specifics field 5: tab data
```

Group data:

```text
field 2: title
field 3: color enum
field 4: pinned_position
```

Tab data:

```text
field 1: group_guid
field 2: position
field 3: url
field 4: title
```

Removing `group data field 4` cancels bookmark-bar/menu pinning without deleting the saved group.

## Preferences

Important keys:

```text
bookmark_bar.show_tab_groups
auto_pin_new_tab_groups
saved_tab_groups.deleted_group_ids
saved_tab_groups.closed_remote_group_ids
sync.saved_tab_groups
```

When deleting saved groups, add the group GUIDs to `saved_tab_groups.deleted_group_ids` and remove them from `closed_remote_group_ids` if present. This reduces sync resurrection. The cleanup skill also sets `auto_pin_new_tab_groups` to false during write flows.

## Backup And Rollback

Every `--apply` command creates:

```text
<profile>/CodexTabGroupSkillBackup-<timestamp>-<operation>/
  Preferences
  LevelDB/
  optional plan/input files
```

To roll back, quit Chrome and set `profile` and `backup` to the paths you want to restore. Keep the current database in a separate folder until you have verified the restored copy.

```sh
profile="$HOME/Library/Application Support/Google/Chrome/Default"
backup="$profile/CodexTabGroupSkillBackup-YYYYMMDD-HHMMSS-label"
mv "$profile/Sync Data/LevelDB" "$profile/Sync Data/LevelDB.before-restore-$(date +%Y%m%d-%H%M%S)"
cp -R "$backup/LevelDB" "$profile/Sync Data/LevelDB"
cp "$backup/Preferences" "$profile/Preferences"
```

Some older manual backups may store the LevelDB copy directly as `LevelDB/` because only the Sync Data LevelDB was backed up.

## Cleanup Rules

- All saved groups default to unpinned.
- Identical titles should be merged into one keeper, with tabs moved in order.
- `file://...` and `/Users/...` titles are cleanup candidates.
- Empty groups are cleanup candidates.
- Orphan tab refs must be removed after group deletion or duplicate merges.
- Verify success with zero pinned groups, zero duplicate non-empty titles, and zero orphan tab refs.
