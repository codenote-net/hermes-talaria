# Designing a reproducible property

## Start with the contract

Write “for every x in D satisfying P, observation R holds”. Name the caller and cite
why R must hold. An algorithm that copies the implementation is not an independent
oracle. A round trip can conceal two compensating faults; keep known examples too.

| Evidence | Candidate law | Trap |
| --- | --- | --- |
| Lossless codec on an approved alphabet | `decode(encode(x)) == x` | Not valid for a lossy format. Include empty, repeated and multibyte values when allowed. |
| Decoder guarantees only NFC output | For valid encoded inputs, check `isNFC(decode(bytes))` with an independent Unicode implementation | Even case-folded output can be NFC. Do not assert preservation of the input. |
| Round trip explicitly preserves text except for NFC normalization and returns NFC | `decode(encode(x)) == NFC(x)` using independent standard normalization | Do not normalize the actual result: that hides noncanonical output. Include composed and decomposed inputs. |
| Reapplying a canonicalizer is specified to have no further effect | `normalize(normalize(x)) == normalize(x)` | Constant output also passes. Check that the chosen fault actually violates this law. |
| Allocation preserves an integer total | Sum of shares equals the input amount | Define valid recipient counts, rounding and overflow first. Conservation alone does not guarantee fairness. |

For example, for a lossless codec restricted to strings of length 0 through 3 over
`a`, `é` and `猫`, generate each length and the Cartesian product of characters in
that order. There are 40 strings including the empty one. Test each independently.
For the negative control, substitute `a` for the decoded result of `a猫` in a throwaway
copy of the test. The equality assertion must reject it. A crash is not detection.

## Bound and observe the generator

- Prefer a compatible installed framework such as fast-check or jqwik. Inspect the
  locked version and runner settings. Use fixed replay inputs for the committed test;
  do not depend on global random state, current time, network or machine locale.
- Without optional tooling, use a deterministic bounded enumeration (lengths, ranges,
  products or valid transition sequences) with the existing runner. Label a subset as
  such. Do not invent a random engine, bypass a required framework or switch methods
  after a failed run. If only hand-picked examples are meaningful, recommend
  `/ht-tests-expand` before running anything (`NO_CHANGE` outside audit, `AUDITED` in audit).
- Default total time: 10 minutes from non-audit entry through cleanup. An explicit
  finite positive user budget replaces the default in either direction; respect tighter
  project and runtime caps. Report the effective limit. Reserve cleanup time and bound
  each command by remaining time. If required runs cannot fit, finalize `BLOCKED`, name
  unfinished checks and suggest a narrower valid scope or an explicit larger budget
  within the caps. Never extend it automatically or skip verification to fit.
- Per property run: at most
  100 accepted inputs including explicit boundaries, 10 discarded attempts and 50
  reduction attempts per failure. Use tighter project or user limits. If a required
  limit cannot be enforced, stop. Disable automatic shrinking if necessary and use
  bounded manual reduction instead. Never silently truncate a required partition.
- Generate valid inputs by construction. Include deterministic witnesses for required
  partitions so random luck cannot decide acceptance. Count executed assertions by
  partition, not just generated rows; reject empty loops, skipped predicates, missing
  awaits and exhausted filters. Use a runner report, test-local checks or a traceable
  exhaustive iteration with unconditional assertions. Never edit away a failing case.
- When an existing property lacks counts, instrument only a disposable copy of its
  test. Count by partition at the assertion, not at input generation. Preserve the
  generator, seed, predicate, evaluation order and failure propagation. Compare with
  the untouched run under identical replay settings. Extra witness inputs cannot
  establish what the original generator exercised. If instrumentation changes the
  outcome or counts remain unverifiable, return `BLOCKED`. Never transfer probes.
- Clone mutable arguments before calling the subject. Reset state between examples,
  including shrink attempts. Keep asynchronous work inside the runner's lifecycle.

## Replay receipt

Record the revision, tool and runtime versions, generator definition and order, bounds,
accepted/discarded counts, partition evidence, reduction attempts, command and test ID.
For random generation retain the seed and all framework-specific replay data (such as
fast-check's path and, for command sequences, replayPath). For enumeration retain the
range or alphabet, traversal order and failing index. Mark inapplicable fields explicitly.

On failure retain the original counterexample when available and the smallest confirmed
witness found, not a claim of global minimality. Try shorter sequences or simpler values
within the contract. Stop reducing when no candidate preserves the violation or the
reduction limit is reached; reserve time for direct replay. A seed alone is insufficient:
include a concrete synthetic input in the standalone reproducer. If it cannot be shared
safely or the reproducer is incomplete, return `BLOCKED` and omit unsafe details
from the receipt. This takes precedence over reporting replay data.

## Engineering foundations

- Claessen and Hughes, [QuickCheck: A Lightweight Tool for Random Testing of Haskell Programs](https://www.cs.tufts.edu/~nr/cs257/archive/john-hughes/quick.pdf):
  the tester controls the input distribution through generators. Pair a stated property
  with an explicit distribution and check which cases actually ran. Bounded deterministic
  enumeration is our fallback, not a claim to reproduce randomized QuickCheck.
- fast-check's [Properties](https://fast-check.dev/docs/core-blocks/properties/) explains
  generators, preconditions and predicates and warns about mutating inputs. Preserve
  the original for comparison and replay. Its [model-based testing guide](https://fast-check.dev/docs/advanced/model-based-testing/)
  illustrates why command replay can need more than a seed. Check the installed version;
  these parameters are not universal across libraries.
- The limits, test-only scope, negative control, double replay and unchanged-checkout
  defect handoff are local safeguards, not requirements imposed by those sources.
