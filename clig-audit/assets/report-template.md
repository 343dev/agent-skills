# CLIG Audit: <project>

## Scope and method

- **Project / revision:** <path, revision, initial working-tree state>
- **Environment:** <platform, runtime/framework versions, relevant constraints>
- **Scope:** <entry points, commands, shared paths, sampling boundaries>
- **CLIG baseline:** <Revision, source URL, and retrieval date from clig-source.md. Evaluated offline, without live-site comparison.>
- **Audit date:** <Date of this audit, distinct from the snapshot retrieval date>
- **Method:** <source tracing, dependency inspection, runtime probes, existing tests>

### CLI map

| Entry point / command family | Parser / registration | Handler and shared behavior |
| --- | --- | --- |
| <command> | <file:symbol> | <output, errors, configuration, lifecycle locations> |

### Verification performed

| Check | Command or source path | Conditions | Result |
| --- | --- | --- | --- |
| <check> | <invocation or traced symbols> | <cwd, relevant env, TTY/pipe, fixtures> | <stdout/stderr/status or source conclusion> |

### Limitations

<Unverified applicable areas, reasons, and necessary checks. Separate tool/environment failures from application behavior. Omit inapplicable areas. Do not count hypotheses as findings.>

## Findings

### <CLIG section or CLI aspect>

#### CLI-001: <Title>

- **Severity:** <critical | major | minor | suggestion>
- **Type:** <discrepancy | improvement>
- **CLIG recommendation:** <Verified quotation or faithful paraphrase, section link, conditions, and project-policy trade-offs.>
- **Location:** <Repository-relative file:line-range and symbol. For shared causes, list commands and related locations. Without line numbers, use the narrowest verified symbol/region.>
- **Current behavior:** <What happens now and under which inputs/environment.>
- **Evidence:** <Source trace or executed command/test, labeled static or runtime. Include concise observed stdout, stderr, and CLI exit status where relevant.>
- **Issue:** <Concrete user/automation impact and reasons for severity and discrepancy/improvement classification.>
- **Recommended fix:** <Smallest root-cause correction and intended outcome.>
- **Implementation guidance:** <Existing integration point, verified library API or algorithm, edge cases, regression checks, and interface/script effects. No applied patch.>

<Repeat unique findings by theme. Without findings, replace placeholders with an explicit statement of no confirmed findings within examined scope.>

## Summary

| Severity | Count |
| --- | ---: |
| critical | <count> |
| major | <count> |
| minor | <count> |
| suggestion | <count> |
| **Total** | **<count>** |

- **Classification:** <number of discrepancies and optional improvements>
- **Most significant issues:** <finding IDs and consequences, or none>
- **Overall alignment:** <Qualitative assessment within verified coverage and material uncertainty. No unsupported compliance percentage.>

## Recommended order of fixes

1. **<finding ID: title>**: <Priority by data risk, usability, compatibility, script effects, or fix dependency.>
2. **<finding ID: title>**: <Rationale.>

<Reference every finding once. Put optional improvements separately at the end where appropriate. Without findings, explicitly state no recommended fixes from this audit.>
