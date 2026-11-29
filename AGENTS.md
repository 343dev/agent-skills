# Repository Instructions

## Skill format

Use the format in the [Agent Skills specification](https://agentskills.io/specification) for each published skill.
Use only fields and structures that the specification defines, with one exception.
Use `disable-model-invocation: true` in `SKILL.md` if the skill is for manual use only.
Agents that do not support this field can ignore it.
Do not include other agent-specific instructions, commands, or configuration in published skills or their documentation.
Do not require features that only a specific agent provides.

## Language

Write all repository text in English.
Use ASD-STE100 (Simplified Technical English) for all prose.
These rules apply to skills, documentation, code comments, examples, and agent instructions.
Keep code, commands, paths, URLs, and identifiers unchanged during prose edits.

Before you complete a change to prose, use the `ste80-humanizer` skill to review the new or changed prose:

1. Read [the skill instructions](.agents/skills/ste80-humanizer/SKILL.md).
2. Use Strict STE mode with [the strict rules](.agents/skills/ste80-humanizer/references/strict-mode.md).
3. From the repository root, run `python .agents/skills/ste80-humanizer/scripts/ste_check.py --strict AGENTS.md`. Replace `AGENTS.md` with the path to the file you want to review. For prose in a structured file such as JSON, send only the changed prose to standard input. Use `-` in place of the file path.
4. Correct the errors in the prose.

The skill and its script do not certify ASD-STE100 compliance.
Use the official specification and dictionary for a full compliance review.
