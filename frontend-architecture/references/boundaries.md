# Boundaries and dependencies

## Responsibilities

- Name the concept and level of abstraction that each unit owns. Identify which independent changes affect the unit.
- Use the Single Responsibility Principle (SRP) to define cohesive boundaries. One responsibility can include markup, behavior, and styles. The number of files, methods, or actions does not establish cohesion.
- Use Information Expert to put behavior near the data and invariants it uses. If the behavior changes independently, give it an owner of its own.
- Use a controller or use case to coordinate work across owners. Give significant construction and wiring a clear owner (Creator). Use Indirection or Pure Fabrication for technical roles with a specific benefit. These roles do not require classes or directories.
- Apply DRY to knowledge, responsibilities, and business rules. If a rule changes, ask if the two locations must change. Similar syntax can express different rules. Different syntax can express the same rule. Keep independent code separate.

## Contracts and connections

- Define each boundary and its connections together. Specify participants, inputs, outputs, dependency direction, contract owner, invariants, failure behavior, and necessary order. A consumer must be able to use the contract without knowledge of the implementation.
- Map runtime communication separately from code dependencies. Distinguish necessary collaboration from incidental infrastructure. Include imports, globals, browser and runtime APIs, framework assumptions, call order, and implicit lifecycle phases.
- If call order creates risk, specify the necessary order in the contract. Alternatively, use an API that prevents the invalid order. Use `references/runtime.md`, "Lifecycle", when call order affects resource release.
- Distinguish the dependency inversion principle (DIP), dependency injection (DI), and a DI container. DI supplies dependencies from outside the unit. A container automates wiring and is optional.
- If infrastructure must not define application policy, use an application-owned contract that the infrastructure implements. Give concrete dependencies a reason. Keep direct dependencies inside a cohesive subsystem when they meet the constraints. Add a third-party wrapper only for a material risk or a policy boundary.
- Use the Law of Demeter to find knowledge of a collaborator's internals. A count of dots cannot show this knowledge. Move behavior behind the collaborator's contract or to another owner.
- Treat coupling as a cost to control. Server-side rendering (SSR) and other runtimes can expose a weak browser boundary. Report the boundary risk without a new runtime requirement.
