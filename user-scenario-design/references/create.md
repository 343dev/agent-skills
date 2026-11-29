# Create scenarios

## Establish the scope

Identify the product, its maturity, the relevant roles, and the requested scope. For multiple roles, identify the primary tasks of each role before you select scenarios. State unconfirmed roles as hypotheses.

For a new product, establish the tasks before you design the interface. For an existing or partial product, use the interface as evidence of tasks. Do not treat that interface as the task model.

If essential context is missing, ask for the product, the relevant users, or the scope, as applicable. Ask only for information that affects the result.

## Map broad requests

For one concrete task, go to **Write the scenario**. For a whole product or large area, make a task tree. Group tasks by broad task or relevant role. Keep siblings at the same level of detail. Use task names instead of page names. Stop before you propose interface solutions.

Treat leaves as candidate tasks. Apply the rules in **Set the boundaries** in `SKILL.md` before you classify them as scenarios.

Use the tree to find gaps, duplicates, tasks to split or merge, and shared subscenarios. Note only important dependencies, exclusions, candidate variants, and differences. Label uncertain additions as hypotheses. Distinguish a task without a dedicated interface from a proposal to add a task to the product scope.

- If the user asks only for a map, return the tree and any necessary notes. Do not write full scenarios.
- If the user asks for complete coverage, cover all branches in scope. Give less detail for secondary tasks. State unresolved gaps.
- Otherwise, expand the tasks that the evidence or the user gives priority. If one branch clearly fits, select it and state the scope assumption. If branch selection matters and the evidence does not give a preference, ask which branch to expand.

Do not expand every branch only because the tree has many leaves.

Use labels such as frequent, core, or critical only if the evidence or the user supports them.

## Write the scenario

Use the task or its result as the title. Use the headings below in this order. Adapt the format to the requested scope. Omit sections that add no information.

1. **Role.** Include only the knowledge, experience, authority, permissions, or constraints that affect the task.
2. **Situation.** State what happens before product use and why the user must act now. Include physical conditions, accessibility, time pressure, connectivity, or work across systems only if they affect the task.
3. **Initial information.** State what the user knows, has, or can access. Name the source if it matters. For example, a user can start with a document, an identifier, a budget, or a prior decision.
4. **Goal.** State the useful result that the user wants. Include its larger purpose if known.
5. **Scenario.** Put domain actions, decisions, and relevant events in order. Give the criteria and consequences of important decisions if known. Name the actors at handoffs. Distinguish system events from user actions.
6. **Result.** State how to tell that the task is complete. For example, the user gets a file, makes a decision, or approves work. A decision not to proceed after evaluation is a valid result.
7. **Variants and subscenarios** (optional). Classify differences in the trigger, experience, initial information, criteria, or constraints. Apply the boundary rules to recurring nested tasks. For each variant, state the condition, what changes, and the effect on the task. For each subscenario, state when it occurs and give its result or a reference. Include failures only if they change the task, a decision, or the result.

If necessary, add **Assumptions and open questions** or **Outside the user scenario**. End the scenario when the user reaches the stated result.
