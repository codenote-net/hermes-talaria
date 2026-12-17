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

For **both SQLite and PostgreSQL**, preserve the application's connection lifecycle.
After application recovery and before teardown or pool reset, inspect the writer's
transaction state and read separately from a fresh snapshot. An unchanged reader
cannot rule out pending writes. For reusable writers, exercise the next legitimate
operation through the application on the **same physical connection**. Verify its
identity, success and independently committed state: only the valid effect may
persist. Check for both leaked writes and an unexpectedly aborted transaction.
Do not clear an error or close the writer to make the check pass. If required reuse
cannot be observed, stop `BLOCKED`. Reserve test-driven closure for explicit
reconnect cases and cleanup.

- **SQLite:** use a new file under a private temporary directory per scenario. Include
  journal/WAL sidecars in cleanup. Verify database path, schema, transaction mode and
  relevant pragmas on actual connections. If relying on foreign keys, check
  `PRAGMA foreign_keys` per connection; do not silently enable it to hide a writer
  misconfiguration. Open a separate reader on the same file with a fresh snapshot.
  Closing a writer with pending changes can silently roll them back.
  Do not use `:memory:` to demonstrate persistence, locking or cross-session behavior.
- **PostgreSQL:** use only an explicitly authorized, disposable local instance via an
  isolated local socket. Verify instance, database, role, search path and isolation.
  Require an existing project fixture that supplies this instance to normal discovery
  and the retained test on every run, with independent sessions, fresh snapshots and
  verified teardown. For example, a reviewed fixture creates a throwaway cluster
  in a private temporary directory, disables TCP, passes its private Unix socket
  and database directly to the clients, then stops and removes that cluster. Check
  driver transaction status and session identity (e.g. backend PID) across reuse.
  If absent, unsafe or skipped, stop `BLOCKED`. Never provision an ad hoc server,
  use ambient connection settings, rely on a shared rollback wrapper or substitute SQLite.
- **Files and desktop apps:** redirect the whole profile and all outputs to scratch
  before startup. Reopen the file through an independent reader. A successful rename
  or process restart alone does not prove survival of power loss.

Use the matching project runner and storage engine regardless of language. No other
language toolchain is required. Bound lock waits, retries and worker lifetimes; stop
if workers or writes can escape cleanup. Report the actual guarantee tested.

## Prove the assertion can fail

1. Bind one fault to the selected matrix row: record the key, action sequence,
   observation point and expected assertion. For replay, add an extra credit only
   **after the identical retry** and before its independent read. Leave first writes,
   distinct events and unrelated accounts untouched. A first-write assertion failing
   on generic corruption does not demonstrate retry coverage.
2. In disposable copies only, use an existing seam or a separate test-only wrapper
   around the real writer. For example, a runner hook calls the original writer,
   then on the selected retry alone commits the extra credit via an independent
   connection to the synthetic store. Never edit existing tests or application files,
   change the writer's transaction or fake a return value. Without a safe injection
   point, stop `BLOCKED`.
3. Trace the target call and confirm the exact persisted fault before crediting a
   failure to the named assertion. If the old suite omits the action, verify that
   absence and run a separate scratch driver with the same inputs and fault but no
   proposed assertion. Report this as missing coverage, not a fault executed by old
   tests. A hook that never fires on a supposedly exercised case is inconclusive.
4. Compare clean and challenged runs in fresh copies. Use the identical trigger and
   fault for the new test. Require unaffected controls to pass. An unrelated failure,
   rejected injection or timeout means `BLOCKED`.

Discard all instrumentation. Never use injected data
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
