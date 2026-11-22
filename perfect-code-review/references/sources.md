# Sources and design rationale

Read this file to explain, audit, or update the method, not for routine reviews. Links point to original publishers. This skill combines sources, they do not prescribe its exact workflow or classifications.

## Primary engineering sources

### Google Engineering Practices

We consulted all six sections of the complete [reviewer guide](https://google.github.io/eng-practices/review/reviewer/):

- [The Standard of Code Review](https://google.github.io/eng-practices/review/reviewer/standard.html): improve code health, use evidence over preference, use documented style authority, accept sound designs, and resolve disagreements.
- [What to look for](https://google.github.io/eng-practices/review/reviewer/looking-for.html): review design, function, complexity, tests, naming, comments, style, docs, relevant lines, and system context. Tests must detect broken behavior. Specialist review and scoped approval are valid.
- [Navigating a change](https://google.github.io/eng-practices/review/reviewer/navigate.html): understand purpose, examine design and primary implementation first, raise major problems early, then review other files logically.
- [Speed](https://google.github.io/eng-practices/review/reviewer/speed.html): respond promptly, give early feedback, and do not delay for optional comments or reduce quality.
- [Comments](https://google.github.io/eng-practices/review/reviewer/comments.html): give respectful, code-focused reasons, separate necessary changes from suggestions and respect author autonomy.
- [Handling pushback](https://google.github.io/eng-practices/review/reviewer/pushback.html): reconsider evidence, withdraw wrong findings, preserve justified requirements, and resolve disagreements.

[Small changes](https://google.github.io/eng-practices/review/developer/small-cls.html) supports focused, self-contained changes with related tests, separate unrelated refactors to ease review and rollback. Size is not line count alone.

### GitLab

[Code Review Guidelines](https://docs.gitlab.com/development/code_review/): assess necessity, intent, solution, code health, architecture, tests, performance, reliability, observability, security, docs, deployment, and compatibility. Review your change, keep it focused, involve experts, mark optional suggestions, and maintain progress.

This skill separates solution- and system-level attention and does not assume an AI can merge. GitLab-specific roles, labels, deployment limits, line targets, service objectives, and upgrade guarantees are not general rules. Judge compatibility by the project's contracts and deployment policy.

### Microsoft Engineering Fundamentals Playbook

- [Reviewer Guidance](https://microsoft.github.io/code-with-engineering-playbook/code-reviews/process-guidance/reviewer-guidance/): assess function, architecture, tests, context, and scope, read logically, explain comments considerately, and review design before code quality.
- [Code Review Process Guidance](https://microsoft.github.io/code-with-engineering-playbook/code-reviews/process-guidance/): focus changes, review promptly, and automate mechanical checks.

This skill treats heuristic complexity signals, such as argument counts, as leads, not defects. It asks when facts remain uncertain, states verified defects directly, and does not mechanically prefer questions.

### OWASP

[Secure Code Review Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Code_Review_Cheat_Sheet.html): distinguish baseline audits from diff review, trace changed controls, trust boundaries, integrations, attack vectors, sources, transformations, and sinks. Examine business logic and authorization, validate tool leads, and report evidence and impact.

This skill uses diff review, not the full audit checklist. Validate algorithms and framework guarantees against primary documentation for the actual use. General security advice can be unsuitable for some cases. The evidence gate also applies data-flow reasoning to other behavior defects.

## Feedback and priority models

### Conventional Comments

[Conventional Comments](https://conventionalcomments.org/) distinguishes issues, suggestions, questions, notes, and blocking status, and allows adapted labels. This skill uses fewer labels and separate classifications. It requires no praise, a no-findings review can include sincere optional feedback.

### Daniil Bastrich: PERFECT

[The PERFECT Code Review: How to Reduce Cognitive Load While Improving Quality](https://bastrich.tech/perfect-code-review/) orders attention contextually.
Its order is Purpose and Edge Cases, Reliability, Form, Evidence, Clarity, then Taste.

Deliberate adaptations:

- **Early design, risk-driven depth:** Google puts design analysis early. PERFECT guides attention, not phase order, high-risk authorization needs immediate security analysis.
- **Separate reliability, security, performance, and contracts:** PERFECT groups performance and security under Reliability. This skill separates them by evidence and trigger, and includes failure and operational behavior.
- **Evidence throughout:** Tests and CI support all phases. Successful tests do not prove contracts. Attribute failures instead of blaming the change automatically.
- Enforced invariants defeat speculation: PERFECT advises resolution of some dangerous states called "impossible".
  This skill requires a concrete change-introduced gap or violation before a fragility finding.
  Hypothetical misuse causes false positives.
- **Scoped approval is valid:** PERFECT criticizes bare LGTM and limits reviewer responsibility. Google and GitLab recognize reviewer responsibility and approval. This skill gives scoped, evidence-backed advice, humans and domain owners keep merge responsibility.

## Operational policies added for AI reviewers

Sources support context, evidence, clear feedback, and reconsideration, not this exact AI protocol. These are explicit synthesis:

- Adversarial verification: seek counterevidence and discard defeated candidates.
- Require causality and reachability for behavior defects, evidence of a rule or burden for other defects.
- Rate severity, merge impact, and confidence separately. Suppress speculative or minor uncertain findings, deduplicate root causes, and set no finding quota.
- Track revision scope, report tool results truthfully, protect review-content trust boundaries, and use non-mutating or sandboxed execution safeguards.
- Use three verdicts. Separate blockers from missing evidence. AI advice is not remote approval or proof of correctness.

## Trade-offs resolved

- **Tests:** Google expects tests for behavior changes and refactors, Microsoft rejects adding them later. This skill keeps related tests with changes and follows project policy, but does not always block absent tests. A blocking gap must show meaningful unverified risk or cite a mandatory rule. This deliberately relaxes those defaults, it does not quote them.
- **Progress and code health:** Optional polish must not delay useful work. Unrelated benefits or vague future promises do not excuse substantial defects. Report concrete maintainability damage even without runtime failure.
- **Precision and recall:** Omission of low-confidence findings can miss real issues. State material unknowns as focused questions and give an incomplete verdict, do not call them defects or assume safety.
- **Speed and verification:** Give early notice of major blockers after counterchecks. State unfinished scope. Omit unrelated audits and repeated automation.
- **Portability and invocation control:** This method supports different agents and explicit user invocation. `disable-model-invocation: true` expresses this on supporting hosts, it is not in the base Agent Skills specification. Use host controls for manual-only invocation.

## Updating this skill

Before you change an attributed principle, re-read its linked sections with qualifications and disagreements. Label new AI policy as synthesis. Do not make routine reviewers retrieve all sources or add repository-specific rules without stating scope.
