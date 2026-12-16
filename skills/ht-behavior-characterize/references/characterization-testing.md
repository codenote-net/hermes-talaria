# Characterization testing in practice

A characterization test records an effect visible to a caller so that a later change
makes a difference visible. Start at the narrowest existing boundary that still exhibits
the effect: a returned value, persisted record, emitted event or public error.

## Decide what to protect

Suppose an order form accepts quantities 1 through 10. Existing tests exercise 1, 5 and 11.
The exact upper bound is an interesting gap, not evidence of what the limit should be.

| Evidence for input 10 | Classification | Action |
|---|---|---|
| The approved rule includes 10 and repeated calls accept it. | Specified | Cite the rule and assert acceptance. |
| Repeated calls accept 10, with no rule or conflicting evidence. | Observed | Record “currently accepts 10”, not “10 must be valid”. |
| The rule includes 10 but the form rejects it, or equivalent callers disagree. | Disputed | Show the counterexample and ask which behavior is intended. |
| The outcome varies with unexplained state. | Unknown | Isolate the cause or stop; do not choose the most frequent result. |

Look at the assertion, not just the inputs. A test that calls the form with 10 but
only checks that it does not crash would miss a silent rejection. Conversely, a table-driven
test needs no duplicate if the relevant row actually ran, checked the result and passed.

## Keep the observation meaningful

- Use literal expected values from the evidence. Recomputing a total with the same helper
  as the code under test reproduces its mistakes. Do not assert a rounding policy if the
  examples suggest an accounting error.
- Control time, random input and mutable state with existing fixtures. If a receipt has a
  generated ID, check the relationship between the returned and stored IDs rather than
  freezing a random value. Do not strip fields or sort results to hide unexplained drift.
- Check effects, not private calls. For cancellation, verify the visible status and lack
  of a new charge in a local fake ledger, not how often a private method was invoked.
- A test seam is a place where a dependency can be substituted. If the only path would
  charge a real account, do not invoke it. Identify the dependency and suggest a separate
  change to inject a fake; do not introduce the seam in this task.

## Isolate probes and variants

Never copy the checkout wholesale. In a private temporary directory outside it, bring
only reviewed, necessary regular files from the starting commit. Add only your probe,
synthetic fixtures and candidate test changes. Exclude secrets even if tracked, `.env`
files, customer data, Git metadata, links and local ignored or untracked files. Use no
live integrations. Clean up on success and failure.

## Check that the test can detect a change

Change only the disposable copy to reject 10. Confirm the changed result, then run the
old and expanded suites against that same variant. Never ship the variant.

- **Verified:** the old suite passes and the new assertion fails specifically on 10.
- **Miss:** the new case runs but passes despite the changed result. Return `BLOCKED`.
- **Already detected:** if the old suite catches the change, check for equivalent
  baseline coverage. Return `NO_CHANGE` only after confirming it and safely removing
  just your duplicate addition with no intervening edits. Otherwise return `BLOCKED`.
- **Unverified:** unsafe setup, a broken variant build, timeout, missing fixture or
  unrelated failure proves nothing. Explain the limitation. This optional check alone
  does not prevent `ADDED` when all required checks pass.

Further reading: Michael Feathers, [Working Effectively with Legacy Code](https://www.informit.com/store/working-effectively-with-legacy-code-9780131177055), especially the seam model.
