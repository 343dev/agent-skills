---
name: clig-audit
description: Audit an existing CLI against the Command Line Interface Guidelines. Produce an evidence-based Markdown report without code changes.
disable-model-invocation: true
---

# CLIG audit

Audit against the complete local CLIG snapshot.
The guidelines require no network access.
Deliver only a Markdown report with recommendations, not implemented fixes.

## 1. Establish scope

Use the requested project, commands, and report path.
Default to the current project and root `clig-audit-report.md`.
If that file exists, choose an unused numeric suffix.
For multiple independent applications with an unclear target, ask for clarification.

Read project instructions, manifests, and launch/test documentation.
Record available revision, initial working-tree state, platform, and limitations.
Keep source, tests, configuration, dependencies, lockfiles, Git state, and pre-existing changes unchanged.
Run temporary probes/builds outside the working tree or in an isolated copy.

Map entry point → parser → hooks → handler → output/error/exit.
Include every public command registration and shared or divergent paths:

- Flags, framework, and version.
- Handlers and output/error wrappers.
- Configuration loading, prompts, lifecycle, and tests.
- Shell wrappers and child processes.

Separate CLI behavior from full-screen TUI internals, which CLIG excludes.
If no CLI exists, report that limitation without invented findings.

## 2. Read recommendations

Resolve skill links relative to this directory, not the audited project.

1. Read [source provenance and contents](references/clig-source.md).
2. Read Introduction, Philosophy, and the Guidelines preamble in the [complete local source](references/clig.md).
3. Read every applicable section in full, with examples, qualifications, and exceptions.
   Use the contents index.
   Continue reads after truncated output.

Use the snapshot as authoritative, not the checklist.
Compare every finding with its recommendation in the local text.
Record pinned revision and retrieval date from the provenance file, separately from audit date.
Cite section names and pinned source without invented quotations or anchors.
Canonical https://clig.dev links are optional, not retrieval dependencies.

During audits, omit CLIG freshness checks, CLIG retrieval, and external media/further-reading access.
Refresh only on an explicit skill-update request, through the provenance instructions.
If files are missing or unreadable, disclose incomplete installation instead of substitution from memory or network.

CLIG is guidance, not a mandatory standard.
The Basics establishes essentials.
Other sections contain improvements and qualifications.
Separate clear discrepancies, optional improvements, and justified project trade-offs.
Rate consequences, not quotation strength.

Completion: record the baseline revision and applicable sections read, or explicitly disclose incomplete installation.

## 3. Trace behavior

Use the [audit checklist](references/checklist.md) as an investigation map, not automatic violations.
Investigate every applicable aspect.
Track examined, unverified, and inapplicable areas in notes.
Report applicable verification gaps as limitations and omit inapplicable areas.

For each candidate, trace a reachable public-entry execution path to its outcome.
Use searches for navigation, not proof.
Examine hooks, middleware, catches/finally blocks, logger transports, library settings, TTY branches, and child-process status propagation.
Use semantic definitions/references/types, installed dependency source, or version-specific documentation as necessary.
Missing local code does not exclude framework/runtime behavior.

Examine all public command registrations.
For shared implementations, you can use representative command tests.
Investigate overrides, destructive actions, and divergent error paths separately.
Disclose sampling boundaries without claims of exhaustive coverage.

### Safe execution

If feasible and useful, use existing tests and narrow reproducible invocations.
First examine startup/test scripts: even `--help`, installs, or tests can write files, use networks, or start services.

- Use temporary fixtures, isolated HOME/XDG/config/cache locations, and dummy credentials.
  Build artifacts in an isolated copy.
- Do not use real resources, install/update software, transmit telemetry, or execute destructive actions merely for reproduction.
  Use mocks or local sandboxes, otherwise source evidence with explicit limitations.
- Capture stdout, stderr, and CLI exit status separately from pipeline consumer, timeout, and shell wrapper status.
- Compare TTY, redirection, closed stdin/EOF, and pipes where relevant.
  Use a PTY for terminal tests: ordinary tool runners usually are not terminals.
- Limit time and output.
  Signal only probe-created processes/groups.
  Examine child termination and temporary-resource cleanup.
- Record command, cwd, environment/TTY conditions, outcome, and observations.
  Redact secrets from report evidence.

Completion: every applicable aspect has a result or explicit verification gap.
Each candidate requires a proven path or observation with reproduction conditions.
Inability to run the CLI is not itself a finding.

## 4. Filter and prioritize

Keep findings only with concrete location, proven behavior, applicable recommendation, and explainable user/automation impact.
Unambiguous static paths suffice, but do not describe them as runtime observations.
Keep hypotheses in limitations, without severity or finding counts.
Combine one root cause into one finding with affected commands, without repetition across themes.

Do not replace functional parsers/frameworks, rename interfaces, or recommend refactors for taste alone.
Missing JSON, progress bars, man pages, `.env`, or custom signal handlers is not universally a defect.

Classify type separately from severity:

- Discrepancy: confirmed clear mismatch with applicable guidance.
- Improvement: optional concrete benefit, normally severity `suggestion`.

Use this skill-specific scale, not a scale attributed to CLIG:

| Severity | Meaning |
| --- | --- |
| critical | Confirmed path to substantial data loss/corruption, dangerous unintended action, or serious secret exposure. State conditions and scope. A flag named `password` alone is insufficient evidence. |
| major | Substantial failure of normal workflows, scripts/CI, or result correctness. Examples: success on failure, contaminated machine-readable stdout, mandatory prompts without non-interactive operation. |
| minor | Confirmed local usability/discoverability defect with a reasonable workaround and no primary-workflow failure. |
| suggestion | Useful optional improvement without a proven substantial defect. |

Recommend the smallest architecture-compatible correction to the cause.
Name a relevant handler/helper or verified installed-library API, expected behavior, and regression checks.
For unverified APIs, describe the algorithm instead of invented calls.
Explain interface/script effects and project compatibility policy trade-offs with CLIG, without imposed compatibility layers.

Completion: each unique finding includes verified evidence, applicability, calibrated severity, and an actionable correction.

## 5. Report

Use the [report template](assets/report-template.md), with every finding field, evidence, and confirmation conditions.
Write in English unless the user requests another report language.
Preserve field names.

Group by CLIG section or CLI aspect, then severity within groups.
Remove empty sections and placeholders.
Include scope, source, CLI map, executed checks, and limitations.
Without findings, explicitly state no confirmed findings within examined scope, not full compliance.

End with `Summary` and `Recommended order of fixes`.
Count unique findings in all four severities, with zeroes where applicable.
Separate optional improvements.
Assess alignment qualitatively within verified coverage, without invented compliance percentages.
Explain order by data risk, usability, compatibility, script effects, and fix dependencies.

Validate file/line references, totals, and finding IDs in fix order.
Compare working-tree state with the initial record.
The report must be the only intended persistent audit change.
Disclose unexpected artifacts without concealment or automatic reversal.
Return the report path and short summary, not a patch.
