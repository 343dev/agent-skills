# State, lifecycle, and communication

## State

For each relevant state value, identify the owner, readers, writers, scope, and lifetime. State if the value survives page or component teardown.

| Distinction | Decision |
| --- | --- |
| Source or derived | Compute deterministic values from the source by default. If a performance or lifetime constraint requires separate storage, specify who updates and invalidates the value. Specify the failure behavior. |
| Domain or presentation | Ask whether the value or rule exists with a different UI. Keep presentation concerns with the view owner. This does not require separate files. |
| External or trusted | Identify where parsing, validation, and normalization establish the invariants. Let consumers rely on the contract at that boundary. |

## Lifecycle

For each external resource, identify who creates it, who controls its lifetime, who releases it, and when. Trace completion, failure, and disposal where applicable.

| Action | Release or containment |
| --- | --- |
| Subscribe | Unsubscribe. Make cleanup explicit, for example with a release function. |
| Register a listener | Remove or abort the listener. |
| Start a request | Cancel the request or ignore an obsolete result. |
| Mount a component | Unmount the component and release its resources. |
| Retain a resource or reference | Release the resource or reference. |

If the resource must be unique, define one instance per scope and lifetime. Define its cleanup. Use application scope only if the requirements justify it.

## Communication

Use direct collaboration if it meets the constraints. Otherwise, identify the purpose:

| Need | Mechanism |
| --- | --- |
| Persistent or shared data | A state mechanism. |
| One producer notifies independent consumers | A subscription or event mechanism (Observer). |
| Several participants coordinate a scenario | A coordinator (Mediator). |

These mechanisms can coexist. Keep transient events out of global state. When a direct call makes ownership and control flow clear, use it instead of a global event bus. Use `references/boundaries.md`, "Contracts and connections", when communication crosses a contract boundary.

## Routing, rendering, and loading

Distinguish the following responsibilities when they affect the decision:

- The router manages the URL, history, route matching, navigation, and active content.
- The renderer creates the view and updates it from state.
- The page or component lifecycle controls resource creation, updates, and teardown.
- Load boundaries control when each page or module loads. Include the effect of build tools on those boundaries.

A framework can combine these responsibilities. Identify the roles without adding layers for each one.
