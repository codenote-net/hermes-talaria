# Microcopy patterns

Use these examples to test meaning, not as approved substitutions.

| Situation | Check before proposing copy | Possible wording |
| --- | --- | --- |
| Authentication | Starting a session is not registration. Ending this session is not revoking all devices or closing an account. | `ログイン` / `ログアウト`; `すべての端末からログアウト` only for global revocation |
| Removal | Delete removes the object; unlink breaks a relationship; disable stops use while retaining the object. Verify recovery and retention separately. | `アカウントを削除` / `連携を解除` / `アカウントを無効化` |
| People | A member belongs to a group, a user uses the service, a customer buys or contracts. Verify who loses which access. | `チームからメンバーを外す` rather than deleting the user |
| Confirmation | Name the target and consequence; use distinct action and cancel labels. Mention undo only if available. | `「{name}」を削除しますか？` · `削除する` · `キャンセル` |
| Empty state | Distinguish first use from filtered results and missing permissions. Offer only available actions. | `条件に一致する結果はありません。` · `フィルターを解除` |
| Failure | State what failed, what remains safe if known, and one feasible recovery step. | `保存できませんでした。接続を確認して、もう一度お試しください。` for a retry-safe connection failure |
| Unknown outcome | Do not promise failure or invite duplicate payment. Point to a reliable status check. | `注文状況を確認できません。注文履歴をご確認ください。` |

Avoid blame, raw exceptions, private data and unsupported causes. Keep authentication errors from revealing whether an account exists. Match help instructions to actual control labels and provide a specific accessible name for icon-only actions.
