---
name: reviewable-commits
description: >-
  Organize changes into Git commits that reviewers can assess one at a time.
  Use when the user asks for a commit plan, a split of mixed changes, selective staging,
  new commits, or a review or reorganization of a commit series.
---

# Reviewable commits

## 1. Choose the action

| User request | Action |
| --- | --- |
| Review changes or commits | Report findings with locations, effects, and recommended changes. Stop after the report. |
| Propose a commit split | Give the plan. Stop after the plan. |
| Stage changes only | Stage the authorized changes. Do not create a commit. |
| Create commits | Stage and commit the authorized changes. |
| Rewrite commits | Proceed only if the user explicitly authorizes a rewrite of the relevant range. |

For review and plan requests, leave files, the index, and history unchanged.
In a plan, list the proposed checks. Run them only if the user requests validation.
In either mode, run a validation command that can write files only in an isolated copy outside the repository.

Permission to create commits does not permit a push, an amend, a squash, or a rebase.
Use fixup commits only with explicit permission to rewrite the relevant history. A cleanup request does not give that permission.
Permission to organize or commit changes does not permit edits to project files.
If permission is unclear, show the plan before you ask for it.

## 2. Examine the repository

Read the repository instructions. Identify the task scope from the request and the conversation.

```bash
git --no-optional-locks status
git -c diff.autoRefreshIndex=false diff
git diff --cached
```

Read relevant untracked files separately. `git diff` does not show them.
Read the affected code, tests, and configuration for dependencies when necessary.
For existing commits, examine the full requested range and its base.
Review each commit against its parent.

Compare the work described in the conversation with the current diffs, status, and relevant history.
Separate task changes from unrelated changes and abandoned experiments.
Identify prerequisites, changes to requested behavior, and corrections.
If a change has an unclear purpose or scope, ask before you include it.

## 3. Plan the commits

Split by purpose. Do not split by file, layer, or a target number of commits.
Put prerequisites before the commits that use them.
Give each commit one purpose that fits in one sentence.
Assign each intended change to exactly one commit.

A reviewer must be able to assess each commit against its parent without a future fix.
A regression in that commit must point to one coherent change for investigation.
Each commit must build and pass the relevant checks without changes from a later commit.

Keep necessary contracts and caller updates with the implementation.
Apply the same rule to types, schemas, migrations, generated files, and lockfiles.
Separate a refactor or shared test infrastructure only if it is valid on its own. A separate refactor must preserve behavior.

Keep tests with the change that adds or fixes the behavior. Tests for existing behavior can stand alone.
Keep a failing regression test with its fix unless the user explicitly approves a separate failing commit.
For that exception, state the effects on CI and `git bisect`.

Use the final uncommitted changes. Do not recreate intermediate defects.
Add fixes to committed work and responses to review as new commits by default.

For a plan or execution request, list commits in order, oldest first. For each commit, give:

- The subject and purpose.
- The files or selected changes.
- The role (prerequisite, implementation, independent change, or correction) and dependencies.
- The checks for that commit.

If staged changes belong to the plan, put their commits first when the dependency order permits.
If the index then blocks the first commit, state that the plan needs permission to change the staging.
List exclusions separately.

Obey explicit instructions for commit messages.
If there are no instructions, use the conventions in configuration and recent history.
State the intent in the subject. Add a body only for context that the subject and diff do not give.

## 4. Execute

Before the first change to the repository, record HEAD, repository status, and the complete staged diff.
If there is no initial commit, record that state instead of a HEAD hash.

If you find unresolved conflicts or an unexpected Git operation in progress, stop before you change the repository.
Preserve unrelated files and their staged or unstaged state. Do not use destructive resets, restores, or cleanup.
Exclude secrets, credentials, debug files, and unrelated changes.
Run hooks unless the user explicitly permits a bypass.

For an authorized history rewrite, make a plan for the exact range.
Save a recoverable reference to the original history before the rewrite.
Use that plan instead of the procedure for new commits.

Use explicit paths for whole files. Do not use `git add .` or `git add -A`.
A whole-file stage includes all unstaged changes in that file.
For part of a file, use `git add -p`. If a hunk contains mixed changes, edit it or apply an explicit patch with `git apply --cached`.

For staging only, stage the authorized changes. Compare the final index with the initial index.
Make sure that only the authorized changes entered the index. Report the staged changes and stop.

For each new commit:

1. If the index contains changes outside this commit, stop before you change the index. Ask how to proceed.
2. Stage the planned changes.
3. Review the full staged diff. Make sure that all staged changes belong to this commit.
4. Run the staged whitespace check. Run the relevant checks from the project configuration where practical. Use the snapshot rules below.
5. Resolve new failures before you commit. If a check changes the index, review the staged diff again before you commit.
6. Compare the new commit with the planned changes. If the commit differs from the plan, stop and report the difference.
7. Examine the remaining changes before you start the next commit.

```bash
git diff --cached
git diff --cached --check
```

If unstaged or untracked files can affect a check, run it on an isolated copy of the staged snapshot.
If the tracked files are sufficient for validation, export the index with `git checkout-index --all --prefix=<tmpdir>/`.
Use a new empty directory outside the repository for `<tmpdir>`. Do not use `git stash` for isolation.

If isolation is not practical, examine dependencies. Report which checks ran only on the working tree.
If you do not run a check on the staged snapshot, report that check as unverified for the snapshot.
Distinguish baseline failures from new failures.

If a hook changes files or the index, examine HEAD, the index, and the working tree. Do the same if a commit fails.
Identify the cause and review the staged diff again before a retry.

## 5. Report the result

For commits, examine the final sequence in order, oldest first. Confirm its purposes and dependency order.
Compare the remaining files and staged changes with the initial state. Account for each intended change.
Run final checks where practical.

Report the commit hashes and subjects, or the staged changes for a staging-only request.
Give the reasons for the split and list the work that remains uncommitted.
List the checks you did and the commit snapshots without checks.
State blockers, baseline failures, approved exceptions, and unverified assumptions separately from completed work.
