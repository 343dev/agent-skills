# CLIG audit map

Compare conditions and exceptions with the [complete bundled CLIG source](clig.md).
Use the [source index](clig-source.md) to find sections.
No website retrieval is necessary.
These areas guide investigation.
They do not require every CLI to implement every feature.
If a row needs a runtime probe, read the [probe procedure](probes.md) before you run it.

| CLIG section | Trace and confirm |
| --- | --- |
| The Basics | Examine the parser and settings. Examine success/failure exit status, asynchronous failures, and subprocesses. Confirm primary results on stdout and diagnostics on stderr. Capture streams separately for success, invalid input, and execution failure. |
| Help | Examine root/subcommand `-h` and `--help`, alone and with other arguments. Examine missing necessary input and the interactive-by-default exception. Confirm help availability without credentials/network. Examine examples, descriptions, and support/docs links. Examine startup hooks before parsing. Examine terminal stdin for pipe-oriented commands. |
| Documentation | Compare documentation with actual commands, flags, and defaults. Examine terminal/web help and instructions for scripts. Man pages are a conditional improvement, not a universal requirement. |
| Arguments and flags | Examine long forms, conventional names, necessary inputs, validation, ambiguous positionals, defaults, and global flag placement within parser constraints. For file I/O, investigate `-`. For dangerous actions, examine proportionate confirmation, dry-run behavior, and explicit non-interactive authorization. Trace secrets through argv and safer alternatives. Examine `--` and filenames with an initial hyphen as parser edge cases. Link findings to an actual applicable recommendation, not an invented CLIG rule. |
| Subcommands | Examine name consistency, flag semantics, output, ambiguous commands, shared flags, and noun/verb conventions. The two noun/verb orders are permitted. Evaluate consistency, not taste. |
| Output | Examine human/machine modes, clean JSON/plain output, quiet/verbose behavior, and useful state-change feedback. Examine separate stdout/stderr TTY detection and redirected color. Examine nonempty `NO_COLOR`, `TERM=dumb`, explicit color disable, and documented force-color precedence. Animations/progress must not corrupt redirected output. Examine paging and interactivity controls. Emoji alone are not a defect. |
| Errors | Examine expected input, file, permission, and network errors. Look for context, understandable causes, and recovery actions. Examine appropriate stack traces/debug details, duplicate diagnostics, and secret disclosure. Trace exceptions to the outer handler and process exit. |
| Interactivity | Examine stdin TTY checks, explicit non-interactive operation (`--no-input` where applicable), input without prompts, EOF, cancellation, and password echo. Non-interactive mode must not imply automatic consent to dangerous actions. Include library and subprocess prompts. |
| Robustness | Examine early validation before side effects and responsiveness/progress for long operations. Examine finite network timeouts, bounded retries, partial failures, reruns, and recovery. Where real operations depend on atomicity/concurrency, investigate those properties. Do not require universal idempotence. Measure timing before a claim that it exceeds a threshold. |
| Signals and control characters | Examine Ctrl-C/SIGINT, immediate feedback, bounded cleanup, repeated interruption, and terminal-state restoration. For children, investigate signal forwarding, process waits, and status propagation. Where lifecycle warrants it, examine SIGTERM. Distinguish extra platform conventions from literal CLIG requirements. Runtime defaults can suffice without a custom handler. |
| Configuration | Examine actual sources, project/user/system scope, and platform-appropriate XDG use. For the same setting, examine flags > shell environment > project config > user config > system config. Examine merge order, with false/zero/empty values and defaults. Changes to another program configuration require appropriate consent, explanation, and minimal footprint. |
| Environment variables | Examine documented names/values, collisions, uppercase letters/digits/underscores, and applicable editor or proxy variables. Include temporary-directory, home, pager, terminal-size, and color variables. Account for library support. `.env` is contextual, not mandatory. Trace actual secret consumption from environment variables and safer input mechanisms. |
| Future-proofing | Examine catch-all commands, arbitrary prefix abbreviations versus explicit aliases, stable machine output, deprecation/change policy, and hidden mandatory external dependencies. Prove cross-version changes with history/documentation. A snapshot does not establish a regression. Respect explicit project policy. Explain conflicts with CLIG. |
| Naming | Examine confirmed executable collisions and practical usability problems. Exclude subjective brand preferences. |
| Distribution | Examine actual install/uninstall flow, footprint, platform packaging conventions, and prerequisites. CLIG recommends single binaries "if possible". Language-specific tools can assume their runtime. Do installation tests only in isolation. |
| Analytics | Examine startup/background network calls, consent/disclosure, disable paths, collected data/redaction, and telemetry failure effects on primary operations. CLIG discusses opt-in and disclosed, easily disabled opt-out. Do not automatically flag all opt-out implementations. Do not transmit real data to prove behavior. |

## False-positive checks

- A local print call can emit the intended primary result, not diagnostics.
  Examine its purpose and final destination.
- A handler return value is not necessarily the process exit status.
  Examine the entry point and runtime.
- Missing local TTY checks do not prove missing detection.
  Examine libraries and settings.
- A launch failure from missing audit-environment dependencies does not establish an application defect.
- Without a concrete requirement, do not demand JSON, subcommands, configuration, animation, or prompts from a minimal text filter.
