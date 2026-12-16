# From symptom to regression guard

## Work backward from a contract

Suppose the contract allows 1–10 items for both cart and import, but a preview must
contain fewer than 10. The cart rejects 10. Is the UI parsing a string incorrectly,
or is the shared quantity predicate exclusive at the upper bound?

| Probe before the fix | Result in this example | What it establishes |
|---|---|---|
| Cart with integer 10, twice | Rejected | Repeatable mismatch, even without text input |
| Import with integer 10 | Rejected | A second caller violates the same rule |
| Shared predicate with 10 | False | The failure occurs before either caller handles the result |
| Cart and import with 9 and 11 | Accept 9, reject 11 | Controls on either side of the boundary |
| Preview with 10 | Rejected | Correct under a different contract; not an affected sibling |

Trace both callers to the predicate and inspect the comparison. If the predicate uses
`< max` where the shared contract includes `max`, the defect class is **exclusive
comparison at an inclusive boundary**. Correct that comparison, not the cart message.
Do not replace every `<` in the repository. If preview shares that predicate too,
first establish how to preserve its different rule; ask before changing a public contract.

Run the identical cases after the patch. Cart and import must now accept 10; all controls
must be unchanged. Keep caller-level regression assertions. Report two affected callers
out of three checked in this example, not that all boundary defects are eliminated.
A passing test for the helper alone cannot establish either caller's behavior.

## Decide what belongs in the fix

- If an older characterization asserts that cart rejects 10 while the approved rule
  requires acceptance, ask whether that observation should be superseded. A passing
  baseline does not resolve this conflict. Leave the old assertion intact.
- If cart and import each implement their own exclusive comparison, reproduce both
  failures twice and trace both comparisons. When both paths are authorized, correct
  both and require both to pass. No new abstraction is necessary. Preserve preview's
  different rule. If only cart is authorized, request scope approval before patching.
- If that scope check stops the run after a new cart test reproduced twice, leave the
  failing test for the next run. Do not retain a failed setup or a speculative probe as
  regression evidence. A supplied reproducer is always preserved, even if inconclusive.

## Handoff and failure boundaries

A `DEFECT_FOUND` report should identify the test path, rule, command, inputs and mismatch.
Check the actual diff against HEAD, including the full contents of any new test. A newly
added parameter row is acceptable if all previous rows and expectations remain intact.
If a supplied file needs changes, leave it intact and add any necessary controls separately.
A report without an executable example can still guide a new local regression test.

If the first failure is a missing fixture, do not infer a product defect. If an attempted
fix changes a control, stop and withdraw only your own patch when safe. Preserve the
original failing handoff. Record any paths not exercised and the next decision needed.

## Engineering foundations

- [Google SRE, Effective Troubleshooting](https://sre.google/sre-book/effective-troubleshooting/): compare competing explanations against observations. Here, a second entry point and a direct integer input distinguish shared logic from UI parsing.
- [Kent Beck, *Test Driven Development: By Example*, preface](https://www.informit.com/store/test-driven-development-by-example-9780321146533): use a failing test followed by a passing one to constrain the change. This skill requires a specific contract failure, not just a red build.
- [Michael Feathers, Characterization Testing](https://michaelfeathers.silvrback.com/characterization-testing): use existing behavior to detect collateral changes. An observation alone cannot justify a new expected value.
- [Erik Kuefler, *Software Engineering at Google*, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html): protect caller-visible outcomes rather than the internal comparison or number of helper calls.

**Agent-specific limits:** one cause per invocation, repeated reproduction, an unchanged
handoff, a passing control and human decisions on scope or data semantics are local rules.
This is not a full incident investigation or a mandate to refactor after the fix.
