# Design a test from a rule

Write one row per relevant case: **source → input or prior state → expected effect →
existing test ID or gap → result**. Use the narrowest existing layer that exposes the
contract. A unit test can check a price calculation; a fake repository cannot prove a
real transaction rolls back. Use an isolated integration, contract or end-to-end test
when that boundary matters. If none can run safely, report the limitation.

## Choose a technique, not a quota

| Technique | Example given an explicit rule | What to check |
|---|---|---|
| Boundary values | Integer quantities 1 through 10 inclusive | Compare 0, 1, 2 and 9, 10, 11. Add only missing distinctions. |
| Equivalence partitions | All positive quantities up to 10 use one rate | One representative such as 5 suffices for the interior rate. |
| Decision table | Apply a discount if and only if both membership and a valid coupon are present | Expect a discount with both, none with either alone or neither. |
| State transitions | Cancellation moves pending orders to cancelled and rejects shipped orders without changing them | Check pending → cancelled and rejection with shipped → shipped. |
| Negative testing | Invalid input must fail before charging | Check the specified failure and absence of charges in a local fake ledger. |
| Regression testing | An accepted incident fix requires duplicate callbacks to be harmless | Replay the minimal sequence twice and assert a single recorded effect. |

Do not infer unspecified behavior for fractions, nulls, retries or error messages from
these examples. An incident supplies a scenario, not necessarily an approved resolution.
“Only pending orders can be cancelled” alone does not guarantee success for a pending
order. Ask about other eligibility conditions before asserting that transition.
Use independent literal examples or invariants. Do not copy a production formula into
an assertion or mock the decision under test.

## Worked comparison

Suppose the contract accepts integers 1–10 inclusive and rejects other integers. Tests
assert acceptance at 1, 2, 5 and 9 and rejection at 0 and 11. The missing boundary check
is **10 → accepted**. A call that merely does not throw is insufficient. If 10 is
rejected twice under the documented conditions, preserve
the failing assertion, not a test that expects rejection.

For a passing addition, optionally replay a known-bad variant in a private temporary
directory outside the checkout. Use only necessary, reviewed regular files from the
starting revision, synthetic inputs and your test addition. Never copy a checkout,
credentials, environment files, customer data, links or local artifacts. Apply the same
isolation rules as the baseline. Remove only your temporary artifacts on every exit;
report cleanup failure as `BLOCKED`.

For example, make only the copy reject 10. Confirm the changed result before comparing
both suites against it. If the original suite passes and only the added assertion fails
for that reason, detection is verified. If the new case runs but misses the change, stop
`BLOCKED`. If the old suite detects it too, reassess the gap; do not claim incremental
detection. A broken copy or unsafe setup means unverified, not a defect. This optional
experiment never substitutes for running the real suite against unchanged code.

## Engineering foundations

- [ISTQB CTFL v4.0.1, §4.2](https://istqb.org/certifications/certified-tester-foundation-level/): use partitions, boundaries, decision tables and state transitions to select cases. The integer example uses three-value boundary analysis.
- [Kent Beck, *Test Driven Development: By Example*, preface](https://www.informit.com/store/test-driven-development-by-example-9780321146533): borrow the red step to make a violation visible. A build error alone is not evidence of a contract violation.
- [Erik Kuefler, *Software Engineering at Google*, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html): organize assertions around caller-visible behavior rather than one test per method.
- [*Productive Coverage*, abstract](https://research.google/pubs/productive-coverage-improving-the-actionability-of-code-coverage/): uncovered code varies in value. Prioritize meaningful gaps rather than a percentage; this skill does not implement the paper's ranking algorithm.

Further reading: Myers, Sandler and Badgett, [*The Art of Software Testing*, ch. 4, “Test-Case Design”](https://doi.org/10.1002/9781119202486.ch4).

**Agent-specific limits:** one rule per run, an independent source for expected results,
human clarification for ambiguity and a test-only handoff for confirmed failures are
local policy. The skill stops before TDD's green and refactoring steps.
