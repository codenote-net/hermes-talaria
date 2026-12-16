---
name: ht-pr-multi-review
description: Review a GitHub PR with Claude Code and Codex, classify UI changes and optionally review approved PR screenshots. Use for `/ht-pr-multi-review`, multi-model PR reviews, or a design-only follow-up.
---

# PR Multi Review

Run the bundled deterministic script. It validates the GitHub PR URL and CLI authentication,
checks out the PR, executes every reviewer with an independent timeout, restores the original
checkout, and writes one report even when individual reviewers fail.

## Usage

For explicitly requested faster inference, use `/ht-pr-multi-review-fast` instead.
It runs this same script with `--fast` and may consume additional usage credits.

Resolve `SKILL_DIR` to the directory containing this file. The normal command uses the
runner's default timeout and writes `./pr-review-123.md`:

```bash
python3 "$SKILL_DIR/scripts/review_pr.py" "https://github.com/OWNER/REPO/pull/123"
```

If the execution tool has a 600-second foreground limit, launch the command above with
`terminal` using `background=true` and `notify=true` from the outset. Retain the returned
`session_id` for `process_manage`. Do not pass `--timeout`.

Use `--output` to change the report path. The following timeout override is only for
when the user explicitly requests a different per-invocation budget (here, 2,400 seconds):

```bash
python3 "$SKILL_DIR/scripts/review_pr.py" \
  "https://github.com/OWNER/REPO/pull/123" \
  --output "./reviews/pr-123.md" \
  --timeout 2400
```

## UX design review

Both profiles accept the following options. Forward them to the same installed runner
once, preserving quoted paths. Check `--help` before using a new option.

- `--design auto` (default) inspects the pinned merge-base-to-head paths, including
  deletions and both sides of moves. UI or unknown impact without screenshots is
  `BLOCKED`; recognized non-UI changes are `SKIPPED`. Neither makes image calls.
- `--design off` preserves the original code-only report and skips design checks.
- `--design required` overrides path selection. `--design-evidence /absolute/cases.json`
  implies required, even for non-UI paths, and conflicts with `off`. Expect two extra
  model calls for valid cases. This is user-attested evidence, **not** auto-capture.
- `--design-only --design-evidence /absolute/cases.json` resumes without checkout,
  code calls or synthesis. Both Git tips and their history must already be local.
  A clean tree is not required in this mode. Its default filename ends in `-design.md`.

Follow [PR screenshot evidence](references/design-review.md) before supplying a manifest.
Use only user-approved local evidence. Inform the user of the two providers and cost;
never discover screenshots from PR text, authenticate to a preview or execute a PR build.

## Execution rules

- Use the runner's default of 1,800 seconds per CLI invocation for each reviewer and
  synthesis. Pass `--timeout` only when the user explicitly requests a different value.
  Never shorten it to fit a tool-call, turn, or foreground execution limit.
- If the runner may outlast a foreground tool call, launch it as a managed background
  process from the outset and retain its process ID (the tool's `session_id`). A tool wait
  expiring is not a reviewer timeout: leave the runner running and retrieve its result
  through the completion notification or managed process status.
- Do not report the review as complete until the runner has exited, the report has been
  verified, and the original checkout has been confirmed restored. Name each failed
  reviewer or synthesis section even if the runner exits zero.

## Procedure

1. For full reviews, follow the `github` skill's PR review preflight: inspect checkout status and the worktree
   list, and record the PR head, base and changed-file set. Run only from a clean checkout
   where switching is allowed. If none is suitable, follow `git-worktree-safety`'s clean
   automation procedure: obtain permission first, use a detached temporary worktree, and
   pass an absolute `--output` path outside it. Do not clean or switch a shared checkout.
2. Record the runner checkout's starting branch and HEAD (or detached HEAD) before launch.
   Let all four reviews and synthesis finish. Do not replace failed sections manually.
   If metadata parsing fails before checkout, verify process exit and unchanged checkout
   before retrying. Parse successful `gh --json` and `--jq` lookups from stdout alone:
   stderr advisories can invalidate otherwise valid output. Retain stderr for command failures
   and preserve the combined reviewer logs in the report.
3. After exit, verify all four original verdicts and the synthesis against the recorded PR
   scope, then recheck the live PR head and base. Verify checkout restoration before removing
   any temporary worktree, and verify the original shared checkout and worktree list afterward.
   Apply the `github` skill's reporting rules: lead with the unique explicit P0/P1 counts;
   keep `important`, `nit`, and other native labels without inventing a mapping. Return the
   absolute report path and identify failed or incomplete sections and unverified runtime
   checks separately. If the report or checkout cannot be verified, report the blocker.

The script invokes these configurations:

- Claude Code: `claude --permission-mode auto -p --model claude-opus-5-5 --effort high`, once
  for each of `/review <PR_URL>`, `/security-review <PR_URL>`, and `/code-review <PR_URL>`.
- Codex: `codex --yolo review` with these arguments and `--base <remote-base>`:

  `-c 'model="gpt-6.3-astra"' -c 'model_reasoning_effort="high"' -c 'service_tier="default"'`

- Summary: an ephemeral `codex --yolo exec` call with the same Codex model, effort, and tier.

## Preconditions and safety

- Require `gh`, `claude`, `codex`, `git`, and `python3` on `PATH`.
- Require successful `gh auth status`, `claude auth status`, and `codex login status` checks.
- Require the current Git repository's GitHub owner/repository to match the PR URL.
- Never force checkout, discard changes, or modify global CLI configuration.
- Treat each reviewer independently. A timeout or nonzero exit becomes a clearly labeled error
  in that section while later reviewers continue.
- Restore the original branch or detached commit after the reviewer invocations. If restoration fails,
  print a prominent warning and retain the report.

## Output contract

Full runs write the title, URL, UTC execution timestamp, model options, four raw-result sections
and a code-only cross-review summary. Preserve individual verdicts. Unless disabled, check the
separate UX Design Review section, including single-reviewer findings. For design-only runs
verify that section and the current PR tips instead of expecting checkout or code reviews.
Report `BLOCKED` and `PARTIAL` even on exit 0. In required mode either returns 1 after the
report is written; coverage, not finding severity, gates success. Usage/preflight errors return 2.
