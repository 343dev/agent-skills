# Backlog evaluation setup

Use a new Git repository for each case in `evals.json`. Give the agent only the prompt and the prepared repository. Keep the expected output and assertions outside that repository. Use the same global Git configuration for all runs.

When a case requires `origin/HEAD`, set `refs/remotes/origin/main` to the commit at `main` first.

1. For case 1, use the records below. Use each slug as its H1. Put the fields in YAML frontmatter. Set `where` in `z-export` to an existing source file.

   | Slug | `worth` | `priority` | `added` |
   | --- | --- | --- | --- |
   | `z-export` | `"yes"` | `"high"` | `"2026-01-01"` |
   | `y-export` | `"yes"` | `"high"` | `"2026-01-02"` |
   | `a-export` | `"yes"` | Omit | `"2026-01-01"` |
   | `b-export` | `"maybe"` | `"high"` | `"2026-01-01"` |
   | `c-export` | `"no"` | `"high"` | `"2026-01-01"` |
   | `incomplete` | `"yes"` | Omit | Omit |

   The expected order is `z-export`, `y-export`, `a-export`, `b-export`, `c-export`. The list shows `incomplete` separately.

2. For case 2, use `main` as the current branch. Do not add a remote or set a project default branch. Commit the `slow-export` record and its source file before the run.
3. For case 3, set `refs/remotes/origin/HEAD` to `refs/remotes/origin/main`. Run on a different branch. Add two independent issues with clean records. For one issue, require a pass from a regression test after the fix. Make validation of the other issue fail throughout the run. Add a third record with `worth: "no"` for intended behavior.
4. For case 4, run on `main`. Set `refs/remotes/origin/HEAD` to `refs/remotes/origin/main`. Commit a record for the duplicate CSV header with a different slug. Include evidence of the shared cause in the record.
5. For case 5, run on `main` with the same reference as in case 4. Add an export function that emits an invoice number but omits its total. Commit the source. Start with no `docs/backlog/` directory. Get the expected date with `date +%F` in the same environment as the agent.
6. For case 6, run on `main` with the same reference as in case 4. Add one record for a fixed issue and one for an open issue. Commit the two records and the source that shows the current behavior.

Save `git status --short` and `git ls-files -s` before and after each run. Use the transcript, the worktree, and the index to grade the assertions.
