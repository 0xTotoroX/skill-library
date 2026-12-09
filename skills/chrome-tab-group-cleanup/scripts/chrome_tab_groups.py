#!/usr/bin/env python3
"""
CLI for inspecting and cleaning Chrome saved tab groups.

The Python layer owns planning, CSV/Markdown export, backups, and safety checks.
The C++ helper owns current LevelDB reads/writes so stale raw .ldb records are
never treated as source of truth.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


DEFAULT_PROFILE = (
    Path.home() / "Library/Application Support/Google/Chrome/Default"
)
SCRIPT_DIR = Path(__file__).resolve().parent
CPP_SOURCE = SCRIPT_DIR / "leveldb_saved_tab_groups.cc"
BUILD_DIR = SCRIPT_DIR / ".build"
HELPER = BUILD_DIR / "leveldb_saved_tab_groups"
GUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
GROUP_COLORS = {
    0: "grey",
    1: "blue",
    2: "red",
    3: "yellow",
    4: "green",
    5: "pink",
    6: "purple",
    7: "cyan",
    8: "orange",
}


class CliError(RuntimeError):
    pass


@dataclass(frozen=True)
class Field:
    number: int
    wire: int
    raw: bytes
    payload: bytes


@dataclass
class GroupRecord:
    guid: str
    title: str
    color: str = ""
    pinned_position: int | None = None
    created_time: int | None = None
    updated_time: int | None = None
    key: str = ""


@dataclass
class TabRecord:
    guid: str
    group_guid: str
    position: int | None = None
    url: str = ""
    title: str = ""
    created_time: int | None = None
    updated_time: int | None = None
    key: str = ""


def read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    out = 0
    shift = 0
    while pos < len(buf) and shift <= 63:
        b = buf[pos]
        pos += 1
        out |= (b & 0x7F) << shift
        if b & 0x80 == 0:
            return out, pos
        shift += 7
    raise ValueError("bad varint")


def parse_fields(buf: bytes) -> list[Field]:
    fields: list[Field] = []
    pos = 0
    while pos < len(buf):
        start = pos
        tag, pos = read_varint(buf, pos)
        number = tag >> 3
        wire = tag & 7
        if wire == 0:
            payload_start = pos
            _, pos = read_varint(buf, pos)
            payload = buf[payload_start:pos]
        elif wire == 1:
            end = pos + 8
            if end > len(buf):
                raise ValueError("truncated fixed64")
            payload = buf[pos:end]
            pos = end
        elif wire == 2:
            length, pos = read_varint(buf, pos)
            end = pos + length
            if end > len(buf):
                raise ValueError("truncated bytes")
            payload = buf[pos:end]
            pos = end
        elif wire == 5:
            end = pos + 4
            if end > len(buf):
                raise ValueError("truncated fixed32")
            payload = buf[pos:end]
            pos = end
        else:
            raise ValueError(f"unsupported wire type {wire}")
        fields.append(Field(number, wire, buf[start:pos], payload))
    return fields


def decode_varint_payload(payload: bytes) -> int:
    value, pos = read_varint(payload, 0)
    if pos != len(payload):
        raise ValueError("varint payload has trailing bytes")
    return value


def text(payload: bytes) -> str:
    return payload.decode("utf-8", errors="replace")


def profile_leveldb(profile: Path) -> Path:
    sync_path = profile / "Sync Data" / "LevelDB"
    if sync_path.exists():
        return sync_path
    direct = profile / "LevelDB"
    if direct.exists():
        return direct
    raise CliError(f"LevelDB not found under {profile}")


def preferences_path(profile: Path) -> Path:
    prefs = profile / "Preferences"
    if not prefs.exists():
        raise CliError(f"Preferences not found: {prefs}")
    return prefs


def stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def is_chrome_locked(profile: Path) -> bool:
    db = profile_leveldb(profile)
    lock = db / "LOCK"
    if not lock.exists():
        return False
    probe = subprocess.run(
        ["lsof", str(lock)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return probe.returncode == 0


def ensure_chrome_closed(profile: Path) -> None:
    if is_chrome_locked(profile):
        raise CliError(
            "Chrome appears to hold the Sync Data LevelDB lock. Quit Chrome before --apply."
        )


def run(cmd: list[str], *, capture: bool = False) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            cmd,
            check=True,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
        )
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() if exc.stderr else str(exc)
        raise CliError(detail) from exc


def compile_helper() -> Path:
    BUILD_DIR.mkdir(exist_ok=True)
    if HELPER.exists() and HELPER.stat().st_mtime >= CPP_SOURCE.stat().st_mtime:
        return HELPER
    candidates = [
        [
            "c++",
            "-std=c++17",
            "-O2",
            f"-I{os.environ.get('HOMEBREW_PREFIX', '/opt/homebrew')}/include",
            str(CPP_SOURCE),
            "-o",
            str(HELPER),
            f"-L{os.environ.get('HOMEBREW_PREFIX', '/opt/homebrew')}/lib",
            "-lleveldb",
            "-lsnappy",
        ],
        [
            "c++",
            "-std=c++17",
            "-O2",
            str(CPP_SOURCE),
            "-o",
            str(HELPER),
            "-lleveldb",
            "-lsnappy",
        ],
    ]
    errors: list[str] = []
    for cmd in candidates:
        proc = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 0:
            return HELPER
        errors.append(proc.stderr.strip())
    raise CliError("failed to compile LevelDB helper:\n" + "\n---\n".join(errors))


def helper_dump(leveldb_dir: Path) -> list[tuple[str, bytes]]:
    helper = compile_helper()
    try:
        proc = run([str(helper), "dump", str(leveldb_dir)], capture=True)
    except CliError as exc:
        if "LOCK: Resource temporarily unavailable" in str(exc):
            raise CliError(
                "Chrome holds the Sync Data LevelDB lock. Quit Chrome, or run against a copied profile backup."
            ) from exc
        raise
    rows: list[tuple[str, bytes]] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        key = bytes.fromhex(parts[1]).decode("utf-8", errors="replace")
        value = bytes.fromhex(parts[3])
        rows.append((key, value))
    return rows


def parse_entity(key: str, value: bytes) -> GroupRecord | TabRecord | None:
    if not key.startswith("saved_tab_group-dt-"):
        return None
    try:
        outer = parse_fields(value)
    except ValueError:
        return None
    entity_guid = key.removeprefix("saved_tab_group-dt-")
    group: GroupRecord | None = None
    tab: TabRecord | None = None
    created = None
    updated = None

    for f in outer:
        if f.number == 2 and f.wire == 2:
            specifics = parse_fields(f.payload)
            for sf in specifics:
                if sf.number == 1 and sf.wire == 2:
                    entity_guid = text(sf.payload)
                elif sf.number == 2 and sf.wire == 0:
                    created = decode_varint_payload(sf.payload)
                elif sf.number == 3 and sf.wire == 0:
                    updated = decode_varint_payload(sf.payload)
                elif sf.number == 4 and sf.wire == 2:
                    group = parse_group_data(entity_guid, sf.payload)
                elif sf.number == 5 and sf.wire == 2:
                    tab = parse_tab_data(entity_guid, sf.payload)

    if group:
        group.created_time = created
        group.updated_time = updated
        group.key = key
        return group
    if tab:
        tab.created_time = created
        tab.updated_time = updated
        tab.key = key
        return tab
    return None


def parse_group_data(entity_guid: str, payload: bytes) -> GroupRecord:
    group = GroupRecord(guid=entity_guid, title="")
    for f in parse_fields(payload):
        if f.number == 2 and f.wire == 2:
            group.title = text(f.payload)
        elif f.number == 3 and f.wire == 0:
            group.color = GROUP_COLORS.get(decode_varint_payload(f.payload), str(decode_varint_payload(f.payload)))
        elif f.number == 4 and f.wire == 0:
            group.pinned_position = decode_varint_payload(f.payload)
    return group


def parse_tab_data(entity_guid: str, payload: bytes) -> TabRecord:
    tab = TabRecord(guid=entity_guid, group_guid="")
    for f in parse_fields(payload):
        if f.number == 1 and f.wire == 2:
            tab.group_guid = text(f.payload)
        elif f.number == 2 and f.wire == 0:
            tab.position = decode_varint_payload(f.payload)
        elif f.number == 3 and f.wire == 2:
            tab.url = text(f.payload)
        elif f.number == 4 and f.wire == 2:
            tab.title = text(f.payload)
    return tab


def load_inventory(profile: Path) -> tuple[list[GroupRecord], list[TabRecord], Path]:
    leveldb_dir = profile_leveldb(profile)
    groups: list[GroupRecord] = []
    tabs: list[TabRecord] = []
    for key, value in helper_dump(leveldb_dir):
        entity = parse_entity(key, value)
        if isinstance(entity, GroupRecord):
            groups.append(entity)
        elif isinstance(entity, TabRecord):
            tabs.append(entity)
    groups.sort(key=lambda g: (g.title.casefold(), g.guid))
    tabs.sort(key=lambda t: (t.group_guid, t.position if t.position is not None else 10**9, t.guid))
    return groups, tabs, leveldb_dir


def read_preferences(profile: Path) -> dict:
    prefs = preferences_path(profile)
    return json.loads(prefs.read_text(errors="replace"))


def write_preferences(profile: Path, data: dict) -> None:
    prefs = preferences_path(profile)
    tmp = prefs.with_suffix(".tmp-codex-tab-groups")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(prefs)


def preferences_flags(profile: Path) -> dict[str, object]:
    try:
        data = read_preferences(profile)
    except Exception:
        return {}
    saved = data.get("saved_tab_groups") or {}
    sync = data.get("sync") or {}
    return {
        "bookmark_bar.show_tab_groups": (data.get("bookmark_bar") or {}).get("show_tab_groups"),
        "auto_pin_new_tab_groups": data.get("auto_pin_new_tab_groups"),
        "saved_tab_groups.keys": ",".join(sorted(saved.keys())) if isinstance(saved, dict) else "",
        "sync.saved_tab_groups": sync.get("saved_tab_groups") if isinstance(sync, dict) else None,
        "deleted_group_ids.count": len((saved.get("deleted_group_ids") if isinstance(saved, dict) else []) or []),
        "closed_remote_group_ids.count": len((saved.get("closed_remote_group_ids") if isinstance(saved, dict) else []) or []),
    }


def tab_counts(tabs: Iterable[TabRecord]) -> Counter:
    return Counter(t.group_guid for t in tabs if t.group_guid)


def group_rows(groups: list[GroupRecord], tabs: list[TabRecord], profile: Path) -> list[dict[str, object]]:
    counts = tab_counts(tabs)
    duplicate_counts = Counter(g.title.casefold() for g in groups)
    orphan_count = len([t for t in tabs if t.group_guid not in {g.guid for g in groups}])
    flags = preferences_flags(profile)
    rows = []
    for group in groups:
        rows.append(
            {
                "kind": "group",
                "title": group.title,
                "guid": group.guid,
                "tab_count": counts[group.guid],
                "color": group.color,
                "possibly_bookmark_bar_pinned": group.pinned_position is not None,
                "pinned_position": "" if group.pinned_position is None else group.pinned_position,
                "duplicate_title_count": duplicate_counts[group.title.casefold()],
                "source_file": str(profile_leveldb(profile)),
                "source_key": group.key,
                "bookmark_bar_show_tab_groups": flags.get("bookmark_bar.show_tab_groups", ""),
                "auto_pin_new_tab_groups": flags.get("auto_pin_new_tab_groups", ""),
                "inventory_orphan_tab_refs": orphan_count,
            }
        )
    return rows


def tab_rows(tabs: list[TabRecord], groups: list[GroupRecord], profile: Path) -> list[dict[str, object]]:
    group_titles = {g.guid: g.title for g in groups}
    rows = []
    for tab in tabs:
        rows.append(
            {
                "kind": "tab",
                "title": tab.title,
                "guid": tab.guid,
                "group_guid": tab.group_guid,
                "group_title": group_titles.get(tab.group_guid, ""),
                "position": "" if tab.position is None else tab.position,
                "url": tab.url,
                "source_file": str(profile_leveldb(profile)),
                "source_key": tab.key,
            }
        )
    return rows


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_md(path: Path, title: str, rows: list[dict[str, object]], columns: list[str]) -> None:
    lines = [f"# {title}", ""]
    if not rows:
        lines.append("_No rows._")
    else:
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
        for row in rows:
            values = [str(row.get(col, "")).replace("|", "\\|") for col in columns]
            lines.append("| " + " | ".join(values) + " |")
    path.write_text("\n".join(lines) + "\n")


def cmd_inventory(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    groups, tabs, _ = load_inventory(profile)
    out = args.out.expanduser()
    rows = group_rows(groups, tabs, profile)
    tabs_out = tab_rows(tabs, groups, profile)
    write_csv(out / "chrome-saved-tab-groups.csv", rows)
    write_csv(out / "chrome-saved-tab-group-tabs.csv", tabs_out)
    write_md(
        out / "chrome-saved-tab-groups.md",
        "Chrome saved tab groups",
        rows,
        ["title", "guid", "tab_count", "color", "possibly_bookmark_bar_pinned", "pinned_position", "duplicate_title_count"],
    )
    print(
        json.dumps(
            summarize(groups, tabs, profile) | {"out": str(out)},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def suspicious_title(title: str) -> bool:
    low = title.casefold().strip()
    return (
        not low
        or low.startswith("file://")
        or low.startswith("/users/")
        or "architecture-diagram.html" in low
        or low in {"newtab", "newtab/", "untitled", "新标签页"}
        or low.startswith("http://")
        or low.startswith("https://")
    )


def read_group_inventory_csv(path: Path) -> list[dict[str, str]]:
    with path.expanduser().open(newline="") as f:
        return list(csv.DictReader(f))


def action_for(row: dict[str, str], duplicate_index: int) -> tuple[str, str, str]:
    title = row.get("title", "")
    tab_count = int(row.get("tab_count") or 0)
    pinned = str(row.get("possibly_bookmark_bar_pinned", "")).lower() == "true"
    reasons: list[str] = []
    if suspicious_title(title):
        reasons.append("local path/url/empty/newtab-like title")
        return "需确认删除", "P1", "; ".join(reasons)
    if tab_count == 0:
        reasons.append("empty saved group")
        return "需确认删除", "P2", "; ".join(reasons)
    if duplicate_index > 0:
        reasons.append("duplicate title; merge into first keeper")
        return "需确认删除", "P2", "; ".join(reasons)
    if pinned:
        reasons.append("pinned_position present; default policy is unpin all")
        return "取消固定", "P1", "; ".join(reasons)
    reasons.append("non-empty unique saved group")
    return "保留", "P3", "; ".join(reasons)


def cmd_plan(args: argparse.Namespace) -> int:
    rows = read_group_inventory_csv(args.inventory)
    out = args.out.expanduser()
    by_title_seen: defaultdict[str, int] = defaultdict(int)
    planned: list[dict[str, object]] = []
    for row in sorted(rows, key=lambda r: (r.get("title", "").casefold(), r.get("guid", ""))):
        key = row.get("title", "").casefold()
        duplicate_index = by_title_seen[key]
        by_title_seen[key] += 1
        action, priority, reason = action_for(row, duplicate_index)
        planned.append(
            {
                "action": action,
                "priority": priority,
                "title": row.get("title", ""),
                "guid": row.get("guid", ""),
                "tab_count": row.get("tab_count", ""),
                "pinned_position": row.get("pinned_position", ""),
                "duplicate_title_count": row.get("duplicate_title_count", ""),
                "source_file": row.get("source_file", ""),
                "reason": reason,
            }
        )
    write_csv(out / "chrome-tab-group-cleanup-plan.csv", planned)
    write_md(
        out / "chrome-tab-group-cleanup-plan.md",
        "Chrome tab group cleanup plan",
        planned,
        ["action", "priority", "title", "guid", "tab_count", "reason"],
    )
    counts = Counter(str(r["action"]) for r in planned)
    print(json.dumps({"out": str(out), "actions": counts}, ensure_ascii=False, indent=2))
    return 0


def make_backup(profile: Path, label: str, extra_files: Iterable[Path] = ()) -> Path:
    backup = profile / f"CodexTabGroupSkillBackup-{stamp()}-{label}"
    backup.mkdir()
    prefs = preferences_path(profile)
    shutil.copy2(prefs, backup / "Preferences")
    leveldb = profile_leveldb(profile)
    shutil.copytree(leveldb, backup / "LevelDB", symlinks=True)
    for path in extra_files:
        if path and path.exists():
            shutil.copy2(path, backup / path.name)
    return backup


def require_apply(args: argparse.Namespace, command: str) -> bool:
    if args.apply:
        return True
    print(json.dumps({"dry_run": True, "command": command, "hint": "pass --apply to write"}, indent=2))
    return False


def valid_guids_from_file(path: Path) -> list[str]:
    guids: list[str] = []
    for line in path.expanduser().read_text().splitlines():
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        if not GUID_RE.match(value):
            raise CliError(f"invalid GUID in {path}: {value}")
        guids.append(value.lower())
    if not guids:
        raise CliError(f"no GUIDs in {path}")
    return sorted(set(guids))


def write_guid_file(path: Path, guids: Iterable[str]) -> None:
    path.write_text("".join(f"{guid}\n" for guid in sorted(set(guids))))


def add_deleted_group_ids(profile: Path, group_guids: Iterable[str]) -> None:
    data = read_preferences(profile)
    saved = data.setdefault("saved_tab_groups", {})
    deleted = set(saved.get("deleted_group_ids") or [])
    closed = set(saved.get("closed_remote_group_ids") or [])
    for guid in group_guids:
        deleted.add(guid)
        closed.discard(guid)
    saved["deleted_group_ids"] = sorted(deleted)
    if "closed_remote_group_ids" in saved:
        saved["closed_remote_group_ids"] = sorted(closed)
    data["auto_pin_new_tab_groups"] = False
    write_preferences(profile, data)


def call_helper(profile: Path, command: str, *files: Path) -> str:
    helper = compile_helper()
    leveldb = profile_leveldb(profile)
    proc = run([str(helper), command, str(leveldb), *[str(f) for f in files]], capture=True)
    return proc.stdout.strip()


def cmd_unpin_all(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    groups, tabs, _ = load_inventory(profile)
    pinned = [g.guid for g in groups if g.pinned_position is not None]
    if not require_apply(args, "unpin-all"):
        print(json.dumps({"pinned_groups": len(pinned)}, indent=2))
        return 0
    ensure_chrome_closed(profile)
    backup = make_backup(profile, "unpin-all")
    output = call_helper(profile, "unpin-all")
    data = read_preferences(profile)
    data["auto_pin_new_tab_groups"] = False
    write_preferences(profile, data)
    print(json.dumps({"backup": str(backup), "helper": output, "before_pinned": len(pinned)}, ensure_ascii=False, indent=2))
    return 0


def cmd_delete_groups(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    guids = valid_guids_from_file(args.guids)
    groups, tabs, _ = load_inventory(profile)
    group_ids = {g.guid for g in groups}
    unknown = sorted(set(guids) - group_ids)
    if unknown:
        raise CliError("GUIDs are not current saved groups: " + ", ".join(unknown))
    tab_guids = sorted(t.guid for t in tabs if t.group_guid in set(guids))
    if not require_apply(args, "delete-groups"):
        print(json.dumps({"group_guids": guids, "tab_entities": len(tab_guids)}, indent=2))
        return 0
    ensure_chrome_closed(profile)
    with tempfile.TemporaryDirectory(prefix="chrome-tab-groups-delete-") as tmp:
        entity_file = Path(tmp) / "delete-entity-guids.txt"
        write_guid_file(entity_file, [*guids, *tab_guids])
        backup = make_backup(profile, "delete-groups", [args.guids.expanduser(), entity_file])
        output = call_helper(profile, "delete-entities", entity_file)
    add_deleted_group_ids(profile, guids)
    print(json.dumps({"backup": str(backup), "helper": output, "deleted_group_ids": guids, "deleted_tab_entities": len(tab_guids)}, ensure_ascii=False, indent=2))
    return 0


def duplicate_merge_files(
    groups: list[GroupRecord], tabs: list[TabRecord], workdir: Path
) -> tuple[Path, Path, list[dict[str, object]], list[str]]:
    by_title: defaultdict[str, list[GroupRecord]] = defaultdict(list)
    counts = tab_counts(tabs)
    for group in groups:
        if suspicious_title(group.title):
            continue
        by_title[group.title.casefold()].append(group)

    tab_targets: list[tuple[str, str, int]] = []
    delete_groups: list[str] = []
    plan_rows: list[dict[str, object]] = []
    tabs_by_group: defaultdict[str, list[TabRecord]] = defaultdict(list)
    for tab in tabs:
        tabs_by_group[tab.group_guid].append(tab)

    for title_key, same in sorted(by_title.items()):
        if len(same) < 2:
            continue
        same.sort(key=lambda g: (-counts[g.guid], g.pinned_position is None, g.guid))
        keeper = same[0]
        next_position = max([t.position or 0 for t in tabs_by_group[keeper.guid]], default=-1) + 1
        for doomed in same[1:]:
            delete_groups.append(doomed.guid)
            for tab in sorted(tabs_by_group[doomed.guid], key=lambda t: (t.position is None, t.position or 0, t.guid)):
                tab_targets.append((tab.guid, keeper.guid, next_position))
                next_position += 1
            plan_rows.append(
                {
                    "title": keeper.title,
                    "keep_guid": keeper.guid,
                    "delete_guid": doomed.guid,
                    "delete_tab_count": counts[doomed.guid],
                    "keep_original_tab_count": counts[keeper.guid],
                    "merged_total_tab_count": next_position,
                }
            )

    targets_file = workdir / "chrome-tab-group-merge-tab-targets.tsv"
    delete_file = workdir / "chrome-tab-group-merge-delete-groups.txt"
    targets_file.write_text("".join(f"{tab}\t{group}\t{pos}\n" for tab, group, pos in tab_targets))
    write_guid_file(delete_file, delete_groups)
    return targets_file, delete_file, plan_rows, delete_groups


def cmd_merge_duplicate_titles(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    groups, tabs, _ = load_inventory(profile)
    workdir = args.out.expanduser() if args.out else Path(tempfile.mkdtemp(prefix="chrome-tab-groups-merge-"))
    workdir.mkdir(parents=True, exist_ok=True)
    targets_file, delete_file, plan_rows, delete_groups = duplicate_merge_files(groups, tabs, workdir)
    write_csv(workdir / "chrome-tab-group-duplicate-title-merge-plan.csv", plan_rows)
    if not plan_rows:
        print(json.dumps({"duplicate_titles": 0, "out": str(workdir)}, indent=2))
        return 0
    if not require_apply(args, "merge-duplicate-titles"):
        print(json.dumps({"groups_to_delete": len(delete_groups), "out": str(workdir)}, indent=2))
        return 0
    ensure_chrome_closed(profile)
    backup = make_backup(profile, "merge-duplicate-titles", [targets_file, delete_file, workdir / "chrome-tab-group-duplicate-title-merge-plan.csv"])
    output = call_helper(profile, "merge-tabs", targets_file, delete_file)
    add_deleted_group_ids(profile, delete_groups)
    print(json.dumps({"backup": str(backup), "helper": output, "groups_to_delete": len(delete_groups), "out": str(workdir)}, ensure_ascii=False, indent=2))
    return 0


def orphan_tab_guids(groups: list[GroupRecord], tabs: list[TabRecord]) -> list[str]:
    group_ids = {g.guid for g in groups}
    return sorted(t.guid for t in tabs if t.group_guid and t.group_guid not in group_ids)


def cmd_clean_orphans(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    groups, tabs, _ = load_inventory(profile)
    orphans = orphan_tab_guids(groups, tabs)
    out = args.out.expanduser() if args.out else Path(tempfile.mkdtemp(prefix="chrome-tab-groups-orphans-"))
    out.mkdir(parents=True, exist_ok=True)
    guid_file = out / "chrome-tab-group-orphan-tabs.txt"
    write_guid_file(guid_file, orphans)
    if not orphans:
        print(json.dumps({"orphan_tab_refs": 0, "out": str(out)}, indent=2))
        return 0
    if not require_apply(args, "clean-orphans"):
        print(json.dumps({"orphan_tab_refs": len(orphans), "out": str(out)}, indent=2))
        return 0
    ensure_chrome_closed(profile)
    backup = make_backup(profile, "clean-orphans", [guid_file])
    output = call_helper(profile, "clean-orphans", guid_file)
    print(json.dumps({"backup": str(backup), "helper": output, "orphan_tab_refs": len(orphans)}, ensure_ascii=False, indent=2))
    return 0


def summarize(groups: list[GroupRecord], tabs: list[TabRecord], profile: Path) -> dict[str, object]:
    title_counts = Counter(g.title.casefold() for g in groups if g.title.strip())
    duplicate_titles = sum(1 for count in title_counts.values() if count > 1)
    pinned = sum(1 for g in groups if g.pinned_position is not None)
    orphans = len(orphan_tab_guids(groups, tabs))
    flags = preferences_flags(profile)
    return {
        "profile": str(profile),
        "source_file": str(profile_leveldb(profile)),
        "groups": len(groups),
        "tabs": len(tabs),
        "duplicate_non_empty_titles": duplicate_titles,
        "orphan_tab_refs": orphans,
        "pinned_groups": pinned,
        "bookmark_bar_show_tab_groups": flags.get("bookmark_bar.show_tab_groups"),
        "auto_pin_new_tab_groups": flags.get("auto_pin_new_tab_groups"),
    }


def cmd_verify(args: argparse.Namespace) -> int:
    profile = args.profile.expanduser()
    groups, tabs, _ = load_inventory(profile)
    print(json.dumps(summarize(groups, tabs, profile), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect and clean Chrome saved tab groups from local Sync Data LevelDB."
    )
    parser.add_argument("--profile", type=Path, default=DEFAULT_PROFILE)
    sub = parser.add_subparsers(dest="command", required=True)

    inv = sub.add_parser("inventory", help="export saved tab group CSV/MD")
    inv.add_argument("--out", type=Path, required=True)
    inv.set_defaults(func=cmd_inventory)

    plan = sub.add_parser("plan", help="classify exported groups")
    plan.add_argument("--inventory", type=Path, required=True)
    plan.add_argument("--out", type=Path, required=True)
    plan.set_defaults(func=cmd_plan)

    unpin = sub.add_parser("unpin-all", help="remove pinned_position from all groups")
    unpin.add_argument("--apply", action="store_true")
    unpin.set_defaults(func=cmd_unpin_all)

    delete = sub.add_parser("delete-groups", help="delete saved groups by GUID file")
    delete.add_argument("--guids", type=Path, required=True)
    delete.add_argument("--apply", action="store_true")
    delete.set_defaults(func=cmd_delete_groups)

    merge = sub.add_parser("merge-duplicate-titles", help="merge groups with identical titles")
    merge.add_argument("--out", type=Path)
    merge.add_argument("--apply", action="store_true")
    merge.set_defaults(func=cmd_merge_duplicate_titles)

    orphans = sub.add_parser("clean-orphans", help="delete tab entities pointing to missing groups")
    orphans.add_argument("--out", type=Path)
    orphans.add_argument("--apply", action="store_true")
    orphans.set_defaults(func=cmd_clean_orphans)

    verify = sub.add_parser("verify", help="print summary counts")
    verify.set_defaults(func=cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"parse error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
