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
| Decision table | A discount requires both membership and a coupon | Compare both present, each alone and neither. A case with both alone cannot distinguish AND from OR. |
| State transitions | Only pending orders can be cancelled | Check pending → cancelled and rejection from shipped, including unchanged stored state if required. |
| Negative testing | Invalid input must fail before charging | Check the specified failure and absence of charges in a local fake ledger. |
| Regression testing | An accepted incident fix requires duplicate callbacks to be harmless | Replay the minimal sequence twice and assert a single recorded effect. |

Do not infer unspecified behavior for fractions, nulls, retries or error messages from
these examples. An incident supplies a scenario, not necessarily an approved resolution.
Use independent literal examples or invariants. Do not copy a production formula into
an assertion or mock the decision under test.

## Worked comparison

Suppose the contract accepts integer quantities 1–10. Tests assert acceptance at 1 and 5
and rejection at 11. The missing check is **10 → accepted**. A call that merely does not
throw is insufficient. If 10 is rejected twice under the documented conditions, preserve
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
