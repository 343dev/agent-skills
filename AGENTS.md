# Repository Instructions

## Language

Write all repository text in English.
Use ASD-STE100 (Simplified Technical English) for all prose.
These rules apply to skills, documentation, code comments, examples, and agent instructions.
Keep code, commands, paths, URLs, and identifiers unchanged during prose edits.

Before you complete a text change, review the new or changed text with the `ste80-humanizer` skill:

1. Read [the skill instructions](.agents/skills/ste80-humanizer/SKILL.md).
2. Use Strict STE mode with [the strict rules](.agents/skills/ste80-humanizer/references/strict-mode.md).
3. Run `python .agents/skills/ste80-humanizer/scripts/ste_check.py --strict <file>` for each changed text file.
4. Correct the problems found during the review.

The skill and its script do not certify ASD-STE100 compliance.
Use the official specification and dictionary for a full compliance review.
