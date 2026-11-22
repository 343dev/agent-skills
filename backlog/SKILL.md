---
name: backlog
description: >-
  Manage deferred engineering work as one Markdown file per issue in docs/backlog/.
  Use to list, review, triage, add, update, resolve, or remove items in a Git repository.
  Record confirmed findings outside the task without expansion of its scope.
---

# Backlog

Keep a small maintainer-only project record in `docs/backlog/`.
Use it for deferred work, not tickets.
Copy entries to external tickets, PRs, or review comments only on request.

## Scope and authorization

Require a Git repository and filesystem access.
Find the root with `git rev-parse --show-toplevel`.
Resolve backlog paths from that root.
If either requirement is unavailable, explain the limitation.
Then stop.

Interpret intent, not command spelling.
Read-only requests and new findings authorize neither records nor fixes.
Act on explicit instructions without repeated approval, except for unclear choices or branch safety.
Propose entries only for concrete, credible, nontrivial issues outside the task.
For speculative or cosmetic findings, continue without interruption.
Use project implementation, review, and commit policies.

## Choose operation and scope

Choose the operation first, then one item, selected items, or all items.
Explicit operations override defaults: "list all" lists, "review all" reviews, and "fix all" authorizes fixes.
Without an operation, use these defaults:

- Specific slug: review that item.
- Bare `--all`: interactive triage of all items.
- Otherwise: list.

If a necessary target is unclear, ask.
If a slug is absent, report it.
Then show available slugs.
For multiple items, use the [multiple-item workflow](#multiple-items).

## Storage and format

Store one distinct problem per `docs/backlog/<problem-slug>.md`.
Use stable, lowercase kebab-case slugs that describe the issue, not only its location.

```markdown
---
worth: "yes"
priority: "normal"
where: src/audio/player.ts:42
added: "2026-10-22"
---

# Audio playback fails in Safari

Describe the symptoms, impact, evidence, and reason for deferral.
```

| Field | Rule |
| --- | --- |
| `worth` | Necessary: `"yes"` (valuable work), `"maybe"` (uncertain value), or `"no"` (intentional rejection). Quote values for YAML portability. |
| `priority` | Optional: `"high"`, `"normal"` (default), or `"low"`. Urgency is independent of `worth`. |
| `where` | Optional repository-relative `path[:line]`. A navigation aid, not an identifier. |
| `added` | Necessary quoted `"YYYY-MM-DD"` creation date. Preserve on updates and renames. Merges keep the earliest source date. |

Use the H1 as title.
Give enough context for later readers.
For `maybe`, name the evidence necessary for a decision.
For `no`, explain rejection.
The value `yes` grants no immediate fix permission.

Use Git history instead of `done` or `closed` states.
Remove resolved items through **Fix**, discarded items through **Drop**.
Keep `worth: "no"` if the rejection reason remains useful.

## Operations

### List

Read only frontmatter and titles from `docs/backlog/*.md`, without source investigation or `where` validation.

- If absent or empty, report an empty backlog.
- Show slug/title, `worth`, `added`, and optional `priority` and `where`.
- Group by `worth`: `yes`, `maybe`, `no`.
  Sort each group by priority (`high`, `normal`, `low`), then oldest `added` first.
- Show malformed records separately with paths, metadata errors, and readable fields.
  Do not invent missing values or repair files.
- Treat staleness as unknown until investigation.
  Age alone does not prove an issue remains.

### Review / triage

1. Read the complete item.
2. Compare assumptions with current code, from `where` if present.
   If the location moved or disappeared, search narrowly for the behavior.
3. Report summary and current evidence or possible staleness.
4. Estimate effort, relevant tests, and uncertainty.
5. Describe blast radius: affected code paths or behavior.
6. Describe materiality: affected people/systems and cost without a fix.
7. Recommend **fix**, **drop**, or **leave**, with reasons.
8. For interactive triage, ask for a decision unless the action is already explicit.

Keep investigation proportional.
A read-only review ends with recommendations, not changes.

### Add

1. Confirm that the finding is concrete.
2. Search titles, slugs, `where`, and descriptions for the same cause, not only matching filenames.
3. If an item exists, point to it.
   Update only on a request to record new information or explicit update permission.
4. Apply [write safety](#write-safety).
5. Examine the target path for collisions.
6. Create `docs/backlog/` only for the first actual entry.
7. Write the smallest useful entry with evidence, impact, deferral reason, and a method for later validation or review.

### Update, rename, or merge

Use the storage rules for requested changes.
Before a rename or merge, examine destination paths.
Merge only for the same root issue or explicit consolidation requests.
Keep relevant source evidence.
Apply [write safety](#write-safety) to every affected source and destination.

### Fix

1. Read the item against current code.
2. If already resolved, report evidence.
   Delete only on a resolution or cleanup request, after [write safety](#write-safety).
   Then stop.
3. Otherwise, implement through the normal project workflow.
4. Add or update relevant tests.
5. Run appropriate validation.
6. If resolution fails or remains unverified, keep the item.
   Then stop.
7. After confirmed resolution, apply [write safety](#write-safety).
8. Delete the item.

### Drop / leave

- Drop: on explicit request, apply [write safety](#write-safety) and delete only specified items.
  Keep code unchanged.
  If the rejection reason must remain, update `worth` to `"no"` instead.
- Leave: make no changes.
  A request for `worth: "no"` is an update, not leave.

### Multiple items

- List the full requested scope without source investigation.
- For review, triage, or fixes, first scan dependencies.
  Investigate each item in detail at its turn.
- For read-only review, report the full scope without item-by-item permission requests.
- For interactive triage, present one item and decision at a time.
- For explicit batch actions, proceed without repeated approvals.
  Respect blockers, failed tests, and write safety.
  Report skipped items and reasons.
- If earlier changes affect later items, examine those items again.
  Multiple-item scope alone grants no fix or deletion permission.

## Write safety

### Branch safety

Apply before backlog-only add, update, rename, merge, or drop operations.
A fix on the current user branch can remove its resolved item without another branch confirmation.

1. Read `git branch --show-current`.
   Empty output means detached HEAD.
2. Use explicit project default-branch configuration, or `git symbolic-ref --quiet refs/remotes/origin/HEAD` otherwise.
   Missing or conflicting evidence means unknown.
   Names such as `main`, `master`, and `trunk` do not establish the default.
3. On the confirmed default branch, proceed.
   Otherwise, explain the branch state and ask for permission to write in this checkout.
   Skip that question if the user already explicitly authorized this location.
4. Change branches or create worktrees only on explicit request.

### File and index safety

- Before edits, renames, or deletion, examine `git status --short -- <path>`.
  Preserve user changes.
  Get explicit approval before an overwrite or loss of those changes.
- Use filesystem operations by default, without index changes.
  Use `git rm` only on a staging request because it stages deletion.
  Delete untracked files through the filesystem.
- Stage, commit, or push only on explicit instruction.
  Stage exact task files only.
  Exclude unrelated staged work from commits.
- Keep backlog-only commits free of unrelated code.
  Keep a fix and its backlog deletion in one logical commit.
- Report exact paths, validation or limitations, skipped actions, and staged/committed state.
