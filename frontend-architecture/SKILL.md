---
name: frontend-architecture
description: Design, compare, and review frontend architecture. Assess the cost of change, define boundaries and ownership, and plan incremental refactors.
disable-model-invocation: true
---

# Frontend architecture

Use the cost of change to guide architecture decisions. Keep the scope as small as the decision permits. Change project files only if the user asks for implementation.

## Select the procedure

- Use **Design** for a new design or a comparison of approaches.
- Use **Review** for an existing design or implementation.
- For a refactor, start with **Review**. Use **Design** to compare possible changes after you map the affected architecture.

## Establish the scope

1. Identify the goal, necessary scenarios, constraints, and non-goals. Record the expected lifetime and frequency of change. Do not assume that development will continue indefinitely.
2. If the user gives only a brief or design, use that material as the stated design. Give a judgment on the stated design without waiting for source code. If the request refers to an available project, read applicable instructions, decision records, manifests, entry points, implementations, consumers, and tests. Limit the search to the scope. When a language server is available, use it to find symbol definitions and references. Use directory names as search leads only.
3. Separate facts, assumptions, and unknowns. For each material unknown, identify which decision it affects. Ask only questions that can change the decision. If you cannot ask, state a minimal assumption or give conditional alternatives. Do not invent requirements. Proceed if the unknown cannot change the decision.
4. Keep existing conventions and boundaries unless evidence shows that they cause material architectural harm. If new evidence conflicts with an earlier decision, reconsider it. Read the [decision guide](references/decision-guide.md#cost-of-change) when you scope a new design or when a requirement can be expensive to add later.

## Design

1. Identify choices that are expensive to reverse. Rank the relevant quality attributes against realistic change scenarios. Use numerical targets only if the requirements specify them.
2. Assign owners for rules, orchestration, and dependency construction. Define the contracts and directions of dependencies. When ownership or direction is unclear, use the [boundary guide](references/boundaries.md).
3. Trace a representative success path and its failures. Where relevant, trace navigation, disposal, and obsolete asynchronous results. Identify one source of truth for each state and a release owner for each resource. Use the [runtime guide](references/runtime.md) when a decision affects state, lifecycle, communication, routing, rendering, or loading.
4. Start with the simplest mechanism that meets the constraints. Add an abstraction only for a current responsibility or a variation that the evidence supports. Use the [decision guide](references/decision-guide.md#variation-and-mechanisms) when several mechanisms fit.
5. When a framework choice or current claim can change the decision, read [Technology and current facts](references/decision-guide.md#technology-and-current-facts). Map the design to framework conventions. Compare viable options. If a current approach exists, include it. Define observable contract tests before you plan implementation tasks.

Report the goal, scope, constraints, priority qualities, and material assumptions. Give the decision, owners, contracts, dependency direction, and relevant runtime effects. Compare the benefits, costs, lock-in, and risks of the viable options. Explain why each mechanism improves a specific quality under the stated constraints. Give verification steps, conditions for review of the decision, and bounded implementation tasks as applicable.

## Review

1. Trace representative scenarios from user intent through orchestration, infrastructure, state updates, and teardown. Map owners, contracts, and dependency directions. For a design without code, separate specified guarantees from intentions that have no test.
2. Trace a plausible change to a rule, UI, infrastructure, or environment. Find where the change spreads. Look for duplicated rules, policy in multiple owners, boundary leaks, hidden order, and unnecessary complexity. Use the [boundary guide](references/boundaries.md) when the change crosses owners or exposes hidden dependencies. Use the [runtime guide](references/runtime.md) when it affects state, lifecycle, communication, rendering, or loading. Include dependencies from tests in the blast radius.

   Poor readability behind a stable contract can be local debt. Changes that spread across owners can show architecture risk.
3. For each possible finding, look for counterevidence in callers, contracts, framework guarantees, tests, and decision records. Keep the finding only if you can cite evidence and explain a concrete change cost or failure. Treat gaps in evidence as limitations. When a current technology claim can change a finding, read [Technology and current facts](references/decision-guide.md#technology-and-current-facts).
4. Compare the smallest correction with broader options and with leaving contained debt in place. Rank findings by impact, likelihood, blast radius, and remediation cost. State confidence separately. For a refactor, specify incremental boundary changes, verification, and migration consequences. Do not default to a rewrite.

Report the scope, the reconstructed architecture, and the limits of the evidence. For each finding, give its evidence location, change or failure scenario, blast radius, affected quality, and smallest correction. Include the trade-off and uncertainty.

Separate changes to make now from contained debt. For accepted debt, give the owner and repayment condition or strategy if the team agreed to them. For each proposed correction, give an observable result that verifies it. If no architecture change is necessary, say so.

## Finish the report

Give only the information that helps the decision. Use diagrams or folder layouts only to clarify a design that you can justify.

- Tie each recommendation to evidence or a stated assumption. Name the quality it improves and the cost it adds. Use the expected lifetime to set the level of investment.
- Specify tests of observable behavior. Cover relevant invariants, failures, and cleanup. Keep tests independent of internal representation. Do not change boundaries solely to make the system easier for an AI agent to use.
- For decisions that are expensive to reverse, include these items in the report:
  - Context and decision.
  - Alternatives and rationale.
  - Consequences and conditions for review.
  Write a separate architecture decision record only if the user asks for one.
- State what you verified and what remains uncertain. List the completed tests and the sources for technology claims.
