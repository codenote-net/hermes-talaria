---
name: ht-pr-multi-review
description: Review a GitHub pull request with Claude Code CLI `/review`, `/security-review`, and `/code-review` plus Codex CLI review, then aggregate independent results and shared findings into one Markdown report. Use when a user invokes `/ht-pr-multi-review` with a PR URL, requests a multi-model PR review, or wants Claude and Codex review results compared.
---

# PR Multi Review

Run the bundled deterministic script. It validates the GitHub PR URL and CLI authentication,
checks out the PR, executes every reviewer with an independent timeout, restores the original
checkout, and writes one report even when individual reviewers fail.

## Usage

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

1. Run the script from a clean checkout of the PR's repository. The script refuses to switch
   branches when tracked or untracked changes exist.
2. Record the original branch and HEAD commit (or the detached HEAD commit) before launch.
   Let the script finish all four reviews and synthesis. Do not replace failed sections
   manually; their exit, timeout, or authentication errors are part of the report.
3. After exit, read the generated report and check all four reviewer sections and the
   synthesis. Compare the current checkout to the recorded branch and commit, or confirm
   HEAD is still detached at the recorded commit. Return the absolute report path and name
   any failed sections. If the report or checkout cannot be verified, report the blocker.

The script invokes these configurations:

- Claude Code: `claude --permission-mode auto -p --model claude-opus-5-5 --effort high`, once
  for each of `/review <PR_URL>`, `/security-review <PR_URL>`, and `/code-review <PR_URL>`.
- Codex: `codex --yolo review` with these arguments and `--base <remote-base>`:

  `-c 'model="gpt-6.3-astra"' -c 'model_reasoning_effort="high"' -c 'service_tier="standard"'`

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

Write the title, URL, UTC execution timestamp, exact model options, four raw-result sections, and
a final cross-review summary. Preserve reviewer output as returned; do not present the generated
summary as a replacement for the individual evidence.
