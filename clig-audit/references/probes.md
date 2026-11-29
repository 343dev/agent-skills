# Runtime probes

Use an existing test or a small command invocation only if it can answer a question from the source trace.
Review startup, test, and build scripts before you run them. Even `--help` can write files, use the network, or start services.

## Isolate the probe

- Create fixtures outside the working tree. If a build or probe can change the project, run it in an isolated copy.
- Use temporary HOME, XDG, configuration, and cache directories. Use dummy credentials. Do not copy real credentials into the probe environment.
- Use mocks or a disposable sandbox for actions that can destroy data or contact external services. If safe isolation is not possible, use source evidence.
- Do not use real resources, install or update software, or send telemetry for a probe.
- Limit execution time and output. Send signals only to processes or process groups that the probe starts.

## Capture evidence

- Capture stdout, stderr, and the CLI exit status separately. Distinguish the CLI status from the status of a pipe consumer, timeout, or shell wrapper.
- If terminal behavior matters, use a PTY. An ordinary command runner usually operates without a terminal. Compare terminal use with redirection, pipes, and closed stdin or EOF as applicable.
- Monitor the termination of any child processes. Make sure that the probe removes its temporary resources.
- Record the command, current directory, relevant environment, input, terminal conditions, and result. Redact secrets.
- Use the verification table in the [report template](../assets/report-template.md) to record the results when you write the report.
