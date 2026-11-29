---
name: backlog
description: >-
  Manage deferred work in docs/backlog/ in a Git repository.
  Use when the user asks to list, review, or triage deferred work.
  Also use for requests to record, update, fix, or remove a backlog item, or to clean up resolved items.
  Use when you find a confirmed issue outside the current task that can wait.
---

# Backlog

Keep one Markdown record per deferred issue for project maintainers. Use the backlog for deferred work, not as a ticket system. Copy records to tickets, PRs, or review comments only on request.

## Select the operation

1. Find the Git root with `git rev-parse --show-toplevel`.
2. If Git or file access fails, report the limitation. Stop.
3. Identify the operation and scope from the user's intent: one item, selected items, or all items.
   If the user gives no operation, use these defaults:
   - One slug: review that item.
   - Bare `--all`: do interactive triage of all items.
   - Otherwise: list.
4. If the target or a necessary choice is unclear, ask. If a slug is absent, report it and list the available slugs.
5. If the scope includes multiple items, use the [multiple-item procedure](#multiple-items).

Read-only requests and new findings authorize no writes. During other work, propose a record only for a confirmed, nontrivial issue outside the task. If a finding is speculative or cosmetic, continue the task without interruption.

Use the project implementation, review, and commit policies. Act on explicit instructions without repeated approval. Ask only if a necessary choice is unclear or the safety rules require approval.

A scope such as `all` does not authorize writes. `list all` lists records. `review all` reviews records without changes. `fix all` requests fixes. For any write operation, apply [write safety](#write-safety).

## Record format

Use `docs/backlog/<problem-slug>.md` relative to the Git root. Use a stable lowercase kebab-case slug. Describe the issue, not only its location. Refuse paths through symbolic links or outside `docs/backlog/`. Put the fields in YAML frontmatter. Use the H1 as the title.

| Field | Rule |
| --- | --- |
| `worth` | Required. Use quoted `"yes"` for valuable work, `"maybe"` for uncertain value, or `"no"` for rejection. |
| `priority` | Optional. Use `"high"`, `"normal"` (default), or `"low"`. Priority and `worth` are independent. |
| `where` | Optional. Use a repository-relative `path[:line]` for navigation. Do not use this field as an identifier. |
| `added` | Required. Use a quoted `"YYYY-MM-DD"` creation date. Preserve it on updates and renames. On a merge, use the earliest source date. |

Keep the record short. Give future readers enough context to act on it. Explain the symptoms, impact, evidence, and reason for deferral. Include a method for later review or validation.

For `"maybe"`, name the evidence necessary for a decision. For `"no"`, record the reason for rejection. No `worth` value gives permission to fix an issue.

Use Git history for removed records. Do not add `done` or `closed` states.

## Read operations

### List

Read only the frontmatter and H1 of `docs/backlog/*.md`. Do not investigate source code or validate `where`. If the directory is absent or empty, report an empty backlog.

Show the slug, title, `worth`, `added`, and optional fields. Group by `worth`: `"yes"`, `"maybe"`, `"no"`. Sort each group by priority (`"high"`, `"normal"`, `"low"`), then by `added` (oldest first).

List files that do not meet the record format as malformed. This includes invalid slugs and absent frontmatter. List malformed records separately with paths, errors, and readable fields. Do not invent values or repair records. Do not infer staleness without investigation. Age alone does not show if an issue is current.

### Review and triage

Limit the investigation to the scope and impact of the issue.

1. Read the full record.
2. Compare the record with current code. Start at `where` if present. If that location moved or no longer exists, search for the specified behavior only.
3. Summarize the issue and its current evidence or possible staleness. Identify affected code paths or behavior. State who or what the issue affects and the cost without a fix.
4. Estimate effort. Identify relevant tests and uncertainties.
5. Recommend **fix**, **drop**, or **leave**. Give the reason.
6. For interactive triage, ask for a decision unless the user already gave one. End a read-only review after the recommendation.

## Write operations

Before a write, apply [write safety](#write-safety).

### Add

1. Confirm that the issue is concrete.
2. Search slugs, titles, `where`, and descriptions for the same cause. A different filename does not mean a different cause.
3. If a record exists, point to it. Update it only on request.
4. Examine the destination on the filesystem. If a file or directory already exists there, report the collision. Do not overwrite it.
5. Create `docs/backlog/` only when you write the first record.
6. Write the record in the specified format. Get the creation date with `date +%F`.

### Update, rename, merge, drop, or leave

- **Update, rename, or merge:** Examine each destination for a collision before a rename or merge. Merge records only for the same root issue or on an explicit consolidation request. Preserve relevant evidence from each source.
- **Drop:** Delete only the requested records. Keep the code unchanged. If the rejection reason is still useful, keep the record with `worth: "no"`. Include the reason in the record. Report that you kept the record.
- **Leave:** Make no changes. A request for `worth: "no"` is an update.

### Cleanup

Review the records in scope. Apply the already-resolved step of [Fix](#fix) only when current evidence confirms resolution. A value of `worth: "no"` is not evidence of resolution. Do not change code.

### Fix

1. Skip records with `worth: "no"` unless the user names them for a fix. Report the skipped records. Compare each eligible record with current code.
2. If the issue is already resolved, report the evidence. On a fix or cleanup request, apply [write safety](#write-safety). Then delete the record if the safety rules permit it. Stop work on that item.
3. Otherwise, implement the fix. Add or update relevant tests. Run the applicable validation.
4. If the fix fails or validation cannot confirm it, keep the record. Leave any partial changes unstaged. Report their paths and the blocker.
5. After validation confirms the fix, apply [write safety](#write-safety) to the record. Then delete it.

## Multiple items

1. List the items in scope before source investigation.
2. For review, triage, or fixes, scan for dependencies before you examine each item in detail.
3. For a read-only review, report on all items without asking for individual permissions. For interactive triage, present one item and decision at a time.
4. If a blocker prevents an action, report the affected items and the reason. If an earlier change affects a later item, examine the later item again.

## Write safety

### Branch

Apply the steps below to backlog-only changes. Cleanup is a backlog-only change. Skip these steps only when you delete the record after a fix that you implemented and validated in this task.

1. Use `git branch --show-current`. An empty result means detached HEAD.
2. Use a default branch declaration in the project, not a global Git setting. Also read `git symbolic-ref --quiet refs/remotes/origin/HEAD`. Use the returned ref only if it starts with `refs/remotes/origin/` and `git show-ref --verify --quiet <ref>` succeeds. Remove the `refs/remotes/origin/` prefix from that ref. If valid sources disagree or none exists, the default branch is unknown.
3. If you cannot confirm that the current branch is the default, explain the branch state. Unless the user already authorized this checkout, ask for permission to write here. Wait for permission before a change that these steps cover.
For every operation, change branches or create worktrees only on explicit request.

### Files and index

- Before a record change, apply the path rules in [Record format](#record-format) to each record path. Use `test -L <path>` on `docs`, `docs/backlog`, and each record path to detect symbolic links. If a path fails these rules, report the path. Stop that record change.
- Before you write a record, use `git check-ignore -q -- <path>`. If Git ignores the path, report it. Stop that record change.
- Before a change, use `git status --short -- <path>` for each affected source and destination. Preserve user changes. Get explicit approval before you overwrite or lose any of these changes.
- Use filesystem operations by default. Use `git rm` only if the user requests staging. Delete untracked files with filesystem operations.
- Stage, commit, or push only on explicit instruction. Stage only the exact task files. Exclude unrelated staged work from commits.
- Keep backlog-only commits free of unrelated code. If the user requests a commit for a fix, include the record deletion in the same commit.

## Report

For changes, report the exact paths, validation results or limits, skipped actions, and the state of staging and commits.
