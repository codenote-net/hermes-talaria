# PR screenshot evidence

Keep the installed `ht-pr-multi-review` and `ht-ux-design-review` packages together
in a trusted skills directory **outside** the target checkout. Use their current
versions and Python 3.10+. Never use a script or manifest from the PR. No browser,
image service, third-party plugin or repository-local configuration is needed.

## Prepare the evidence

1. Inspect the changed paths and intended task. Pick affected routes and states;
   for a shared layout include representative consumers, narrow/wide screens and
   affected languages or themes. A path heuristic cannot discover every UX impact.
   Override a skip with explicit evidence when needed. List untested surfaces.
2. Follow the installed `ht-ux-design-review` skill's `references/evidence.md`.
   Use its version 1 manifest in a dedicated private directory separate from the
   checkout. Add a top-level `pr` object. Copy the binding printed by the PR runner
   only if it describes the actual captures. Alternatively, read `url`, `baseRefOid`
   and `headRefOid` with `gh pr view "$PR_URL" --json url,baseRefOid,headRefOid`
   and compute `git merge-base --all "$BASE_OID" "$HEAD_OID"` (one result only).

   ```json
   {
     "version": 1,
     "pr": {
       "url": "https://github.com/OWNER/REPO/pull/123",
       "base_oid": "<full base tip>",
       "head_oid": "<full PR head>",
       "merge_base_oid": "<full merge base>"
     },
     "goal": "Find the checkout action on mobile",
     "cases": [{
       "id": "cart-mobile", "route": "/cart", "state": "one item",
       "viewport": "390x844", "theme": "light", "locale": "en", "scale": 2,
       "before": "before.png", "after": "after.png"
     }]
   }
   ```

3. Use the exact merge base for every before and the pinned PR head for each
   after. Only a genuinely new screen may specify `"new": true` without a before.
   Confirm the provenance and matched conditions with the user. The runner checks
   metadata, not which commit rendered the pixels. Do not relabel stale captures.
4. Check every file, embedded metadata, text and screenshot for private information.
   Get permission to send them to both Anthropic and OpenAI; two additional model
   calls can consume credits. Never automatically collect, upload or post images.
   Use a private absolute `--output` outside the checkout. The aggregate report
   contains findings and local paths. Do not publish it, images or raw CLI logs.

## Run and verify

Append `--design-evidence "$MANIFEST"` to the normal or fast command. If the code
report already exists, add `--design-only` and choose a distinct output file. This
is a separate report, not an edit to the earlier report. Never retry automatically.
For example, to run only the screenshot checks with the standard profile:

```bash
python3 -B "$SKILL_DIR/scripts/review_pr.py" "$PR_URL" --design-only \
  --design-evidence "$MANIFEST" --output "$PRIVATE_REPORT"
```

Verify the binding against both live GitHub tips. The design result is withheld if
those tips changed. Open the private Markdown and JSON, check every case, both
reviewer verdicts, attribution and evidence. `COMPLETE` covers only supplied cases,
not every route in the PR. Separate missing evidence, unavailable reviewers and
unknown interaction behavior from observed regressions. Keep original severity
labels. Neither the design findings nor raw screenshots enter code synthesis.
