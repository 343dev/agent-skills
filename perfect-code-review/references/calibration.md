# Finding calibration

Use these examples when evidence or classification is unclear. They guide decisions, not finding quotas or universal severity. Examples are not review evidence.

## 1. Counterevidence removes an apparent input bug

A changed handler indexes the first item without a local emptiness check. Registration, callers, validation, and collection type show that every reachable call passes through a validator requiring an item. The change preserves that path.

**Decision:** Discard the candidate. The lack of a local check does not prove a reachable failure. Do not keep a non-blocking "defensive programming" comment about imagined future callers. If the change adds another entry point that bypasses validation, trace that new path.

## 2. A passing test does not remove an authorization defect

A new invoice lookup uses a caller-controlled identifier after authentication. The query, middleware, shared repository, and response filtering impose no tenant restriction. An authenticated user can request another tenant's invoice. Tests mock data for the current tenant only.

**Decision:** Report one **High | blocking | confidence: high** finding for cross-tenant disclosure. Explain actor control, the missing ownership check, and the exposed information. Prefer ownership enforcement before data return and a cross-tenant regression test. The misleading mock supports the finding.

Do not report a duplicate "missing security test" finding. A live attack is not necessary to establish this path.

## 3. Separate severity from confidence

A deployment migration rewrites a table. Code and production topology show an exclusive lock can block essential writes, despite documentation that traffic continues during migrations. Installed-version documentation confirms the lock mode, production duration data is unavailable.

**Decision:** A **High | blocking | confidence: medium** finding can be valid if table-size and work estimates support a substantial write outage. State the unmeasured duration and the evidence that will resolve it. If supported data volumes are unknown and nothing shows a meaningful interruption, ask for deployment or size evidence. Use **COMMENT** instead of inventing an outage. A database keyword alone does not prove a performance defect.

## 4. Tests are risk evidence, not a file-count rule

An internal rename preserves behavior. Existing tests cover its callers.
No mandatory policy requires more tests, and the change adds no test file.

**Decision:** Do not report a missing-test finding. Existing coverage can be sufficient.

A change adds retry-after-timeout behavior to a payment operation. Tests cannot establish if a request that succeeded remotely retries safely. First examine the provider's idempotency guarantee and request-key lifecycle. If retries can create duplicate operations, report that defect.
Recommend a regression test.

If the implementation is sound but important failure behavior remains unverifiable, explain that exact test gap and its risk. A blocking test-gap finding needs more than "add edge cases."

## 5. A convention is not a preference, and neither is automatically High

A repository requires a changelog entry for public command renames. The change renames a command but omits the entry. The rule applies and no automated check covers it.

**Decision:** A **Low | blocking | confidence: high** convention finding can be valid. Cite the rule and the effect on release information. Do not call it personal taste or raise its severity to justify blocking. If CI reports this exact omission, report the mandatory failure once under checks.

A preference for a different local variable name, without ambiguity or an applicable rule, is not an actionable defect. Omit it unless the user requested preferences.

## 6. A changed causal path is needed for pre-existing behavior

An old parser mishandles one input. The change edits nearby comments and does not affect that path.

**Decision:** Omit the parser bug from this review. If the change instead routes newly supported inputs through that parser, show the new call path. Report the newly activated failure at the changed call site and cite the parser as supporting context.

## 7. Reports with and without findings

A patch adds a release job. The job ignores archive errors and reports success even when the release archive is absent. The repository requires a valid archive before release.

```text
Verdict: REQUEST CHANGES
Scope: Supplied release job patch and archive contract.
Findings:
- [High | blocking | confidence: high] Release can succeed without an archive: release.py:41
  The release job ignores archive errors. A failed archive operation leaves no artifact but still marks the release complete. Return the archive error before the job marks the release complete.
Checks: Static inspection only.
```

For a patch with a changed authorization call, middleware is unavailable, and you cannot establish the enforced policy:

```text
Verdict: COMMENT
Scope: Supplied patch. Shared middleware unavailable.
Findings: No actionable findings.
Checks: Static inspection only.
Limitations / questions: Does the shared middleware enforce resource ownership
for this route? Its implementation or contract is needed to assess access safety.
```

The second report does not recommend approval or claim an authorization bypass. Do not hide material missing evidence under a confident verdict.

Read `references/risk-checks.md` when a decision above depends on a contract or control.
