# Repository context

The `hermes-talaria` repository contains personal skills, plugins, hooks, bundles, and configuration templates for Hermes Agent.

## Naming convention

- When creating a skill, prefix its directory name with `ht-` and set the same value in the `SKILL.md` frontmatter `name:` field (for example, `skills/ht-deploy-runbook/`, invoked as `/ht-deploy-runbook`).
- When creating a plugin, use `ht` as its manifest name, or `ht-*` when multiple plugins are needed. Set custom tools to `toolset: "ht"` and prefix tool names with `ht_` (for example, `ht_fetch_api`).
- Prefix slash commands, CLI subcommands, and scheduled task keys with `ht_` or `ht-`, according to the identifier style they use.
- Prefix bundle and hook directory or file names with `ht-`.

Hermes skills have no automatic namespace: their directory names are global identifiers. The `ht` prefix makes every customization recognizable and avoids collisions with bundled or tap-provided skills and other extensions.

The `ht` prefix replaces the former `omh` namespace. This is an intentional breaking migration; do not create or retain new identifiers with the old prefix.

## Engineering Foundations

When creating a skill or substantially changing its method, document the engineering practices, research or standards that inform its decisions. Routine utilities and editorial changes do not need a bibliography.

- In `SKILL.md`, name the core method and its source, then link to a local guide under `references/`. Keep the instructions usable without fetching external sources at runtime.
- In the guide's `Engineering foundations` section, connect each source to a concrete decision or example. Distinguish the original guidance from local adaptations, such as test-only edits, stop conditions or human approval.
- In the PR description, include an `Engineering Foundations` section summarizing the key sources, why they apply and any material departures from them.

Prefer primary sources: original authors, publishers, papers and standards bodies. Link to the relevant chapter, section or version where possible. Paraphrase only what you verified. A book listing or abstract does not establish the contents of the full work. Label related but unconsulted works as further reading, not evidence. Select sources for relevance, not to meet a quota.
