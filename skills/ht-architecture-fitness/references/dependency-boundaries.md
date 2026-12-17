# Dependency boundaries in practice

## Choose a measurable boundary

Write the rule as “which callers must not depend on which targets, through which
kind of edge?” Cite the source of that decision. Preserve the difference between
source imports and runtime access, direct and transitive dependencies, production
and test code, type-only and value imports, and files and logical modules. For a
no-cycles rule, define nodes and edge types first; a one-way dependency is not a cycle.
Do not generalize one application's policy into a universal design pattern.

Use the existing project command and resolver. A standard-library parser is enough
only where the stated syntax and mapping fully define the rule. For example:

- **Python:** walk nested imports and every alias. For module boundaries use the
  resolution and controls below. An AST scan alone cannot prove runtime isolation.
- **JS/TS:** when already configured, use dependency-cruiser with the project's actual
  roots, aliases, extensions and type handling. Check both ends of a forbidden edge;
  `circular` is a different predicate. Inspect unresolved imports and exclusions.
- **JVM:** reuse ArchUnit with the real imported production classes and package scope.
  Verify expected classes were imported; never allow an empty selection to pass.
  Do not let a freeze store initialize or rewrite itself during verification.

## Prepare the full suite offline

Preserve the layout of every required workspace, fixture, test, source and runner
configuration. Compare routine discovery against the project's expected suites and
test IDs; omitted packages are not a green baseline. Rebuild compiled project inputs
from reviewed sources. Never reuse stale analysis results.

Dependencies may come from outside HEAD. Verify provenance, versions against project
pins and actual resolution before running. For example, stage a private read-only copy
of an already installed `node_modules` with self-contained links, or use a trusted
read-only Python environment outside the checkout with writes redirected to scratch.
Redirect JS runner caches to fresh scratch via supported runtime options. If a runner
requires `node_modules/.vite` or `.cache`, provision only its verified cache directory
as an empty writable directory inside the private copy before locking down package
files. Never follow cache links or make installed packages writable. If cache writes
cannot be isolated, stop `BLOCKED`.

Do not blindly relocate `.venv`; check interpreter paths, editable imports, launchers
and links for references back to the checkout. If inputs are missing, excluded or
unsafe, or require installation, downloads or changes to configuration, stop `BLOCKED`.

## Python import controls

For a module rule, resolve every absolute and relative import from the source's actual
package, including `__init__.py`. For `from . import x` the AST module is absent:
resolve the relative base first. Check the base and each imported name that resolves
to a submodule. `from storage import sql as db` can reach `storage.sql`, but an
ordinary attribute named `sql` is not necessarily a module. Verify against the package
map without importing application code. Match exact modules and policy-covered dotted
descendants, not lookalike prefixes. If relevant resolution is ambiguous, stop `BLOCKED`.

Exercise both a parent import of a forbidden submodule and a valid relative equivalent
where possible. Distinguish imports under a verified `typing.TYPE_CHECKING` guard
(including aliases) from its runtime `else` branch. For a value-only rule, require
the type-only example to pass and its unguarded counterpart to fail. For an all-import
rule both must fail. Respect explicitly narrower syntax-only rules and report exclusions;
do not claim general module coverage for them.

Check dynamic imports such as `importlib.import_module` and `__import__`, including
aliases. If the policy excludes them, report that limit explicitly. If included,
require a resolver and exercise allowed and forbidden dynamic targets without running
application code. Unresolved in-scope targets (including computed names) or missing
controls mean `BLOCKED`; unclear policy requires `NEEDS_HUMAN` outside audit.

## Compare identities, not totals

For direct dependencies use `(rule, canonical source, canonical target)`. For a
reachability ban use `(rule, protected source, forbidden destination)` and report a
witness path separately. A second route between the same endpoints is not new debt
under a pair-based rule. If approval covers only a particular route, include its
ordered canonical path; never expand that exception to all routes. Resolve unclear
approval granularity with the owner (`NEEDS_HUMAN` outside audit).

Include edge kind or member only when distinguished by the policy. For example,
moving an import behind `TYPE_CHECKING` preserves identity under an all-import
rule that treats both forms alike. Filter out excluded edges before comparison.
Resolve aliases and normalize separators without merging case-distinct modules. Line
numbers, whitespace, diagnostics and traversal order are not identities. For a cycle
policy based on participating edges, identify directed edges inside cyclic components,
including prohibited self-loops. Do not reduce a component to its size or node count.
If the required identity cannot be measured reliably, stop `BLOCKED`.

The default allowed set is empty. For legacy debt require an exact, reviewed list of
exceptions bound to the rule and scope. A permanent permitted dependency belongs in the
rule, not the temporary debt list. Never bless the discovered graph automatically.

