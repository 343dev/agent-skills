---
name: frontend-architecture
description: Explicitly invoke to design or review frontend architecture, assess risks, decide boundaries and state ownership, compare approaches, or plan an architectural refactor.
disable-model-invocation: true
---

# Frontend architecture

Manage change cost, not abstraction count.

## Work approach

Choose **design** for new architecture or comparisons. **review** for existing design or implementation. Before a refactor, reconstruct affected architecture. Set depth to the decision, not the whole application. Change no files unless asked to implement.

In an existing codebase, treat conventions and boundaries as constraints. Change them only when evidence shows material architectural harm. Prefer a sufficient solution in the existing idiom. Use this sequence. Revisit earlier decisions if later evidence conflicts:

```text
problem → constraints → expected lifetime and change profile
→ expensive-to-reverse decisions → quality attributes
→ responsibilities → ownership → boundaries and contracts
→ dependency topology → data and lifecycle ownership
→ communication topology → plausible variation
→ simplest adequate mechanism → technology/framework mapping
→ trade-offs and consequences
```

Use YAGNI, KISS, DRY, SOLID, GRASP and patterns as diagnostic questions, not rules. Apply relevant lenses, but do not report each as a finding.

## Design workflow

1. **Frame the actual problem.** Extract the business goal, necessary scenarios, constraints, and non-goals from user material and repository evidence. Find expected lifetime, change frequency, team size and capability, execution environments, time-to-market, cost of failure, expected reuse, and replacement cost. Identify costly-to-retrofit inputs where relevant: accessibility, offline behavior, indexability/SSR, routing, shared state, testing model, and browser/runtime compatibility.
   - Separate facts, assumptions and unknowns. Name the decision each material unknown affects. Ask only questions that can change it. If you cannot ask, state the smallest assumption or conditional alternatives. Do not invent requirements or block on low-impact unknowns.
   - **Result:** scoped problem and investment horizon. Do not assume indefinite evolution.
2. **Identify expensive choices and desired qualities.** Treat high reversal cost, blast radius, migration effort or cross-system consequences as architectural. Folder structure alone is not. Prioritize relevant qualities: readability, maintainability, extensibility/flexibility, testability, reliability, portability/reusability, performance, cohesion and controlled coupling. Use real change scenarios.

   Do not invent numerical targets.
   - **Result:** consequential decisions and quality priorities, separate from cheap local choices.
3. **Assign responsibilities and ownership.** Assign knowledge/invariants, scenario orchestration, and dependency selection/construction/wiring to cohesive owners.
   - **Result:** each unit has a semantic purpose and abstraction level. Consider independent change axes.
4. **Define boundaries and dependency topology together.** Specify participants, inputs/outputs, contract owner, invariants, failure behavior and lifecycle/order requirements. Separate runtime communication from code dependencies. Find hidden coupling and justify dependency direction.
   - **Result:** consumers can use contracts without reading implementations.
5. **Resolve data, lifecycle, and communication.** Include routing/rendering when relevant. Trace representative success, failure, navigation/disposal and stale-async-result paths.
   - **Result:** state has one source of truth, resources have release owners, and interactions have deliberate topology.
6. **Choose mechanisms for plausible change.** Assess evidence-backed change in the product's realistic direction. Start with a conditional, function, configuration or direct collaboration. Consult the mechanism map after you understand the forces.
   - **Result:** simplest sufficient mechanism with justified abstraction cost. Leave speculative functionality unimplemented.
7. **Map to technology and assess consequences.** Map responsibilities to framework idioms. Assess team capability, application/integration model, opinionatedness, ecosystem responsibility, runtime constraints, architecture freedom and replacement cost. Explain managed infrastructure and what a custom alternative returns to the team. Compare meaningful options, with the current approach included.
   - **Result:** recommendation that meets output requirements. Define contract verification before implementation tasks.

## Architecture-review workflow

1. **Establish scope and context.** Identify target, intended behavior, constraints and evidence. Read applicable instructions, design records, manifests, entry points, implementations, consumers and tests. Name unexamined areas and uncertain intent. Do not infer architecture from directory names alone.
2. **Reconstruct the system.** Trace representative scenarios from user intent through orchestration, data/infrastructure, state-to-view and teardown. Map responsibilities, owners, contracts and dependency directions. Confirm relationships with definitions/references where available. For design-only input, separate specified guarantees from untested intentions.
3. **Find change amplification.** Trace the effects of a plausible rule, UI, infrastructure or environment change. Use responsibility, dependency and abstraction lenses to find duplicated knowledge, boundary leaks, scattered policy, hidden ordering and needless cognitive load.
4. **Check ownership and containment.** Use data, lifecycle, communication and rendering lenses. Assess test dependencies and separate architecture from local code quality. Ugly internals behind stable contracts can be replaceable debt. Elegant functions with wide blast radius can signal architecture problems.
5. **Validate and prioritize recommendations.** Treat smells as leads, not proof.
   Examine callers, contracts, framework guarantees, tests, and documented trade-offs for counterevidence.
   Link each retained issue to a concrete change cost or failure consequence.
   Compare the smallest correction with broader alternatives.
   Consider the option to leave contained debt in place.

   Prioritize by impact, likelihood of relevant change/failure, blast radius and remediation cost. Rate confidence separately from impact.
