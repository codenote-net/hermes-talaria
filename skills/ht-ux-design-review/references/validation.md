# Validation and review scope

The runner uses original prompts, not copied or dynamically downloaded skills.

- [Anthropic Design: design-critique](https://github.com/anthropics/knowledge-work-plugins/blob/f25a35d97b8f776bae5361a19172c4d23b7694d6/design/skills/design-critique/SKILL.md) informs the visual review.
- [OpenAI Product Design: audit](https://github.com/openai/plugins/blob/b81fd9eb0c96f5cfa06cab4479560bdec4c52592/plugins/product-design/skills/audit/SKILL.md) and its [framework](https://github.com/openai/plugins/blob/b81fd9eb0c96f5cfa06cab4479560bdec4c52592/plugins/product-design/skills/audit/references/design-audit-framework.md) inform the task-flow review. A review of supplied images is not the plugin's live audit.

## Prerequisites

Check `claude --version`, `claude auth status`, `codex --version` and `codex login status`.
Use a first-party Anthropic account and the OpenAI provider. Managed policies still
apply. The runner targets Claude Code 2.1.347 and Codex CLI 0.177.4 with local CLI
sign-ins in the default home, not custom profiles, inherited API keys or proxy settings.
Inspect `claude --help` and `codex exec --help` when troubleshooting compatibility.
Do not remove restrictions to accommodate an older CLI.

The comparison uses supplied PNGs only. A desktop browser feature or a feature flag
does not establish that a non-interactive agent can drive a browser. If collecting
captures separately, use a user-approved official interface, keep identical rendering
conditions and inspect each saved image. Record the action and the observed outcome
for a behavioral claim. Treat loading pages, overlays hiding the target, login walls,
blank or incompatible screens as gaps. Do not open protected previews or fall back to
external services. Never send screenshots without checking for confidential content.

## Verification

From the repository root, run the offline suite and profile check:

```bash
python3 -B -m unittest discover -s skills/ht-ux-design-review/tests -v
python3 -B scripts/ht-sync-codex-profiles.py --check
python3 -B skills/ht-ux-design-review/scripts/review_design.py --help
```

For an authorized live smoke test, use two non-sensitive PNGs of the same UI with
one known visible change. Do not leak the expected observation in filenames or the
goal. Compare both independent observations against the actual pictures. Check the
image order, hashes, coverage, verdict, screenshot links and raw results. Test a new
screen separately. A working mock transport, exit code or skill listing is not proof
that models saw the images. No result proves the unpictured states were usable.

Each invocation creates a private run directory. It retains staged PNGs, Markdown,
JSON and separate reviewer stdout/stderr, which may contain image and prompt data.
Review this directory locally only. Delete it when no longer needed; no automatic
upload or retention job is provided.
