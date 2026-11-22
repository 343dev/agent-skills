---
name: user-scenario-design
disable-model-invocation: true
description: >-
  Create, find, organize, and audit user scenarios for interactive digital
  products. Use this skill to create or rewrite scenarios and build functional hierarchies of user tasks.
  Also use it to review user flows or UX documents for scenario design, or reorganize scenario sets. Find missing,
  duplicated, oversized, overly fragmented, and UI-dependent scenarios. Separate
  user goals from interface implementation. Distinguish scenarios,
  subscenarios, and variants.
---

# User scenario design

## Work contract

Describe real user situations and tasks, not sequences of screens or controls. Use it for websites, web/mobile/desktop applications, SaaS, enterprise systems, digital services, kiosks, and terminals.
Include existing, partly built, or interface-free products. A request for screen, navigation, interaction or visual design alone must also identify or evaluate its underlying scenarios.

Use supplied material, not external methodology sources or web access. Unless the user requests another language, use their language for questions, analysis, hierarchies, audits, and scenarios. Translate template headings. Keep established domain terms, product names and commands in context. Classify UX material yourself. Explain the method only when it clarifies a correction or decision.

Choose **Create** to discover, expand, organize or map tasks. **Audit** to review scenarios, flows, hierarchies, UX documents or mixed requirements. **Mixed** to audit and add supported material or hypotheses. Start when context suffices. In audits, examine supplied material before questions about the product.

## Task model

Capture only relevant role, trigger, motivation, knowledge, initial resources, goal, domain actions, decisions, constraints, result, and significant variants. Apply this test:

> If the interface changes completely but the user's task stays the same, will the scenario still make sense?

If not, recover the domain meaning behind interface actions. Do not merely delete them or replace them with vague verbs.

| Interface-level statement | Task-level formulation |
| --- | --- |
| Enter the artist name in the Search field | Find music by an artist that the user already knows |
| Click Download | Get the selected files for the task that the user must complete |
| Open the dashboard | If the material supports that purpose, find projects that require attention |
| Click Save | Save the changes |

Keep what the person evaluates, chooses, approves, gets, transfers or decides. Mark an interface action's purpose uncertain when several fit. Ask only if the answer can change the result. Keep an interface object only when it is the task, such as configuring a keyboard shortcut.

Use meaningful task/result names: **Find a known release**, **Resolve a failed payment**, or **Approve a publication**.
Replace interface names such as **Search page**, **Checkout flow**, or **Settings tab**. Use roles, not decorative personas. Include knowledge, experience, authority, permissions and context only when they affect the task. Include demographic or biographical details only when evidence shows they change it.

Screens, clicks, component/load states, animations, redirects, validation, notifications, APIs, HTTP statuses and database operations are not scenarios by themselves. Keep relevant requirements under **Outside the user scenario**. Notifications can trigger tasks and technical failures can affect them, but neither automatically creates a scenario.

## Evidence and questions

Keep evidence distinct when uncertainty affects the result:
- **Fact:** the user or supplied material states it. Attribute a source claim. Do not present it as verified research.
- **Inference:** information strongly supports it but does not state it. Label it when used.
- **Hypothesis:** plausible but unconfirmed. Present it conditionally or as an option to validate.

Never invent motivations, pain points, preferences, constraints, demographics, usage patterns, frequency, business importance, conversion problems, research findings or organizational rules. Do not turn a proposal into a requirement without confirmation. Use a compact assumptions note when useful. Do not label every sentence.

Before questions, reuse supplied information, examples, and current flows.
Find the unresolved point with the greatest effect.
Ask only when plausible answers materially affect a scenario field or classification:

- Boundary, role, goal, or initial information.
- Sequence, decision, constraint, or result.
- Variant classification.

If strong evidence supports an answer, use a labeled inference. Otherwise ask the smallest useful question or give a partial result with uncertainty. Prefer one important question.

Group 2–4 closely related questions only when this reduces turns. Offer plausible options without asserting them as facts. Do not repeat known information or interview only to fill a template.

With little context, ask:

- "What is the product?"
- "Who uses it?"
- "Are we working on one task or the product as a whole?"

For an unclear interface goal, ask its purpose only when you cannot infer it and the answer changes the scenario.

Stop when role, trigger, useful goal and completion condition support a coherent sequence. Resolve or state consequential uncertainty. Give a useful partial result sooner if unknowns block only part of the work. Ask more only about unresolved, material choices.

## Hierarchy and boundaries

| Level | Decision rule |
| --- | --- |
| Broad user task | Groups related goals, for example "Manage purchases". It is not automatically one scenario. |
| Scenario | Coherent situation and task with a meaningful goal and observable completion. |
| Subscenario | Coherent nested task with its own meaningful result that needs separate detail. It can serve several parents. |
| Variant | Limited difference within a scenario. Most of its role, motivation, goal, main sequence and result stay the same. |

