# Risk checks

Use the rows that apply to the affected path. Use project contracts and evidence to decide if a concern is a finding.

| Area | Checks |
| --- | --- |
| Correctness | Examine empty, missing, invalid, and boundary inputs. Examine numeric and time limits, state transitions, business rules, user behavior, and accessibility. |
| Reliability | Examine partial failures, timeouts, retries, idempotency, cancellation, cleanup, and recovery. Examine transactions, concurrency, deployment failures, and observability for serious failures. |
| Security | Use the defensive checks below for changes to trust boundaries, dependencies, or security configuration. |
| Contracts | Trace affected API and schema consumers, persisted and cached data, in-flight jobs and messages, and configuration. Assess migrations and version skew under the supported rollout model. Honor intentional breaks and project policy. Do not require legacy support by default. |
| Performance | Examine hot paths, queries, I/O, allocations, and resource limits at supported loads. Use operation counts, measurements, a resource bound, or a budget violation as evidence. Do not assume scale or demand micro-optimizations. |
| Maintainability | Examine integration, ownership, duplicate business rules, unnecessary abstractions, misleading names or comments, and stale documentation. Name the concrete burden. A design principle alone does not establish a defect. |

## Defensive security checks

Identify the actor, trust boundary, and input or state that the actor controls. Trace the relevant data through validation and transformations to the sensitive operation. Identify the control, necessary privileges or configuration, and affected asset. Examine authentication separately from authorization. Include resource ownership and tenant scope where applicable.

Examine relevant sessions, queries, file or command operations, rendering, integrations, secrets, cryptographic APIs, configuration, logging, and workflow controls. Look for controls that the change removes or circumvents. Treat risky APIs and scanner matches as leads. Use primary documentation for the installed version or ask a specialist if a guarantee is unclear. Do not invent cryptographic requirements or add unrelated hardening.

Use static evidence or defensive tests of the control. Do not develop exploits or reproduce attacks. Report the failed control, its effect, and the correction. Read `references/calibration.md` when evidence or classification is unclear.