Accept explicit owner approval in the invocation or a reviewed owner decision verified
at a trusted base revision predating the change. Obtain that revision independently
of the candidate branch (for example, a user-supplied reviewed base SHA). Read the
decision at that revision, not from the working tree. Cite the invocation or base
SHA and decision path. Require exact identities or a pinned, content-matched inventory.
Neither a branch's own approval claim nor a tracked freeze store suffices. If approval
is missing or unverifiable, return `NEEDS_HUMAN` outside audit and supply the
rule, scope and identities for the owner to approve on the next invocation. Rebuild
the inventory on retry and compare it to the approved set; stop for any new or
stale entries. Approval never authorizes rewriting the store or bypassing a guard.

- `current − approved` is new debt. Fail and list the new identities, even if the total fell.
- `approved − current` is stale debt. Flag it for removal in the same change that fixes
  the dependency. For a new test, fail with a distinct stale-exception diagnostic until
  the owner prunes the list. Do not call a removed edge a new violation. Do not update
  the list at runtime. Even for an existing ratchet with automatic pruning, stale
  entries at baseline require `NEEDS_HUMAN` outside audit; never run a store update.
- Check both differences independently. If the current checkout already has stale or
  unapproved entries, request reconciliation rather than changing the approved list.

Example: a team forbids direct imports from `orders` into `storage`. It has explicitly
accepted only `orders.legacy → storage.sql`. Moving that import down a line must not
matter. Removing it and adding `orders.checkout → storage.sql` must identify the latter
as new, even though the count did not change. The retired edge must not remain a free pass.

## Disposable controls

Use independent test fixtures or synthetic source inputs in disposable copies only.
Never edit real production files, fake analyzer results or weaken the predicate. Exercise
normal source discovery and resolution, not just a helper with a hand-written graph.
Keep the clean test separate from these controls. Use valid dependencies that resolve
and compile without executing application side effects.

| Input | Required evidence |
| --- | --- |
| Allowed neighboring edge | Source is analyzed; the guard passes. |
| New prohibited edge | An effective guard fails naming the expected identity. Only a genuine gap requires the old suite to pass. |
| Empty or missing protected scope | Check fails explicitly rather than passing with zero violations. |
| Approved debt moved only by lines | Identity remains accepted. |
| Swap one approved edge for a new one | Report both the new and stale identities in the same run. |
| Remove an approved edge, then reintroduce after pruning | Stale entry is detected; with a simulated pruned list in scratch, removal passes and reintroduction fails. |

The last three controls apply only to debt. Simulate pruning only in a disposable test
fixture, never in an existing exception store. For a cycle, use a harmless one-way edge
and then a return edge which closes the loop. For arbitrary-length cycle bans also
require `A → B → C` to pass, then add only `C → A` and require rejection of that
cycle with no reciprocal pair. A two-node check alone cannot prove this protection.
When self-loops are prohibited, separately add a resolved `A → A` to an otherwise
acyclic fixture. Require rejection naming that edge, not an import or build failure.

For reachability rules, use an unapproved pair and a resolved path `orders → shared → storage` with
**no direct** `orders → storage` edge. Verify both hops and require rejection naming
the protected source and forbidden destination. A direct-only check cannot establish
transitive protection. When only direct dependencies are forbidden and both hops are
permitted, require that same indirect path to pass and a direct edge to fail. Report
what was actually exercised; an unverified required case means `BLOCKED`.

For an approved reachability exception, first confirm its original route passes.
Keep it intact and add a second resolved route between the same endpoints through
a different intermediary, with no other violation. Verify both routes exist. For
route-specific approval require rejection naming the new, unapproved path, without
marking the original stale. For pair-based approval require both routes to pass.

## Engineering foundations

- The authors' [Building Evolutionary Architectures](https://evolutionaryarchitecture.com/)
  site describes explicit fitness and incremental evolution. [Thoughtworks' architectural
  fitness function](https://www.thoughtworks.com/radar/techniques/architectural-fitness-function)
  connects objective checks to continuing verification. Here one boundary gets one
  executable check; these sources do not mandate any particular dependency direction.
- [ArchUnit User Guide, §8.6](https://www.archunit.org/userguide/html/000_Index.html)
  describes freezing violations, ignoring line movement by default and reducing stored
  debt. Our explicit approval and stale-entry failure are local alternatives to automatic
  store updates, not ArchUnit defaults.
- [dependency-cruiser rule reference](https://github.com/sverweij/dependency-cruiser/blob/main/doc/rules-reference.md)
  distinguishes dependency predicates and circular relationships. Match them to the
  declared policy and installed version. Test-only edits, budgets and disposable controls
  are local safeguards, not requirements of either tool.
