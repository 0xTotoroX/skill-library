---
name: submit-code-workflow
description: Use when the user says "提交代码", "提交并推送", "发布代码", "打 tag", "写 release", "整理笔记后提交", or asks to commit, push, create a release tag, write a GitHub Release, choose a SemVer version, or package current project changes.
---

# Submit Code Workflow

## Goal

Inspect the repository first, carry out the actions the user authorized, and ask only about decisions that still need confirmation.

## First Response Contract

Default to Simplified Chinese and keep the response 极简、结果优先、执行导向.

From the target Git worktree, run the bundled read-only probe. Set `skill_dir` to the directory containing this `SKILL.md`.

```zsh
bash "$skill_dir/scripts/git-submit-probe.sh"
```

Then reply in this order:

1. `当前项目建议`
2. `待确认选项`
3. `我会执行的顺序`

Keep it short and concrete.

## Confirmation Options

For the actions in scope, confirm any choice that the user left open:

- `整理笔记`: if requested, use the destination and format the user specifies. Ask for the destination only if it is unclear and needed to save the note.
- `commit`: yes/no. If yes, state the planned commit grouping and commit messages.
- `push`: yes/no. Default remote is `origin`; default branch is the current branch.
- `tag`: no/patch/minor/major/custom. Recommend by SemVer rules below.
- `GitHub Release`: yes/no. Only recommend yes when a tag exists or will be created.

Ask about unresolved choices together where practical. A clear request such as “提交并推送当前分支” already authorizes both actions.

## Recommendation Rules

Use the probe output plus local Git state:

- Dirty worktree with coherent changes: recommend `commit`.
- Local branch ahead of upstream: recommend `push`.
- No local commits since the latest tag: recommend `tag: no`.
- Commits since latest tag include `BREAKING CHANGE`, `!:` or known incompatible migrations: recommend `major`.
- Commits since latest tag include `feat`: recommend `minor`.
- Commits since latest tag only include `fix`, `perf`, `chore`, `docs`, `refactor`, `test`, `style`, `build`, or `ci`: recommend `patch`.
- For `patch` tags: GitHub Release is optional; recommend a short Release when user-facing changes exist.
- For `minor` tags: recommend GitHub Release.
- For `major` tags: strongly recommend GitHub Release with compatibility or migration notes.
- If `tag: no`: recommend `release: no` unless the user asks to write a Release for an existing tag.
- Mixed unrelated dirty changes: recommend grouped commits; do not lump them into one unless the user asks.
- Unknown or messy scope: recommend `commit: no` until the scope is clarified.

## Execution Rules

### Before Commit

- Show the exact files to be staged for each commit.
- Never stage unrelated dirty files silently.
- Run available verification before committing:
  - `npm run test`
  - `npm run type-check`
  - `npm run lint`
  - `npm run build`
- If a script is missing, skip it and say so.
- If verification fails, stop before commit unless the user explicitly asks to commit failing work.

### Commit

- Prefer small logical commits with Conventional Commit messages.
- Use non-interactive Git commands.

### Notes

If the user requests a note, save it in the agreed destination after the Git actions so it can include the final commit, tag, and push results. Follow any order requested by the user.

### Tag

- Use `vX.Y.Z` format.
- Use annotated tags:

```zsh
git tag -a vX.Y.Z -m "vX.Y.Z"
```

- If `package.json` exists and the chosen tag changes the package version, align:
  - `package.json` `version`
  - `package-lock.json` top-level `version`
  - `package-lock.json` `packages[""].version`
- If version files need changing and there is no code commit to include them in, create:

```text
chore: release vX.Y.Z
```

- If code changes were just committed, prefer a separate release commit for the version bump unless the user explicitly asks to combine them.
- Do not create an existing tag again. If the tag exists locally or remotely, stop and report.

### GitHub Release

- Only create a GitHub Release after the target tag exists locally or remotely.
- Before creating one, check whether it already exists:

```zsh
gh release view vX.Y.Z --repo <owner>/<repo>
```

- If missing and confirmed, create it with concise notes based on commits since the previous tag:

```zsh
gh release create vX.Y.Z --repo <owner>/<repo> --title "vX.Y.Z" --notes "<release notes>"
```

- Release notes should usually include:
  - `Highlights` for user-visible features and fixes
  - `Maintenance` for CI, dependencies, refactors, or version bumps
  - `Verification` for commands that passed
  - known non-blocking warnings, if relevant
- Do not create duplicate Releases. If `gh` is unavailable or not authenticated, stop and report the exact blocker.

### Push

- Confirm current branch and upstream.
- Default push command:

```zsh
git push origin <branch>
```

- If a new tag was created and its push is confirmed, push that tag explicitly:

```zsh
git push origin refs/tags/<tag>
```

## Final Report

Report only decisive output:

- note path, if created
- commit hashes and messages, if committed
- tag name and target commit, if tagged
- GitHub Release URL, if created
- push result, if pushed
- remaining dirty files, if any
- verification commands run and pass/fail status
