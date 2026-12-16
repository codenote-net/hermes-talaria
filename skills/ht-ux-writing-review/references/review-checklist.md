# Product copy review checklist

## Map the product before counting strings

- Confirm the product, revision, audience, locales and journeys. Follow workspace manifests, routes, imports and locale loaders across apps, shared packages and services. Separate unrelated products even when they share a repository.
- Trace a journey from entry and form labels through loading, empty, success, permission and failure states. Include accessible names, server messages shown to people, email, push, help and onboarding. Compare the same concept across channels, not just adjacent files.
- Trace rendered text back to the editable catalog, component or template. Check generation headers and build rules. Count one source once, list affected consumers, and never edit generated bundles, snapshots, dependencies or vendor translations. If the source is unknown, report the gap.
- For code-backed catalogs, trace how the loader maps keys, objects, tuple positions and fallbacks to locales. Use the project's parser or catalog API if available; otherwise check selected entries against their definitions and consumers.
- Sample helper rows from each source format. Check for comments and code fragments mistaken for copy, and directory names mistaken for locales. Report raw row counts as candidates, not as translation or finding totals. List uncounted locales and surfaces as coverage gaps.
- Record what static review misses: computed keys, fallbacks, ICU branches, concatenation, flags, CMS/API content and runtime-only layouts. Request redacted examples or a safe rendering check; do not mark unseen states clean.

## Decide in context

- Check the product glossary, decision log, style and voice guidance for the exact locale, surface and exceptions. Frequency and examples suggest questions, not rules. Flag contradictory decisions for the owner.
- Verify the actor, object, state transition, reversibility and scope against behavior. Compare [patterns](microcopy-patterns.md) before suggesting a replacement. Keep official provider labels, quotations, trademarks and mandated legal wording intact.
- Check each effect promised by a confirmation against every completion path. An operation can report success even if some effects did not occur.
- For generic errors, suggest only recovery steps the intended reader can take. Do not infer a specific cause from a broad error code.
- Exclude identifiers, translation keys, URLs, analytics events, API values, logs, fixtures and user content. Preserve placeholders, escaping, markup, plural/select structure and formatting tokens. Never replace a term globally.
- Check tone against the stakes, localized dates, units, currency and punctuation. Read with long values and zero counts. Check truncation, descriptive link destinations, persistent field labels, visible text in accessible names, announced status and errors that do not depend on color alone.
- Cite source location, affected state, evidence and likely user impact. Separate verified issues from proposals and coverage gaps. Recheck shared consumers and rendered variants before treating a suggestion as safe.
