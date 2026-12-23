# Switchboard personal feasibility gate

The [revised personal policy](../planning/switchboard.md#financial-authorization) permits explicitly reviewed settings and authorized purchased credits. The stricter included-only findings below remain relevant to enforcement claims.

Can two native agents support a custom terminal restricted to included subscription usage? Reviewed 2026-12-23. Public distribution requires separate review.

## Answer and confidence

Two credible client interfaces. Zero proven strict billing paths. High confidence in documented interfaces, low confidence in end-to-end behavior. No authenticated trials.

| Claim | Source and access date | Evidence | Limitation |
|---|---|---|---|
| Codex exposes rich client operations | [App Server](https://developers.openai.com/codex/app-server/) 2026-12-23 | Local Windows CLI 0.179.0 generated schemas for account/read, account/rateLimits/read, thread/resume, model/list, item/agentMessage/delta, item/commandExecution/requestApproval and turn/interrupt | Experimental CLI label. Home directory warning. Schema only |
| Codex may consume credits automatically | [Rate card](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business) 2026-12-23 | Documented separate from API credits | No included-only turn constraint verified |
| Antigravity supports custom ACP clients, permission requests, cancellation, CLI session resume and model selection | [ACP](https://antigravity.google/docs/ide/extensions/acp/) 2026-12-23 | Documented cached login and alternative key path | No local trial |
| Google exposes overage settings and separate API billing | [Plans](https://antigravity.google/docs/plans/) 2026-12-23 | Documented CLI setting | Effective state and enforcement across ACP turns unverified |
| Claude Code hosting and credential routing have different restrictions | [Anthropic compliance](https://code.claude.com/docs/en/legal-and-compliance) 2026-12-23 | Unmodified binary with end-user login distinguished from third-party subscription routing | Custom harness eligibility unresolved |

## Conflicting evidence and gaps

Authentication and fresh quota snapshots cannot establish what happens mid-turn. No tested cancellation cleanup, comparative UX or upgrade costs. Missing commands on PATH do not establish absence.

## Original recommendation (superseded for personal use)

The original gate required technical exclusion of all alternate billing throughout a turn. The owner clarified that the goal is preventing unintended new charges and asking before using existing purchased credits. Apply the [current policy](../planning/switchboard.md#financial-authorization) independently to each provider. Neither has passed that revised gate yet. Recheck provider behavior and terms at M0 and after material changes.
