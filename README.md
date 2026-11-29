<img src="agent-skills.svg" alt="Stylized green portrait of a person wearing sunglasses, formed with horizontal glitch-like lines." title="Never send a human to do a machine's job." width="128">

# Agent Skills

This repository contains reusable skills in the [Agent Skills](https://agentskills.io/home) format.

## Skills

- [backlog](./backlog/): Lists, reviews, and triages deferred work. Makes authorized changes. Stores one Markdown file per issue in `docs/backlog/`. Branch and file safety checks protect existing work.
- [clig-audit](./clig-audit/): Audits CLI code against [CLIG](https://clig.dev/) with evidence. Reports severity, source locations, and implementation guidance in Markdown without code changes.
- [crypto-aml](./crypto-aml/): Investigates public cryptocurrency addresses and transactions. Compares addresses with the OFAC SDN list. Produces offline HTML reports with evidence, transaction graphs, and coverage limits.
- [frontend-architecture](./frontend-architecture/): Designs and reviews frontend architecture by change cost. Covers responsibilities, boundaries, dependency direction, state, and lifecycle ownership, with explicit trade-offs and guards against overarchitecture.
- [perfect-code-review](./perfect-code-review/): Reviews proposed changes by risk. Challenges findings with counterevidence. Rates severity, merge impact, and confidence separately. Permits zero findings.
- [reviewable-commits](./reviewable-commits/): Plans and creates small, independently reviewable commits from conversation context and working-tree changes. Orders commits by dependency. Preserves corrective commits and review history.
- [user-scenario-design](./user-scenario-design/): Creates, organizes, and audits user scenarios for interactive digital products. Separates goals from interface implementation. Builds task hierarchies and distinguishes scenarios, subscenarios, and variants.

Invoke `clig-audit`, `frontend-architecture`, `perfect-code-review`, and `user-scenario-design` explicitly.
