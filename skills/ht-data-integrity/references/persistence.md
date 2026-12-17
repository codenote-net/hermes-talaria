# Persistence checks

## Choose the smallest meaningful experiment

Write down the initial records, ordered actions, expected persisted state and reader
for each case. Use a fixed clock, keys, units and synthetic sentinels. Include an
unrelated record that must survive. Compare exact identities, values and multiplicity,
not just totals, row counts, status codes or a writer's in-memory view. Derive expected
values independently, not by calling the production calculation twice.

Example contract: one credit per `(account, event ID)`, including retries. Each account
starts at 100 cents. Each event below credits 25 cents. Only apply this policy if
specified; a duplicate may return a different status while leaving the same state.

| Action in order | A balance | B balance | Stored effects |
| --- | ---: | ---: | --- |
| Credit A, event x | 125 | 100 | A:x once |
| Retry A:x after reconnect | 125 | 100 | A:x once |
| Credit A, distinct event y | 150 | 100 | A:x and A:y once each |
| Credit B, event x | 150 | 125 | Previous effects plus B:x once |

Keep the last case only for account-scoped keys. Test conflicting payloads only with
an explicit conflict policy. Independently exercise distinct events without a retry
so a failed retry does not mask a broken positive control. For other contracts:

- **Atomic writes:** prove a normal commit first. Use a deterministic supported failure
  point after the first write and before completion. Prove the point was reached and
  inspect all affected records after the application's own recovery. A test harness
  rollback must not erase evidence of a partial commit.
- **Constraints and transitions:** pair a legal operation with a prohibited one. Verify
  the specified error and unchanged state. Distinguish statement failure from full
  rollback. For races use independent sessions and bounded barriers, not timing sleeps.
  Record each session's isolation and commit order; check the allowed final outcomes.
- **Precision and time:** use exact minor units or the prescribed decimal scale,
  rounding mode and time zone. Include a boundary and a nearby valid control. Distinguish
  local dates from instants; do not invent a daylight-saving conversion policy.
- **Upgrade, restore or file replacement:** use only project-supported routines on
  synthetic, disposable inputs. Verify source version, record mapping and a fresh
  read after recovery into a separate empty destination. Compare original identifiers,
  amounts and relationships. Do not run operational migration or restore commands on
  an existing store. No destructive crash, disk exhaustion or host fault injection.

## Isolate the actual writer

Trace path and connection construction, environment fallbacks, pooling, background
jobs and cleanup before starting anything. Require an explicit private destination
and a fail-closed test setup: no ambient connection strings, default user directories,
shared caches, real backups or symlink escapes. Check every connection, not just the
reader. If the destination cannot be confined before the first write, stop `BLOCKED`.
Use freshly generated records or private copies of reviewed, demonstrably synthetic
project fixtures, including upgrade seeds. Tracked does not imply synthetic. Reject
real exports, anonymized customer data and unknown provenance. Never mutate originals.
Every test run must own its data and close resources even on failure, leaving no files.

Check the test harness as well as the writer. An outer transaction, savepoint or
automatic rollback can hide a missing commit or recovery. Use a non-wrapped fixture
that allows real commits and independent reads before teardown, such as a private
SQLite file created by the test. Do not bypass application-managed transactions.
If the project cannot expose those boundaries safely, stop `BLOCKED`; never force a
commit or rollback in the harness to simulate application behavior.

- **SQLite:** use a new file under a private temporary directory per scenario. Include
  journal/WAL sidecars in cleanup. Verify database path, schema, transaction mode and
  relevant pragmas on actual connections. If relying on foreign keys, check
  `PRAGMA foreign_keys` per connection; do not silently enable it to hide a writer
  misconfiguration. Open a separate reader on the same file with a fresh snapshot.
  Preserve the application's connection lifecycle: closing a writer with pending
  changes can silently roll them back. After application recovery, inspect transaction
  state before cleanup. For reusable writers, perform a legitimate subsequent write
  on that same connection and reread independently: only the valid effect may commit.
  Close the writer yourself only for explicit reconnect scenarios or final cleanup.
  Do not use `:memory:` to demonstrate persistence, locking or cross-session behavior.
- **PostgreSQL:** use only an explicitly authorized, disposable local instance via an
  isolated local socket. Verify instance, database, role, search path and isolation.
  Require an existing project fixture that supplies this instance to normal discovery
  and the retained test on every run, with independent sessions, fresh snapshots and
  verified teardown. If absent, unsafe or skipped, stop `BLOCKED`. Never provision an
  ad hoc server, rely on a shared rollback wrapper or substitute SQLite.
- **Files and desktop apps:** redirect the whole profile and all outputs to scratch
  before startup. Reopen the file through an independent reader. A successful rename
  or process restart alone does not prove survival of power loss.

Use the matching project runner and storage engine regardless of language. No other
language toolchain is required. Bound lock waits, retries and worker lifetimes; stop
if workers or writes can escape cleanup. Report the actual guarantee tested.

## Prove the assertion can fail

Use an existing test seam or a disposable test-only fixture to introduce one known
incorrect state after a real write and before the independent read, for example an
extra credit to the synthetic account. Never modify real application sources or
shared stores. Verify that the incorrect state actually persisted and that it alone
explains the failure. Apply the same perturbation to the old and proposed suites in
separate copies, using the same synthetic inputs. If the old suite lacks the case,
run the same scratch scenario without the proposed assertion alongside the old suite
and report that distinction. A setup exception, rejected injection, timeout or fake
return value is not detection. Discard all instrumentation. Never use injected data
as evidence of a product defect. For a real failure reproduce on untouched HEAD code
with a clean test and no perturbation.

## Engineering foundations

- The [PostgreSQL transaction tutorial](https://www.postgresql.org/docs/current/tutorial-transactions.html)
  illustrates all-or-nothing updates and visibility. Check both sides of a write from
  another session rather than trusting a successful response.
- [SQLite transaction semantics](https://www.sqlite.org/lang_transaction.html) describe
  reader snapshots and the single concurrent writer. Use fresh reads and record the
  actual interleaving rather than generalizing to other engines.
- SQLite documents [connection-specific foreign-key enforcement](https://www.sqlite.org/foreignkeys.html)
  and [private in-memory databases](https://www.sqlite.org/inmemorydb.html). These
  motivate checking writer settings and using a real file for reconnect tests.
- Synthetic-only fixtures, independent negative controls, human decisions and the
  one-test edit limit are local safeguards, not requirements of the database engines.
