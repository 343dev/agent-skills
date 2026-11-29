# CLIG audit

Add the project name to the title. Replace the field instructions with audit results. Keep the section and field names. Use the same finding ID throughout the report.

## Scope and method

- **Project / revision:** Give the path, revision, and initial working-tree state.
- **Environment:** Give the platform, runtime and framework versions, and relevant constraints.
- **Scope:** Identify the entry points, commands, shared paths, and test sample limits.
- **CLIG baseline:** Give the pinned revision, source URL, and retrieval date if available. List the sections read. State that the audit used the local text without comparison with the live site. If the baseline is incomplete, identify the absent parts. If there is no CLI, state that no baseline is necessary.
- **Audit date:** Give the date of this audit separately from the retrieval date.
- **Method:** Identify the audit methods: source traces, dependency inspection, runtime probes, or tests.

### CLI map

| Entry point / command family | Parser / registration | Handler and shared behavior |
| --- | --- | --- |

### Verification performed

| Check | Command or source path | Conditions | Result |
| --- | --- | --- | --- |

### Limitations

List applicable areas that lack verification. Give the reason and the necessary verification for each area.
Distinguish tool or environment failures from CLI behavior.
If all applicable areas have verification, state that there are no known verification gaps.
In Scope, identify excluded CLIG sections and state why they do not apply.
If no CLI exists in scope, state that limit and omit the empty CLI map and verification tables.

## Findings

If there are no confirmed findings, state that there are no confirmed findings in the examined scope. Do not claim full compliance.
If there are findings, add a heading for each group. Add the following fields under a heading with a unique ID and title for each finding:

- **Severity:** Give `critical`, `major`, `minor`, or `suggestion`.
- **Type:** Give `discrepancy` or `improvement`.
- **CLIG recommendation:** Cite the pinned section. Quote it accurately or paraphrase it. Use only anchors that you can confirm. Include conditions, exceptions, and relevant project trade-offs.
- **Location:** Give repository-relative paths, line ranges, and symbols. If line numbers are unavailable, give the narrowest verified symbol or region.
- **Current behavior:** Describe the result and the conditions that cause it. List affected commands for shared causes.
- **Evidence:** Label the evidence as static or runtime. Give the source trace or invocation. Include relevant stdout, stderr, and exit status for runtime evidence.
- **Issue:** Give the effect on users or scripts. Explain the severity and type.
- **Recommended fix:** Give the correction and the intended result.
- **Implementation guidance:** Name the integration point. Give the verified API or algorithm, edge cases, regression tests, and effects on interfaces or scripts.

## Summary

Complete the count table. Count each finding once. Use zero where necessary.

| Severity | Count |
| --- | ---: |
| critical | |
| major | |
| minor | |
| suggestion | |
| **Total** | |
- **Classification:** State the number of discrepancies and optional improvements separately.
- **Most significant issues:** Give the IDs and effects. Use `None` if the audit has no findings.
- **Overall alignment:** Describe alignment with CLIG within the verified scope. State material uncertainty. Do not give a compliance percentage.

## Recommended order of fixes

List each finding ID once in the recommended order. Explain each priority by data risk, usability, compatibility, effects on scripts, or fix dependencies.
List optional improvements separately at the end when applicable.
If there are no findings, state that the audit recommends no fixes.
