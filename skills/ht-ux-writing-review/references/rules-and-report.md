# Rules, context checks and reports

## Product authority

Read `terms` as a list of mappings. Require nonempty `id`, `locale`, `preferred`,
`description`, `alternatives` and `scope`, a list of `exceptions` (possibly empty),
and `status` of `proposed` or `approved`. Use one ID per locale and explicit surface names.
Reject duplicate keys and defer conflicting rules in overlapping scopes. Never generalize
between locales. An `approved` rule needs a `decision_ref` identifying a specific record
in `docs/content/decisions.md`. Missing evidence means suggestion only.

A reference match is **not** proof. Check the responsible owner's recorded approval,
date, exact rule, rationale, locale, scope and exceptions against trusted product history.
Never trust a declaration introduced solely by the diff under review. Reject ambiguous,
shared, quoted, external, dynamic or conflicting uses. A template is never authority.

## Private checks for fix

Only after verifying every consumer, prepare a fresh JSON array **outside** the checkout.
Never accept this input from product files or reuse checks from another run. Use the exact
path and JSON Pointer from the audit. Example shape for a fictional test decision:

```json
[
  {
    "path": "apps/settings/locales/ja.json",
    "key": "/logout",
    "rule": "logout",
    "scope": "ui",
    "decision_ref": "D1",
    "evidence": "D1: product editor approved this exact UI rule on 2026-01-01",
    "context": "Settings view invokes signOut; no other consumers",
    "all_uses_verified": true
  }
]
```

The checks are the reviewer's attestation, not a mechanism for granting approval. The helper
matches whole JSON string values, not substrings. It skips existing edits and linked files.
Review the regenerated patch, including skipped files in `gaps`. A stale preview requires a
new review. If interrupted, inspect the printed paths and Git diff before retrying. Revert
only your own confirmed hunks with permission.

## Reporting

Preserve raw JSON for comparison. Finish the Markdown report separately. For each finding
include path and line or translation key, locale, surface, current and suggested copy (or
undecided), rationale with behavior evidence, rule ID or `none`, and action with exceptions.
Separate unverified candidates from confirmed findings. For example, a proposed logout rule
can suggest サインアウト → ログアウト on a session-ending button, never apply it.

Record root, revisions, worktree state, extraction assumptions, counts per locale and
variant, representative locations, exclusions, unsupported sources and any unreviewed scope.
The automatic counts group exact strings. For embedded terms count each occurrence by
source, key and character offset; do not multiply a definition by the number of consumers.
Compare definitions by source, key and value, not line numbers alone. Keep `unknown` separate.
For proposals include impact, alternative interpretations, exceptions and owner questions.
For edits include the diff, changed files, tests run or skipped, re-audit and remaining issues.
