---
name: reviewable-commits
description: >
  Plan, split, stage, create, or review Git commits for the current task. Use also to organize changes or commit history.
  Define small, independently reviewable commits in dependency order. Preserve review history. Separate plans from permission to change the repository.
---

# Reviewable commits

Make the smallest coherent commits that a human can review independently.
Each commit must remain valid relative to its parent.

## 1. Select mode and scope

| Mode | Action and completion criterion |
| --- | --- |
| Review | Examine changes or commits. Report locations, consequences, and recommendations without changes. |
| Plan | Propose boundaries and dependency order. Assign every intended change to exactly one commit. Leave files, index, and history unchanged. |
| Execute | Stage or commit only authorized changes. Validate and report the results. |

This skill grants no permission to change the repository.
A staging-only request permits no commits.
A commit request permits no push or history rewrite.
If authorization is unclear, present a plan before you ask for permission.
If permission covers only commit organization or creation, ask before file changes.

Identify the task changes or commit range from the request and conversation.
Distinguish prerequisites, requested behavior, corrections, and abandoned experiments.
Confirm the remaining work against repository evidence.
Exclude unrelated user changes.
Before inclusion, ask about ambiguous changes.

## 2. Examine the repository

Read repository instructions and the current state:

```bash
git status --short
git diff --stat
git diff
git diff --cached
git log --oneline -12
```

Read relevant untracked files separately: `git diff` omits them.
As necessary, examine affected code, tests, and configuration for dependencies.
For existing commits, examine the full requested range and its parent, not only recent history.

Before execution, record HEAD and staged changes.
Existing staged changes do not authorize their inclusion in a commit.
If unrelated staged changes prevent a scoped commit, ask before changes to their staging.
Use explicit commit-message instructions or infer conventions from configuration and history.

## 3. Define boundaries

Split by purpose, not file, directory, architectural layer, or message type.
Order prerequisites before dependents.
Each commit must:

- Have a purpose that fits one sentence.
- Make sense relative to its parent.
- Include the implementation, contracts, and tests for its purpose.
- Compile and satisfy relevant checks without a future commit.
- Exclude unrelated changes and abandoned experiments.

Assign every intended change to exactly one commit.
List excluded work separately.
Commit count follows these boundaries, not a target.

### Independent validity

Prefer separate commits for independent purposes that remain valid after separation.
Combine changes when separation creates incomplete, misleading, or broken states, even within one file.
Use selective staging for independent changes in the same file.

Apply these review and bisect tests:

> Can a reviewer evaluate this change against its parent without assuming a future fix?

> If this commit introduces a regression, does its diff identify a coherent change to investigate?

Separate prerequisites only when they remain valid without dependents.
Examples include behavior-preserving refactors and reusable test infrastructure.
Multiple consumers can justify a shared prerequisite, but independent validity remains necessary.

Usually, keep signature changes with necessary caller updates.
Apply this atomicity rule to types, schemas, migrations, generated artifacts, and lockfiles.

```text
refactor(player): isolate playback state
feat(player): persist playback queue
```

This split requires an independently valid refactor that preserves behavior.

### Tests

Keep tests with the behavior they define or validate.
Separate independently useful tests, such as coverage for existing behavior.
Keep failing regression tests with their fixes unless the user explicitly approves separate failing commits.
For that exception, document CI and bisect consequences.
Distinguish baseline failures from new failures.
Do not introduce failures solely to reduce commit size.

### Corrections and history

For committed implementations, add corrections as new commits by default.
For uncommitted work, split final changes by purpose without reconstruction of intermediate mistakes.
A correction to existing behavior can be an independent fix.
Never recreate a defective version solely for a later corrective commit.

Keep review responses, even small fixes, as separate commits until the user requests history changes.
Amend, squash, rebase, or apply fixups only with explicit permission to rewrite the relevant history.
A code-cleanup request grants no such permission.

## 4. Present the plan

For review, report findings and stop without execution.
For plan or execute mode, list commits oldest first with:

- Message and purpose.
- Files or selected changes.
- Dependencies.
- Role: prerequisite, implementation, independent change, or correction.
- Relevant validation.

Describe intent in messages.
Add a body only for context absent from the subject and diff.
Explain exclusions.
In plan mode, stop.
In execute mode, continue only within authorization.

## 5. Execute

For an authorized history rewrite, use a range-specific plan instead of the new-commit procedure.
First preserve a recoverable reference to the original history.

For each new commit:

1. Stage planned changes with explicit paths or selective staging.
2. Examine the complete staged diff, with pre-existing staged changes included.
3. Examine the candidate state for missing dependencies and unintended content.
4. Where practical, run relevant validation against that state.
5. With user authorization, create the commit.
6. Examine the commit and remaining changes before the next commit.

```bash
git diff --cached --stat
git diff --cached
git diff --cached --check
```

Use `git add -p` where available, or apply an explicit patch to the index.
Whole-file staging includes all unstaged changes in that file.
Before `git add .` or `git add -A`, confirm that every included change belongs to this commit.

If unstaged work can hide missing dependencies, validate the staged snapshot or committed tree in isolation.
Tests of the working tree alone do not establish intermediate validity.
If isolation is impractical, examine dependencies and report untested states.
Find validation commands in configuration: focused tests, type checks, lint, or builds.
Resolve new boundary or implementation failures before the next commit.

After each commit:

```bash
git show --stat --oneline HEAD
git show HEAD
git status --short
```

If a hook changes files or a commit fails, examine HEAD, index, and working tree before you try again.
Identify the cause.
Re-examine any changed candidate diff.
Stop at completion or a blocker that requires user input.

### Safety

- Preserve unrelated files and their staged or unstaged state, without destructive resets, restores, or cleanup.
- Exclude secrets, credentials, debug artifacts, and unrelated changes.
- Run hooks normally unless the user explicitly requests a bypass.
- Pause for unresolved conflicts or unexpected Git operations in progress.

## 6. Validate and report

Examine the full final sequence oldest first.
Confirm each purpose and dependency order.
Compare remaining files and staged changes with the recorded initial state.
Account for all intended changes.
Preserve unrelated work.
Where practical, run final validation.

Report briefly:

- Commit hashes and subjects, or staged changes for staging-only requests.
- Reasons for boundaries.
- Work left uncommitted.
- Executed checks and untested intermediate states.
- Blockers, baseline failures, and approved exceptions.

Separate completed actions, recommendations, and unverified assumptions.
