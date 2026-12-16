---
name: ht-pr-multi-review-fast
description: Use only for /ht-pr-multi-review-fast or an explicit request for accelerated Claude Code and Codex PR review. Faster inference can consume additional usage credits.
---

# Fast PR Multi Review

Use `/ht-pr-multi-review-fast <PR_URL>` to request faster inference without changing
models, reasoning effort, review scope or timeouts. Fast mode can cost extra or use
more usage credits. Do not select it for ordinary review requests.

1. Load `ht-pr-multi-review` for its procedure, **not** as a separate invocation.
   Set `BASE_SKILL_DIR` to that installed skill's directory, never the PR checkout.
   Verify `python3 "$BASE_SKILL_DIR/scripts/review_pr.py" --help` lists `--fast` and `--design`.
   If missing, ask the user to install or update the base skill instead of running a normal review.
2. Follow the base skill's preflight and checkout rules. Set `PR_URL` to the requested
   GitHub PR URL. Replace the normal launch command with this single invocation:

   ```bash
   python3 "$BASE_SKILL_DIR/scripts/review_pr.py" "$PR_URL" --fast
   ```

   Append `--design auto|off|required`, `--design-evidence /absolute/cases.json` and
   `--design-only` when requested, following the base skill's consent, PR binding and
   coverage rules. Do not run a separate normal review. Approved evidence adds two
   image calls with the same Claude fast request and selected Codex tier. No automatic
   browser capture. Missing evidence never triggers extra image calls.

   The default report is `./pr-review-N-fast.md` (`./pr-review-N-fast-design.md` for
   design-only). Use an absolute `--output` outside
   temporary worktrees. Follow the same background execution rules and preserve the
   1,800-second per-call timeout unless the user requests another budget.
3. Verify the design section unless disabled. A design-only follow-up skips checkout,
   code reviews and synthesis; verify the current PR tips and the private design report.
   For full runs verify all four reviews, synthesis, PR scope and checkout restoration as in the
   base skill. Include the requested speed settings and any fallback or rejection
   alongside the normal findings and report path. Do not retry paid calls automatically.

The runner requests Claude Fast mode for all three reviews. For Codex review and
synthesis it prefers `ultrafast`, then `priority` (Fast), for the configured model.
An unavailable catalog or no matching speed tier means `default` with a warning.
These are requests, not proof of effective speed. Account limits, policy or capacity
may prevent acceleration; report it as unverified unless the provider confirms it.
