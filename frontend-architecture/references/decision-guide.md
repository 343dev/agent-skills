# Cost of change and choice of mechanism

## Cost of change

- Identify the expected lifetime, frequency of change, team size and skills, time to market, runtime environments, failure cost, reuse, and replacement cost. Use the expected lifetime to distinguish a prototype from a long-lived product.
- Identify requirements that are expensive to add later. Examples include accessibility, offline behavior, indexability, SSR, routing, shared state, the test model, and browser compatibility.
- Treat a choice as architectural if reversal, migration, or effects across boundaries impose substantial cost. A folder layout alone does not establish that cost.
- Use actual change scenarios to compare readability, maintainability, flexibility, testability, reliability, portability, reuse, performance, cohesion, and coupling. Treat complexity, coverage, and dependency counts as indicators only.
- For debt, identify the current benefit, future cost, and boundary that contains it.

## Variation and mechanisms

- Use YAGNI, KISS, DRY, SOLID, GRASP, and patterns to ask diagnostic questions. Report the resulting findings only when the evidence supports them.
- Identify plausible variation and the evidence for it. A justified extension point can meet the Open/Closed Principle without code for hypothetical variants.
- Start with a conditional, a callback, a function, configuration, or direct collaboration. Keep a conditional or callback if it solves the problem without a class hierarchy. Prefer language and framework conventions. Compare the cognitive cost of each abstraction with its benefit. Line counts and the number of units do not measure that cost.
- If a flag switches large parts of behavior, find the scenarios, strategies, or responsibilities that it hides. Preserve compatibility when consumers, contracts, product constraints, or migration cost require it. Compatibility does not establish extensibility.
- Prefer composition or delegation when the relationship does not require subtypes. Use inheritance only for a semantic subtype that must conform to the base contract in polymorphic use. Reuse alone does not justify inheritance. If many mixins obscure dependencies, use explicit collaborators.
- Keep only universal capabilities in a shared base. Supply optional routing, state, analytics, and other capabilities separately by composition or injection.
- Require evidence before you add a named architecture, such as Clean Architecture, Hexagonal Architecture, DDD, MVC, MVVM, or microfrontends. Start from the responsibilities rather than a standard folder tree. Add a repository, service, controller, factory, or layer only if it has a justified role. Do not extract utilities solely because similar code repeats. Use `references/boundaries.md`, "Responsibilities", when a proposed utility or layer has no clear owner.

Use this map only after you identify the problem, constraints, and desired quality. Select the simplest sufficient mechanism.

| Problem | Candidate mechanism |
| --- | --- |
| A stable workflow has a step that varies independently. | An injected function or Strategy. |
| Provider and consumer interfaces are incompatible. | An Adapter. |
| A subsystem exposes more detail than its consumers need. | A Facade. |
| Optional behaviors must stack under one contract. | A wrapper or Decorator with delegation. |
| A producer must notify independent consumers, or several participants must coordinate. | Use Observer or Mediator. Read `references/runtime.md`, "Communication", when you must distinguish these cases. |
| A request passes through independent handlers. | A handler sequence or Chain of Responsibility. Specify order and termination. |
| Complex construction needs its own owner. | A Builder. |
| Construction must occur later or repeatedly. | A Factory. If the consumer needs the instance now, inject the instance instead. |
| Data passes through a series of transformations. | Function composition or a pipeline. Compare readability with measured performance needs. |

## Technology and current facts

- Compare technologies against the established constraints. Include the application and integration model, runtime constraints, ecosystem responsibilities, team skills, freedom of design, and cost of replacement. Identify what managed infrastructure does and what a custom option requires the team to do.
- Compare the consistency of framework conventions with the responsibility that extra flexibility gives the team. Identify lock-in and vendor-specific data or configuration. Compare the cost of mitigation with its benefit. Do not rank frameworks for all projects or migrate only because a framework is newer or preferred.
- Consult authoritative documentation if a current fact can change the decision. Use the relevant framework, browser API, runtime, build tool, or ecosystem version and support targets. Cite the source. If you cannot confirm a claim, state the uncertainty and do not use the claim as decisive evidence.
- Separate stable concepts from version-specific facts. Make sure that claims about framework internals, SSR and SEO, rendering speed, or API availability apply to current targets.
