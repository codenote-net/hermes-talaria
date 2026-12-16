# Screenshot evidence

Choose one input mode. Use only local screenshots you have permission to share. Staging is local, but the review sends selected images and context to OpenAI and Anthropic. Remove secrets and personal data from pixels, embedded PNG metadata and text first. Staging copies bytes unchanged; it does not redact them.

- **Direct:** provide `before`, `after` and a short `goal` describing the user's task. For a genuinely new screen, provide just `after` and `goal`. The case ID is `direct`; capture context is `unknown`. Do not omit an unavailable baseline to turn an existing screen into a new one.
- **Manifest:** provide only `evidence`, the path to a version 1 UTF-8 JSON file. Use this for multiple states, explicit context or observed interactions. Cases are reviewed in list order.

## Example manifest

```json
{
  "version": 1,
  "goal": "Find a saved item and open its details",
  "cases": [
    {
      "id": "saved-list",
      "route": "/saved",
      "state": "Three saved items, scrolled to the top",
      "viewport": "390x844",
      "theme": "light",
      "locale": "en-US",
      "scale": 2,
      "before": "old/list.png",
      "after": "current/list.png",
      "action": "Tapped the first item",
      "result": "The item details screen opened"
    },
    {
      "id": "item-details",
      "route": "/saved/1",
      "state": "First item open",
      "viewport": "390x844",
      "theme": "light",
      "locale": "en-US",
      "scale": 2,
      "new": true,
      "after": "current/details.png"
    }
  ]
}
```

## Capture and validation rules

- Supply a nonempty `cases` list. Each `id` is unique and case sensitive: 1–64 ASCII letters, digits, underscores or hyphens, starting with a letter or digit. No duplicate JSON keys or unlisted fields.
- Each case requires `route`, `state`, `viewport` (CSS size as text), `theme`, `locale` and device `scale` (positive number up to 16, or decimal text such as `"1.5x"`). By using one set of fields for both sides, you attest that conditions match. Keep browser, data, scroll position and loaded fonts consistent too. Equal pixel dimensions alone cannot verify this.
- `new` defaults to `false`: supply both `before` and `after`. For `new: true`, supply `after` and omit `before`. New screens have no regression baseline. Optional `action` and `result` describe observations, not inferred behavior. Inspect captures for legibility, wrong states, loading indicators and login walls before use.
- Use nonblank, printable single-line UTF-8 text. Limits in bytes: goal 2,048; each text field 512; each image reference 1,024. Scale strings use one or two digits, optionally a decimal point and one to six digits, optionally followed by `x`. Manifest maximum: 64 KiB.
- Image references are relative to the manifest directory. Use `/` separators; no `..`, absolute paths, links through symlinks, backslashes, colons or URLs. The manifest and screenshots must be regular files, not symlinks.
- Supply static, non-interlaced PNGs. Basic checks cover signature, header, chunk integrity, compressed scanlines and dimensions, not the meaning of the image. Each side must be 1–8,192 pixels per axis and at most 16,777,216 pixels total. A pair must have matching dimensions.
- Maximum 8 requested images (a pair counts as two), 4 MiB per PNG and 12 MiB of accepted PNGs combined. Repeated images count separately. Split larger bundles into smaller reviews.

## PR integration

The parent PR review passes `--evidence /absolute/cases.json --pr-scope '<JSON>' --timeout N`.
Add one top-level `pr` object to version 1. It must match that JSON exactly: `url`
(`https://github.com/OWNER/REPO/pull/N`, no suffix), `base_oid`, `head_oid` and
`merge_base_oid` (each a full 40-character lowercase hex SHA-1). The user attests
that every `before` shows the **merge base**, not necessarily the base tip, and every
`after` shows the head. A missing or mismatched identity stops PR review before
image staging or model calls. Standalone manifests may omit `pr`. When present it
is recorded in `review.json` as `bundle.pr`; the runner never checks GitHub or Git.

Only with `--pr-scope`, `--fast-tier default|priority|ultrafast` requests Claude fast
mode and the specified Codex tier, including `default` for fallback. Without this
flag both reviewers use their normal profiles. No tier probe or retry runs here.
PR progress goes to stderr. Stdout contains only `{"report":"/absolute/path/to/review.json"}`
on exit 0 (`COMPLETE`) or 1 (`PARTIAL` or `BLOCKED`), and nothing on exit 2 (input or storage error).

## Staging result

`stage(out, *, before, after, goal, evidence, pr_scope=None)` takes `Path` objects for files and the existing fresh private output directory, JSON text for the optional PR scope, and `None` for unused inputs. The caller creates `out` outside the checkout. Invalid modes, malformed manifests, ambiguous IDs, invalid metadata and bundle-wide limit violations raise `ValueError` before staging. Missing, unsafe, oversized or invalid images and dimension mismatches produce a gap for the whole case; neither side is copied. Other cases can still proceed. An empty `cases` result means there is nothing to review.

The JSON-ready result has `goal`, `cases` and `gaps` (a list of strings). Each accepted case retains flat context, `id`, `new` and any `action` or `result`. `images` replaces the input paths in before/after order. Each image has a neutral basename `name` (`01.png`, `02.png`, …), `side`, lowercase hex `sha256`, `width` and `height`. Copies sit directly in `out`. Hashes identify the supplied bytes; they are not a design verdict.
