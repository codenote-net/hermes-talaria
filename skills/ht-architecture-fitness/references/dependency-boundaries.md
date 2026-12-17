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

- **Python:** for an explicitly syntactic import rule, walk all relevant source ASTs,
  including nested imports, every alias and `from` imports. Resolve relative names
  against the package when in scope. Check exact package names and dotted descendants,
  not prefix lookalikes. An AST scan alone cannot prove runtime isolation.
- **JS/TS:** when already configured, use dependency-cruiser with the project's actual
  roots, aliases, extensions and type handling. Check both ends of a forbidden edge;
  `circular` is a different predicate. Inspect unresolved imports and exclusions.
- **JVM:** reuse ArchUnit with the real imported production classes and package scope.
  Verify expected classes were imported; never allow an empty selection to pass.
  Do not let a freeze store initialize or rewrite itself during verification.

Prefer existing dependencies already available offline. Preserve the reviewed source,
configuration and test layout in scratch. For compiled inputs rebuild from those sources;
never reuse stale analyzer output. If the build needs downloads, a new plugin, unsafe
configuration or unreviewed dependencies, stop rather than changing the toolchain.

## Compare identities, not totals

For a direct rule use a set of `(rule, canonical source, canonical target, edge kind)`
at the approved granularity. Include member identity if the rule distinguishes members.
Resolve aliases and normalize separators without merging case-distinct modules. Line
numbers, whitespace, diagnostics and traversal order are not identities. For a cycle
policy based on participating edges, identify directed edges inside cyclic components,
including prohibited self-loops. Do not reduce a component to its size or node count.
If the required identity cannot be measured reliably, stop.

The default allowed set is empty. For legacy debt require an exact, reviewed list of
exceptions bound to the rule and scope. A permanent permitted dependency belongs in the
rule, not the temporary debt list. Never bless the discovered graph automatically.

- `current − approved` is new debt. Fail and list the new identities, even if the total fell.
- `approved − current` is stale debt. Flag it for removal in the same change that fixes
  the dependency. For a new test, fail with a distinct stale-exception diagnostic until
  the owner prunes the list. Do not call a removed edge a new violation. Do not update
  the list at runtime. An existing trusted ratchet may instead enforce pruning via its
  established review process; require evidence it prevents reintroduction.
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
and then a return edge which closes the loop. Report what was actually exercised.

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
