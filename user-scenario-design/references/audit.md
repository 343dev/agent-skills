# Audit scenarios

## Establish the audit scope

Classify the material by its content. It can be a scenario, a user flow, a screen list, a use case, a task hierarchy, or a sitemap. It can also be a set of functional requirements, a technical specification, or a mixture. A user flow can be valid as a flow. Explain what must change for the material to serve as a scenario.

Do a deep audit by default. Examine all supplied material in scope. State limits that prevent a conclusion about the full product.

If the user asks for a quick review or a short verdict, do a quick audit. For example, treat "Is this okay?" as a request for a quick audit. Give a short verdict. Select no more than five findings with the greatest effect.

## Find problems

| Area | What to examine |
| --- | --- |
| Situation and role | Recover the trigger before interface use. Remove personal details that do not affect the task. Identify missing initial information and relevant differences in authority, knowledge, or constraints. |
| Goal, name, and result | Find names and goals that describe a means, such as completing a form. Identify the purpose. Correct missing or vague completion conditions. |
| Interface | Find steps that make sense only in the current interface. Recover their purpose and keep relevant implementation requirements separate. |
| Sequence | Find gaps, repeated actions, missing decisions, steps that are too broad, excessive detail, unclear actors, or unexplained changes in role or goal. |
| Boundaries and variants | Compare tasks by purpose and result. Find duplicates, small branches that became separate scenarios, independent tasks inside one flow, and reusable nested tasks. |
| Set structure | Examine coverage of important roles and tasks. Compare the level of detail and terminology. Examine dependencies, handoffs, and the evidence for priorities. Distinguish a task hierarchy from a sitemap. |

Separate an omission that the evidence supports from a candidate for validation. For example, a repeat purchase is a candidate if the material does not show that users reorder. A separate scenario is not always necessary for a handoff.

Put findings in this order:

1. **Critical:** Wrong task, incompatible goals, no meaningful goal, or material that cannot serve as a scenario.
2. **Structural:** Incorrect boundaries, roles, situations, goals, hierarchy, level of detail, decisions, results, or variants.
3. **Clarity:** Text or context that reduces precision but does not change the task.

Group findings that have the same cause. Correct structural problems before you revise the text. Give severity labels only if they help the user select what to fix. Explain the method only if it clarifies a decision or correction.

## Deliver the audit

1. **Verdict.** State what the material is and give the primary conclusion. State significant limits.
2. **What works** (optional). Name strengths that the revision must keep.
3. **Problems.** For each finding, quote or identify the source, explain the effect, and give a specific correction. Use existing names, lines, or IDs for traceability. For a gap, name the affected area. Do not invent quotations or locations.
4. **Revised scenario** or **Revised scenario set.** For a single scenario, give a complete revision if the evidence is sufficient. In a quick audit, give only local corrections unless the user asks for a revision.

   For a set, start the revision with the corrected hierarchy. Identify what stays, merges, splits, or becomes a subscenario. Keep source names or IDs traceable. Mark new items so that the user can distinguish them from source items.

Read `references/create.md`, "Write the scenario", when the revision includes full scenarios.

If the user requests only a map, stop at the corrected hierarchy. If the user requests a complete revision of the set, revise all scenarios in scope. If essential evidence is missing, give the part of the revision that the evidence supports. State consequential unknowns or assumptions. Do not replace the audit with a general product questionnaire.
