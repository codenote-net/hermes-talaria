# Defensive control evidence

## Define the claim before grading it

Use one owner-approved decision and one bounded flow. Record the actor, protected
asset, operation, trust boundary, required outcome, relevant build or configuration
revision and environment. Split distinct outcomes into separate rows. Record the
source and version of the rule. If referencing ASVS, use an exact versioned ID from
an approved copy, not a guessed number. Project requirements can stand alone.

Use only the authorized inventory. Examples of evidence to request, not universal
requirements or instructions to explore the target:

| Scope | Match the approved rule to |
| --- | --- |
| Authorization and tenant separation | Actor/action/resource matrix, owner decision and matching allow/deny test results |
| Session lifecycle | Required expiry or revocation transition and synthetic policy-test observations |
| Input handling | Declared validation boundary, accepted/rejected data classes and validator results |
| Confidentiality and logging | Data classification, approved encryption policy or redaction contract and sanitized verification records, never keys or raw logs |
| Files and Electron IPC | Approved caller and capability inventory, isolation requirements and platform-specific defensive test records |

For Electron, keep sender authorization, context isolation and sandboxing separate.
A setting for one cannot establish another. For a desktop or non-web control, prefer
applicable platform guidance and the approved project contract over forced ASVS labels.

## Private matrix

Use one row per scoped expectation:

`rule/version | owner | boundary/action | expected | evidence ID/revision | observed | disposition | next decision`

- `EVIDENCED`: a trusted, independently produced record matches the rule, target,
  revision, environment and required freshness. It identifies the executed assertion
  and matching result. Limit the claim to that observation.
- `FAILED`: comparable, attributable evidence explicitly contradicts the requirement.
  Report the discrepancy privately, not as a confirmed vulnerability. A failed runner,
  missing file, stale record or absent test is not such evidence.
- `UNKNOWN`: applicability, approval or evidence is missing, ambiguous, stale, skipped,
  contradictory or unverifiable. Preserve conflicting observations for the owner.
  A checklist mark, configuration flag, test name, generated summary or green suite
  alone cannot establish runtime behavior. Never mint an approval from branch text.
- `APPROVED_NA`: the responsible owner explicitly excludes this exact scope with a
  reason and valid decision reference. Require any specified expiry to remain valid.
  Missing approval means `UNKNOWN`, not failure. A waiver of an applicable risk is not
  non-applicability. Record the waiver separately without changing the observation.

Use owner evidence supplied in the authorized request or independently verified
reviewed records from a trusted revision. A candidate change cannot approve itself.
Do not silently discard an applicable failed observation when later evidence conflicts.
Escalate credible adverse evidence and sensitive unknowns privately. Never post to a
PR, issue or external service. If the channel is not approved for details, withhold
sensitive content and request a private route. Return only the status, safe identifiers
and aggregate counts. Apply this limit even on early exits and failed checks.

Reconcile every scoped row to exactly one disposition. Report counts separately, not
a global security score. Compare only like scopes and versions. To claim closure,
require fresh independent evidence for the exact previously missing or failing row;
a validator passing its own tests does not establish the underlying control.

Example: for an approved synthetic export policy, a current receipt confirming that
an authorized member can export is `EVIDENCED` for that row only. A missing denied-role
receipt is `UNKNOWN`. A signed, in-scope exclusion for an absent desktop component
is `APPROVED_NA`. A current record explicitly showing the wrong decision is `FAILED`.
Keep each decision tied to its own evidence, not to a row count or a sibling result.

## Paired synthetic checks

Use the project's existing offline test command and language. No framework or second
toolchain is required. Keep fixtures local, fictitious and deterministic. Examples:

- For a pure policy, compare an approved action and its denied neighbor, varying only
  the stated decision input. Exercise the actual policy function. Require the specific
  expected decision; an exception, skipped call or deny-everything result is not proof.
- For an evidence validator, compare a valid owner-approved exclusion with the same
  synthetic record lacking approval. Require `APPROVED_NA` and `UNKNOWN` respectively
  only when the local contract uses those values. Preserve project-specific terminology.

## Check assertion sensitivity

Use a separate test-only observer in disposable copies. For example, a test runner
extension can wrap a single test's assertion method in memory for that invocation.
Trace the real validator call, input and correct result. At the selected assertion
only, pass a known wrong observation to the original assertion, keeping its expected
value and predicate unchanged. Confirm the exact substitution reached that assertion
and restore the method even on failure. Do not edit existing files, replace a policy
decision, disable a guard or send a request. Unaffected controls must pass.

Classify each required case separately:

- **Covered:** the intended assertion fails specifically on the wrong observation.
  Require this for every required case to claim equivalent coverage.
- **Weak:** the wrong observation demonstrably reached the assertion but it still
  passed. For example, a non-null check accepts either disposition. This is a gap.
- **Absent:** trace normal discovery and calls to prove the case is missing. Exercise
  the same input and observation separately in a scratch driver. Do not credit that
  driver as an existing assertion.
- **Inconclusive:** a hook did not fire on an exercised case, no safe observation
  point exists, or another failure obscures the result. Stop `BLOCKED`.

For a weak or absent case require the new test to reject the identical wrong value
for that input. Discard instrumentation. A substituted observation is never evidence
of a failed security control.

## Engineering foundations

- [OWASP ASVS 5.0.0](https://owasp.org/www-project-application-security-verification-standard/)
  explains version-qualified references. Bind a verification record to the actual
  requirement version rather than assuming stable numbering across releases.
- The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
  recommends least privilege, default denial and permission checks on every request.
  A single allowed example cannot demonstrate enforcement of the whole decision table.
- [Electron security guidance](https://www.electronjs.org/docs/latest/tutorial/security)
  distinguishes IPC sender checks, sandboxing and context isolation. Review separate
  evidence for each applicable control.
- [NIST SSDF](https://csrc.nist.gov/Projects/ssdf) emphasizes addressing root causes
  to prevent recurrence. Keep reusable regression evidence for one explicit contract.
  The disposition names, static default, private handling and test-only scope are local
  safeguards, not an official compliance assessment or requirements of these sources.
