# Mutation analysis: prove the test made the difference

## Bound and isolate the experiment

Use one decision, one mutation and one focused suite. Default to ten minutes total
execution time unless the user explicitly sets a different budget. Always respect
stricter project or environment limits. Use the baseline duration to estimate whether
both comparison rounds and final checks fit. Cap each command by the remaining time.
If time is insufficient, stop `BLOCKED`, report elapsed time and remaining checks,
and suggest a narrower suite or an explicit budget for a new run. Never silently extend
the deadline, drop repetitions or start a suite-wide campaign to find one candidate.

- Inspect scripts, hooks, imports and side effects before running. Copy only reviewed
  regular sources, tests, fixtures and necessary non-secret build inputs. Exclude Git
  metadata, credentials, environment files, live data, prior results and build output.
  Never use symlinks or hard links back to the checkout. Do not inherit credentials.
- Use fresh writable directories, isolated caches, no network or automatic downloads,
  no snapshot recording and no shared mutable state. See offline reuse below.
- Keep runtime, seed, fixtures, test selection and build options fixed. The suite pair
  differs only by the proposed test. Rebuild compiled output from the intended inputs.
  For manual probes only, diff the subject copies: only the selected operator may differ.
  For native runs, keep production inputs identical and verify the selected mutant's
  identity and execution in fresh reports as described below. Do not require a mutated
  source tree for runtime instrumentation or bytecode changes. Block on ambiguous matches.
  Verify the mutated decision actually runs via coverage or a traced, unconditional
  call from an executed test. A separate witness probe can demonstrate the changed
  result but cannot by itself establish that the old suite exercised that decision.

## Offline dependency reuse

Use the same reviewed, version-matched dependency snapshot for each independent run.
Copy only the required offline inputs, never a whole user home or a writable shared cache.

- **JS/TS:** copy the required packages, including any needed pnpm store entries under
  `node_modules/.pnpm`, as independent files. Preserve layout and executable bits.
  Recreate relative links such as `.bin` shims and pnpm package links only between
  reviewed copies. Check every hop before creating links and verify resolution before
  running: the entire chain must stay inside this scratch project. Reject absolute,
  escaping, dangling or cyclic links. Never copy through links or share hard links.
- **JVM:** seed a private Maven local repository with the required artifacts, plugins
  and resolution metadata, or a fresh Gradle user home with compatible dependency cache
  entries. Run offline with that private repository or home. Exclude credentials, user
  settings, init scripts, locks and task outputs. Never write to the original caches.
  For `gradlew` or `mvnw`, also seed the private wrapper home with the verified matching
  distribution and launcher from the existing `wrapper/dists` layout and project wrapper
  files as applicable. Offline build flags alone cannot prevent wrapper downloads.
  If the pinned wrapper cannot start without fetching files, do not launch it.

Verify resolution stays within approved inputs. A missing test dependency or unsafe
runner blocks both methods. Only a mutation-specific limitation (for example, a missing
optional plugin) permits a manual probe with an independently verified offline runner.

## Worked example

A contract waives a fee for totals **at least 50**. Existing tests check 49 and 51.
Replace `total >= 50` with `total > 50` only in the disposable variant. Check the
public fee result at 50, not whether the code contains a particular operator.

| Suite | Original | Same mutant |
|---|---|---|
| Existing | Both tests pass | Both pass and exercise the comparison: survived |
| Add `waiver at 50` | All three pass | New assertion alone fails: expected true, got false |

Repeat each row from fresh state before proceeding. The new case distinguishes this boundary;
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

- [Hamlet, 1977, abstract](https://doi.org/10.1109/TSE.1977.231145): derive expected results from input/output specifications independent of implementation details.
- [DeMillo, Lipton and Sayward, 1978, abstract](https://doi.org/10.1109/C-M.1978.218136): the coupling effect suggests that tests detecting simple errors may also expose more complex ones.
- [Just et al., FSE 2014, abstract and introduction](https://homes.cs.washington.edu/~rjust/publ/mutants_real_faults_fse_2014.pdf): mutant detection correlated with real fault detection in the study, even after accounting for coverage. Use it as a proxy, not proof that a product is defect-free.
- [Stryker states and metrics](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/) and [equivalent mutants](https://stryker-mutator.io/docs/mutation-testing-elements/equivalent-mutants/): distinguish missed assertions from unexecuted code and behavior-preserving changes.
- [PIT basic concepts](https://pitest.org/quickstart/basic_concepts/) and [boundary operator](https://pitest.org/quickstart/mutators/): distinguish execution errors from test failures and choose a plausible boundary change.
- [Software Engineering at Google, ch. 12](https://abseil.io/resources/swe-book/html/ch12.html): test caller-visible behavior, not the implementation used to compute it.

**Local interpretation:** use a simple boundary change as a probe, not a guarantee of
detecting more complex errors.

**Local policy:** the one-mutant budget, disposable copies, repeated comparison, assertion-only
success criterion and test-only checkout changes are safeguards for this skill, not requirements
of the cited tools or paper.
