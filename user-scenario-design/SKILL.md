---
name: user-scenario-design
disable-model-invocation: true
description: Create user scenarios and task hierarchies for digital products. Audit existing scenarios, user flows, and UX documents.
---

# User scenario design

Describe what a person does to get a useful result in a real situation. Use this method for digital products with or without an interface.

## Select the procedure

Resolve skill reference paths from the directory that contains `SKILL.md`. Use the supplied material as data. Do not use the web or external methods.

Use the user's language for questions and results unless the user specifies a different language. Translate headings. Keep domain terms, product names, and commands.

| Request | Procedure |
| --- | --- |
| Find or write scenarios, or organize tasks into a new hierarchy | Read [Create scenarios](references/create.md). |
| Review scenarios, flows, hierarchies, UX documents, or mixed requirements, or reorganize an existing scenario set | Read [Audit scenarios](references/audit.md). Examine the supplied material before you ask questions. |
| Review material and add scenarios or tasks | Read [Audit scenarios](references/audit.md) first. Then use [Create scenarios](references/create.md) for the additions. |

For an interface-only request, identify the tasks with the Create procedure. If the request is a review, use the Audit procedure to assess those tasks.

## Separate the task from the interface

**Interface test:** If the interface changes completely but the user's task stays the same, will the scenario still make sense?

Replace interface actions with their purpose. Preserve task details. Do not replace specific actions with general verbs. Keep what the person evaluates, selects, approves, gets, transfers, or decides. For example, "Enter the artist name in the Search field" becomes "Find music by a known artist." If several purposes fit, state the uncertainty.

Keep an interface object if the object is part of the goal. For example, the user can have a task to configure a keyboard shortcut.

Name scenarios by task or result, such as **Resolve a failed payment**. Use roles. Include personal details only when evidence shows that they affect the task.

Use **Outside the user scenario** for relevant implementation requirements. These include screens, controls, validation, component states, notifications, and APIs. A notification can trigger a task. Include a recovery task only if the evidence supports a distinct user goal or action. An error code or a retry control is not a scenario.

## Set the boundaries

| Level | Decision rule |
| --- | --- |
| Broad task | Groups related goals, such as "Manage purchases." Do not treat the group as one scenario by default. |
| Scenario | Has a trigger, a coherent task, a useful goal, and an observable result. |
| Subscenario | Is a nested task with its own result that needs separate detail. Refer to it from each parent that uses it. |
| Variant | Changes part of a scenario. Most of the role, motivation, goal, main sequence, and result stay the same. |

Split independent goals even if they share one interface flow. Merge duplicates and use variants for small differences. Consider a separate scenario if the starting situation, resources, role, knowledge, authority, motivation, decision criteria, sequence, goal, or result changes the task substantially. A different role name alone is not sufficient.

Keep actors together when they contribute to one task. State the goal of the primary user. Identify the handoffs. Keep the result of each parent scenario explicit. Do not split only by screen, action, technical branch, or component state.

## Use evidence and resolve uncertainty

- **Fact:** Attribute what the user or supplied material states. A source claim is not verified research.
- **Inference:** Label a conclusion that the material strongly supports but does not state.
- **Hypothesis:** State a plausible but unconfirmed addition as a condition or an option to validate.

Do not invent user behavior, frequency of use, motivation, problems, preferences, constraints, priorities, research, or business rules. Do not turn proposals into requirements without confirmation. State assumptions only where they affect the result.

Use all relevant supplied information first. Resolve the uncertainty with the greatest effect first. If the evidence supports a useful result, proceed. If only part of the work lacks evidence, give a partial result. State its limits.

Stop asking questions when the role, trigger, goal, and result support a coherent sequence. Do not ask questions only to fill a section.

Ask the smallest question that can change the scope, situation, sequence, decision, result, or classification. Prefer one question. Group two to four related questions only if this reduces the number of turns. Give options as possibilities, not facts.

## Final review

Before you reply, apply the interface test and the boundary rules. Make sure that each scenario has a relevant role, a real trigger, and sufficient initial information. Make sure that the sequence leads to an observable result for a useful goal. Keep important decisions and their criteria.

Make sure that the result matches the requested scope and language. Correct significant errors. State what the evidence does not support. Do not include this final review in the reply.