6. **Deliver a bounded judgment.** Use the review output requirements below.
   For a refactor, propose incremental boundary changes, validation methods and migration consequences. Do not default to a rewrite.

**Review complete when:** you cover the agreed scope. Retained findings have evidence and counter-evidence. Proposed changes explain their benefit and cost. Missing evidence is a limitation. It is not proof of a defect.

## Decision lenses

### Change cost and economics

- What becomes expensive if the decision changes? What is the blast radius, and can you localize it?
- Does lifetime and change rate justify investment? A prototype and a long-lived product differ.
- What benefit does debt give now, what future cost does it add, and can a stable boundary contain it? Give accepted debt an owner and repayment trigger or strategy. Debt is not automatically failure.
- Treat complexity, coverage and dependency counts as indicators, not quality verdicts.

### Responsibility, cohesion, and knowledge

- What concept and abstraction level does the unit own? Are its internals cohesive, and which independent changes affect it?
- Treat SRP as semantic boundary design, not one method/action or a count of change reasons. Markup, behavior and styles can implement one cohesive responsibility. File-type separation proves nothing.
- Use **Information Expert** to place behavior near its information/invariants, except when it belongs to an independently changing responsibility. Use **Controller/use-case orchestration** across owners.
  Use **Creator** for significant construction/wiring.
  Use **Indirection/Pure Fabrication** for technical roles with concrete benefits.
  These are roles, not necessary classes or folders.
- Apply DRY to duplicated knowledge, responsibilities and business rules: must the two locations change when one rule changes?
  Similar syntax can mean different concepts.
  Different syntax can duplicate one rule. Prefer independent code to false abstraction.

### Dependencies and contracts

- What does the unit depend on? Which dependencies are intrinsic collaboration or incidental infrastructure? Does the consumer choose a concrete implementation without reason?
- Include imports, globals, browser/runtime APIs, framework assumptions, initialization/call order and implicit lifecycle phases. When worthwhile, make invalid sequences explicit in the contract or impossible through the API. Keep coupling controlled, not zero.
- Decide boundary and connection together: what crosses, in which direction, under whose contract/invariants, and with what failure behavior? Does use require hidden implementation knowledge?
- Distinguish **DIP** (principle), **DI** (external dependency supply) and **DI container** (optional wiring automation). If infrastructure must not define application policy, use an application-owned contract that it satisfies. Direct dependencies within a cohesive subsystem can be correct. Do not invert or inject everything.
- Use the Law of Demeter to investigate knowledge of collaborators' internals, not to count dots. Place behavior behind the collaborator's contract or in another owner.
- Treat browser globals and runtime APIs as dependencies. SSR or another runtime can expose weak boundaries, but is not a new product requirement.

### Data and lifecycle ownership

For each relevant state, identify **owner, readers, writers, scope, lifetime**, and survival beyond page/component destruction. Distinguish:

| Distinction | Decision |
| --- | --- |
| Source vs. Derived | Derive deterministic values by default. If you store a value independently for a concrete performance/lifecycle reason, specify synchronization/invalidation ownership and failure behavior. |
| Domain/model vs. View/presentation | With a different UI, does the value or rule still exist? Keep representation-only concerns with their view owner. Physical file separation is optional. |
| External/uncontrolled vs. Validated/trusted | Identify where parsing, validation, and normalization establish guaranteed invariants. Let consumers rely on that contract instead of repeated defensive checks everywhere. |

Treat lifecycle as resource ownership. For each external resource, identify **creator, lifetime owner, release owner and release condition**. Where relevant, trace completion, failure, and disposal:

```text
subscribe → unsubscribe
register listener → remove/abort
start request → cancel or ignore obsolete results
mount → unmount/teardown
retain resource/reference → release
```

Make subscription cleanup explicit and easy, for example through a release capability.
If uniqueness matters, define one per scope and lifetime, with cleanup. Do not assume an application-global singleton.

### Communication and rendering

Ask: **Is this shared state, notification or coordination? Is direct collaboration simpler?**

```text
persistent/shared data → state mechanism
one producer, independent consumers → observer/event mechanism
several participants coordinating a scenario → mediator/coordinator
```

Mechanisms can coexist. Keep transient events out of global state. Prefer direct collaboration to a global event bus when clearer.

When relevant, distinguish:

- Router: URL/history, route matching, navigation, and active content.
- Renderer: creation/rendering and state-to-view updates.
- Page/component lifecycle: resource creation, update, and teardown.
- Load boundaries: module/page splits and tool effects on loading.

Frameworks can combine these. Distinguish responsibilities without forcing extra layers.

### Variation and abstraction

