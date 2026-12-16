# Mutation analysis: prove the test made the difference

## Bound and isolate the experiment

Use one decision, one mutation and one focused suite. Respect tighter project or user
limits. Default to ten minutes of execution in total; cap each command by the remaining
budget. Do not start a suite-wide campaign to find one candidate. Record elapsed time.

- Inspect scripts, hooks, imports and side effects before running. Copy only reviewed
  regular sources, tests, fixtures and necessary non-secret build inputs. Exclude Git
  metadata, credentials, environment files, live data, caches and generated output.
  Never use symlinks or hard links back to the checkout. Do not inherit credentials.
- Use fresh writable directories, isolated caches, no network or automatic downloads,
  no snapshot recording and no shared mutable state. Use existing dependencies only if
  safely available. If the project needs unsafe setup, stop rather than change it.
- Keep runtime, seed, fixtures, test selection and build options fixed. Compare diffs:
  the subject pair differs only by the selected operator; the suite pair differs only
  by the proposed test. Ensure compiled output is rebuilt from the intended inputs.
  Verify the mutated decision actually runs via coverage or a traced, unconditional
  call from an executed test. A separate witness probe can demonstrate the changed
  result but cannot by itself establish that the old suite exercised that decision.

## Worked example

A contract waives a fee for totals **at least 50**. Existing tests check 49 and 51.
Replace `total >= 50` with `total > 50` only in the disposable variant. Check the
public fee result at 50, not whether the code contains a particular operator.

| Suite | Original | Same mutant |
|---|---|---|
| Existing | Both tests pass | Both pass and exercise the comparison: survived |
| Add `waiver at 50` | All three pass | New assertion alone fails: expected true, got false |

Repeat the second row with fresh state. The new case distinguishes this boundary;
it does not prove the rest of the fee calculation correct. If the contract instead
allows only odd integer totals, the two comparisons agree for every allowed value.
Do not invent an even input outside that domain or exclude the mutant to raise a score.

## Interpret tools without conflating metrics

- **StrykerJS (JS/TS):** use an existing project invocation with a narrow mutation
  range. Match source path, location, original expression and replacement across runs.
  Inspect the report and failing test; a native `Detected` total can include timeouts.
- **PIT (JVM):** use the configured build integration. Match class, method, descriptor,
  mutator and instruction index against the same production build, not line alone.
  Confirm the killing test and reason. Bytecode mutations are not source patches.
- Disallow stale incremental results. If a report lacks failure attribution, obtain a
  focused replay of the same mutant or mark it inconclusive. Never combine a native
  before result with a manual after result. For a manual probe, record the source
  revision, file, symbol, exact substitution and test IDs. Do not report a native score.
- Separate killed, survived, uncovered, timed out, invalid and ignored outcomes. Flag
  suspected equivalence separately. When reporting native scores, include tool version,
  numerator, denominator and exclusions; compare only identical mutant sets and settings.

## Engineering foundations

- [Just et al., FSE 2014, abstract and introduction](https://homes.cs.washington.edu/~rjust/publ/mutants_real_faults_fse_2014.pdf): mutant detection correlated with real fault detection in the study, even after accounting for coverage. Use it as a proxy, not proof that a product is defect-free.
- [Stryker states and metrics](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/) and [equivalent mutants](https://stryker-mutator.io/docs/mutation-testing-elements/equivalent-mutants/): distinguish missed assertions from unexecuted code and behavior-preserving changes.
- [PIT basic concepts](https://pitest.org/quickstart/basic_concepts/) and [boundary operator](https://pitest.org/quickstart/mutators/): distinguish execution errors from test failures and choose a plausible boundary change.
- [Software Engineering at Google, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html): test caller-visible behavior, not the implementation used to compute it.

**Local policy:** the one-mutant budget, disposable copies, repeated comparison, assertion-only
success criterion and test-only checkout changes are safeguards for this skill, not requirements
of the cited tools or paper.
