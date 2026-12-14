# Reviewing Japanese copy

These are comparison prompts, not product rules. Follow documented choices for the locale and surface; propose a decision where guidance is missing.

- Compare parallel actions and states. `保存する` asks for action; `保存しました` reports completion. Check whether buttons use nouns or verbs and whether explanations consistently use です・ます. Avoid adding polite filler to urgent instructions.
- Check pairs such as `ログイン` / `ログアウト` and `サインイン` / `サインアウト` within the same service. A provider’s official button may intentionally differ. Verify `ユーザー` vs `ユーザ` as spelling, but `メンバー` vs `顧客` as meaning.
- Compare sentence endings (`。` in prose versus short labels), `、`, brackets, long vowels, kana/kanji choices (`ください` / `下さい`), digit width and spaces around Latin text. Never normalize code, input examples with required syntax or brand spelling by habit.
- Check dates, time zones, currency and counters against the actual formatter. Read `{count}件` at zero and with large values; check whether the value already includes the counter. Keep particles outside placeholders where appropriate. Test long names, line breaks and spoken labels.
- Replace blame with a specific next step when supported: `入力が間違っています` → `郵便番号を7桁で入力してください。` only for a field that actually requires seven digits.