- What is likely to vary? What evidence supports that expectation? YAGNI rejects speculative functionality, not a small justified seam. Open/Closed supports such seams without pre-implementing hypothetical variants.
- Is a function or configuration enough? Does a named pattern clarify a useful mechanism or add ceremony? Simplicity means cognitive load, not minimum lines or maximum decomposition.
- Keep abstractions only when lower net complexity or an explicit quality trade-off justifies their concepts and indirection.
- Large behavior-switching flags can hide scenarios, strategies or responsibilities. Compatibility is a constraint, not proof of extensibility. Preserve it only when consumers, contracts, migration cost or product constraints require it.
- Prefer composition/delegation without subtype semantics. Use inheritance only for a semantic "is-a" relationship and necessary polymorphic substitution consistent with the contract.
  Reuse alone does not suffice. Reconsider many mixins. Use explicit collaborators.
- Limit universal bases to universal capabilities. Compose or inject optional routing, state, analytics and similar capabilities separately. Do not make every consumer depend on them.

### Technology and current facts

- Why does this framework/library fit the established constraints? What lock-in, vendor-specific data/configuration, and replacement cost does it add? Is mitigation worth the added complexity?
- Treat opinionatedness as a trade-off: conventions can reduce decisions and improve consistency, while flexibility transfers responsibility to the team. Do not rank frameworks universally.
- Browse only when a current fact can materially change the architectural decision. For framework, browser API, runtime, build-tool, or ecosystem claims, examine authoritative documentation for the relevant version and support targets. Cite the source. Without confirmation, label the uncertainty.
  Do not use that claim as decisive evidence.
- Separate stable concepts from version-specific facts. Do not treat historical framework internals, SSR/SEO absolutes, rendering-performance slogans, or dated API availability as permanent rules.

## Secondary mechanism map

Use this map only after **problem → forces → desired quality → simplest fitting mechanism**. Pattern names are vocabulary, not goals. Prefer idiomatic language/framework mechanisms to textbook diagrams.

| Established problem shape | Candidate mechanism |
| --- | --- |
| Stable workflow with an independently variable behavioral step | Injected function / Strategy |
| Incompatible provider and consumer interfaces | Adapter: change interface compatibility |
| Subsystem too complex for its consumers | Facade: simplify the interaction level |
| Optional, stackable behavior under a compatible contract | Wrapper / Decorator with delegation |
| One producer that notifies independent consumers | Subscription / Observer |
| Participants that require coordinated behavior | Coordinator / Mediator |
| Request passed among independent handlers | Handler sequence / Chain of Responsibility. Specify ordering and termination. |
| Complex assembly/configuration | Builder, only when construction merits its own responsibility |
| Deferred or repeated construction | Factory. If an instance is necessary now, inject it instead. |
| Sequence of data transformations | Function composition / pipeline, with readability balanced against measured performance needs |

## Overarchitecture guards

- Tie every new role to a current responsibility or justified seam. Do not add abstractions for hypothetical requirements or add repositories, services, controllers, factories, or layers because their names sound architectural.
- Do not wrap every third-party library or inject every dependency. Use direct cohesive collaboration unless a material risk or policy boundary justifies indirection.
- Do not force Clean Architecture, Hexagonal Architecture, DDD, MVC, MVVM, microfrontends, or a named style without evidence for its use.
- Do not prescribe a universal `src/` tree. Do not extract every repeated block into a utility. Do not replace a suitable conditional/callback with a class hierarchy.
- Do not migrate frameworks because another is newer or because someone prefers it. Do not turn every code smell into a system-wide rewrite. Correct the cause at the smallest sufficient scope.

## Output and completion

Produce a decision-focused response. Scale it to the request. Omit irrelevant sections instead of filling a template with generic advice. Diagrams and folder structures can clarify a justified design. They cannot replace reasoning.

**For design or approach comparison, include:**

1. **Context:** goal, scope, constraints, lifetime/change profile, quality priorities and material assumptions/questions.
2. **Decision:** recommendation and costly-to-reverse choices. Include responsibilities/owners, contracts/dependency direction, and relevant state, lifecycle, communication, rendering and environment effects.
3. **Alternatives and consequences:** meaningful options, benefits, costs, lock-in, risks and revisit conditions. Compare reasons and costs, for example: "X improves Y because it does A. It costs Z under these constraints." Do not write "X is cleaner."
4. **Verification and next steps:** observable contract tests, incremental refactors and bounded implementation tasks when useful.

**For review, include:**

1. **Scope and reconstructed architecture:** evidence, responsibilities/connections and limitations.
2. **Prioritized findings:** evidence location, issue, change/failure scenario, blast radius, quality, smallest correction, cost/trade-offs and uncertainty.
3. **Disposition:** changes now, contained debt, owner/repayment trigger when agreed, and verification. Separate local from architectural issues. State when no architecture change is necessary.

Do a test of contracts and observable behavior, not internal representation.
Use contract tests so internal refactors do not force unrelated test rewrites. Specify invariants and failure/cleanup behavior so another developer or agent can implement and validate bounded work. Strong boundaries enable this. Do not distort architecture for AI.

Record decisions that cost much to reverse:

```text
Context
Decision
Alternatives
Rationale
Consequences
Revisit conditions
```

Do not require ADRs for trivial local choices. Before completion, trace each recommendation to evidence or a labeled assumption. Name a quality and trade-off, respect the economic horizon and add no unjustified mechanism. State what you verified and what remains uncertain. Do not claim tests or technology reviews you did not do.