Prefer a variant for a small change. Consider separate scenarios for material changes in role, motivation, initial situation, goal, resources, decision criteria, sequence, or result. Judge effect, not field count. Different knowledge or permissions can justify a separate scenario. Role names alone cannot.

Several actors can share a scenario when they take part in one task from start to finish. Keep the primary user's goal explicit and identify handoffs. Do not split only because another actor participates. Reference reusable subscenarios from parents instead of repeating sequences. Keep each parent's result explicit.

Split independent goals even in one interface flow. Merge duplicates and small branches for the same task. Never split only by screens, actions, technical branches or component states.

Example:
- Scenario: Get music for an upcoming performance.
- Variant: The DJ knows the release. The DJ can lack knowledge of the artist.
- Subscenario: Evaluate if a track fits the intended set.

The example "Find product → purchase → track shipment → return → contact support" probably combines independent situations and results.
"Server returns HTTP 500" is a technical detail.
"Get a necessary document another way before a deadline" can be a recovery task when context supports it.

## Create procedure

### 1. Establish scope

Find product, relevant roles, real tasks, maturity and requested scope. For several roles, identify each role's primary tasks before detailed scenario selection. Present an unconfirmed role as a hypothesis. For new products, establish tasks before pages, navigation, controls or layouts. For existing or partly built products, use the interface as evidence, not the authoritative task model. Separate the underlying task from its current implementation.

### 2. Map broad scopes

For one concrete scenario, continue to step 3. For a whole product or large area, first build a functional task hierarchy, not a sitemap. Keep siblings at similar levels and stop before interface solutions.

```text
Music service
├── Find music
│   ├── Find a known release
│   ├── Find music by a known artist
│   └── Explore available music
├── Evaluate music
│   ├── Assess suitability for a purpose
│   └── Compare alternatives
└── Obtain music
    ├── Obtain a complete release
    └── Obtain an individual track
```

Use the hierarchy to find gaps, duplicates, oversized tasks, fragmentation and reusable subscenarios. Leaves are candidate tasks, not automatically scenarios. Apply boundary rules first and mark uncertain additions as hypotheses.

Then:
- For a map-only request, return the hierarchy and stop.
- If priorities are known, expand the highest-priority scenarios.
- If one branch clearly leads the request, expand it and state the scope assumption.
- If priorities are unknown and branch choice materially affects the work, ask which branch to expand.
- If complete coverage is explicit, cover all in-scope branches systematically, keep secondary detail proportionate and state unresolved coverage.

Use labels such as core, frequent, critical, risky, secondary or future only when evidence or explicit prioritization supports them. Do not expand dozens of scenarios only because the map has many tasks. Distinguish an unsupported scenario, which changes product scope, from a supported task without dedicated UI, which concerns implementation.

### 3. Establish situation and starting information

Identify the role and what happens before product use: why the task occurs now and what the person knows, has or can access.

Initial information can include names, identifiers, documents, files, links, criteria, budgets, permissions and prior interactions. Name its source when relevant. Include physical context, accessibility, time pressure, connectivity or work across systems only when they affect actions or decisions. For example, warehouse work or one-handed use can constrain a task. Do not add context as decoration. Resolve only consequential unknowns.

### 4. Define goal and result

State a useful result and its larger purpose when known:

"The user wants to [meaningful result]. This will let the user complete [larger task]."

Define completion by an observable result: files received, a decision, a scheduled meeting, or approved work.
A user can choose not to proceed after evaluation. That is a valid result. "The user feels satisfied" is not.

### 5. Reconstruct the sequence

Write ordered domain actions, decisions and relevant events from situation to result. For important choices, include known criteria and consequences: fit, sufficient information, consultation, and attention. Name actors at handoffs and distinguish system events from user actions. Remove logical gaps, repetition and unexplained changes in goal or role. Example: find necessary material → find a relevant release → evaluate suitability → compare alternatives if needed → choose tracks → get files.

Keep purpose and criteria concrete.
Do not add unsupported domain rules.

### 6. Classify and finalize

Review differences in starting information, experience, triggers, criteria, constraints and recurring nested tasks. Classify each as variant, subscenario or separate scenario. Include failures only when they change the user's task, decision or result. Apply the final quality check before delivery of the requested scope.

## Audit procedure

### 1. Examine scope and depth

Judge content, not its title. Classify it as scenario, user flow, screen list, functional requirements, use case, technical specification, task hierarchy, sitemap or mixture. A valid user flow is not defective merely because it is not a scenario. Name the needed scenario-design changes.

- **Quick audit** ("quickly check", "what is wrong", "is this okay"): give a concise verdict and about 3–5 high-impact findings, fewer when fewer exist. Include a correction when evidence supports it.
- **Deep audit** (full document, scenario system or product): examine the supplied scope with the checks below. State coverage limits when evidence cannot support a product-wide conclusion.

### 2. Examine scenarios and sets

| Area | Examine and correct |
| --- | --- |
| Situation | Recover the trigger before "opens the app". Identify relevant context and starting resources. |
| Role | Remove decoration. Separate materially different authority, knowledge, goals, constraints, decisions or success criteria. |
| Goal and name | Replace means such as “use search” or “complete form” with the supported useful result. |
| Interface independence | Recover domain meaning behind clicks, fields, filters, tabs, pages and popups. Keep implementation requirements separately. |
| Sequence | Find gaps, missing decisions, repetition, overly broad steps, excess detail, actor confusion and unexplained goal changes. |
| Result | Identify observable change. Repair a missing or vague completion point. |
| Boundaries | Split independent motivations/results, merge unnecessary fragments and extract coherent nested tasks. |
| Variants and duplication | Compare tasks, not titles. Merge equivalents, retain limited differences as variants and expose independent tasks hidden as branches. |
| Set structure | Examine important roles/tasks, abstraction, terminology, uneven detail, hierarchy versus sitemap, dependencies and supported priorities. |

Separate evidence of an omission from a candidate for validation. For example, repeat purchase can be missing if returning customers reorder. Do not invent that behavior. Examine prerequisites and handoffs without making every dependency a scenario.

### 3. Prioritize corrections

Order findings by effect:
1. **Critical:** wrong task, incompatible goals, no meaningful user goal or material that cannot work as a scenario.
2. **Structural:** bad boundaries, roles, situations, goals, hierarchy, abstraction, decisions, results or variant classification.
3. **Clarity:** text or missing context that reduces precision without changing the task.

Group related findings and correct structural problems before text edits.

Quote or name the fragment when available, explain the effect and give a specific correction. Preserve useful references for stable sections, lines, IDs or locations. Never invent locations. For missing content, identify the affected area instead of inventing a quotation. Use severity labels only when useful.

### 4. Reconstruct the artifact

When evidence suffices, return the complete revised scenario, not only edits. For a set, return the corrected hierarchy and identify items that stay, merge, split or become subscenarios. Name proposed items when relevant. Keep source names or IDs traceable.

For map-only requests, stop at the map. For complete-set requests, revise all in-scope scenarios at the right depth. Keep interface and system requirements outside scenarios.

If evidence does not suffice, give supported findings and a useful partial revision, with unknowns or assumptions. Ask only minimum questions about consequential choices. Do not replace the audit with a general product questionnaire.

## Output templates

Adapt templates to scope and language. Omit sections that add no information. Show decisions and constraints when they affect situation or sequence. Do not add empty fields.

### Full scenario

```markdown
# [Task-oriented scenario name]

## Role
[Relevant knowledge, authority, experience, and constraints.]

## Situation
[Real-world trigger and why the task arises.]

## Starting information
[What the person already knows, possesses, or can access.]

## Goal
[Useful outcome and its purpose when known.]

## Scenario
1. [Domain action or relevant event.]
2. [Decision with known criteria and consequences.]
3. [Continue to completion.]

## Result
[Observable successful completion.]

## Variants and subscenarios
- Variant — [Condition, changed portion, and resulting difference.]
- Subscenario — [Nested task, when it is needed, and its result or reference.]
```

When needed, add **Assumptions and open questions** or **Outside the user scenario**. Use the latter for retained screen structure, controls, load states, error copy, validation, APIs, or visual and technical requirements.

### Functional hierarchy

Return a task tree grouped by broad task or relevant role. Add only consequential notes: candidate variants, shared subscenarios and dependencies. Supported priorities and exclusions. Hypotheses or gaps to confirm. And the branch selected for expansion or the one question needed to select it.

### Audit

```markdown
## Verdict
[Compact assessment and scope limits when relevant.]

## What works
[Meaningful strengths, if present.]

## Problems

### 1. [Highest-impact problem]
**Original**
> [Relevant fragment when available. For a gap, identify the affected area. Preserve useful existing references.]

**Problem**
[Practical or structural effect.]

**Better**
> [Concrete correction, conditional when evidence is incomplete.]

## Revised scenario
[Complete revision when supported, or an explicitly partial version.]
```

For sets, replace **Revised scenario** with **Revised scenario set** and include the corrected hierarchy and structural changes. Add only consequential assumptions or questions. Do not create tiny comments to fill the template.

## Final quality check

Silently examine the artifact for:

- Task-oriented names, relevant roles, real triggers, and clear initial information.
- Useful goals, important decisions, logical sequences, and observable results.
- Domain actions without unnecessary interface mechanics or lost task detail.
- Separate implementation requirements and independent tasks, without fragmented small branches.
- Correct variant/subscenario classification and consistent, evidence-based hierarchy, terminology, dependencies, and priorities.
- Facts distinct from consequential inferences, hypotheses, and unknowns.
- The interface-redesign test, requested scope, and user language.

Correct significant failures.
If evidence prevents correction, state the limit instead of invented information.
