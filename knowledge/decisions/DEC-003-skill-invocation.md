# When should a skill run automatically?

Accepted 2026-12-24 · [Knowledge index](../index.md)

Allow automatic selection for focused guidance that helps with the current request. Require explicit invocation when a skill starts a separate workflow, expands scope or depends on the user's timing. If a mistaken activation would be costly, default to explicit. Invocation never grants permission for external changes.

- **Canonical inventory:** [config/skills.json](../../config/skills.json) is the single source of truth for each skill's `invocation` (`automatic` vs. `explicit`), `access`, `execution`, and `role`. Run `ws skills list` to inspect active skills and `ws skills check` to validate client adapters.
- **Invocation syntax:** Explicit skills require deliberate invocation (for example `$deliver` in Codex or `/deliver` in Claude Code / OpenCode, substituting the skill name).

## Adding a skill

Follow [authoring and registering workspace skills](../../workflows/skills.md) and register every skill in [config/skills.json](../../config/skills.json). Keep one canonical, tool-agnostic source in `.agents/skills/<name>/SKILL.md` with a concise trigger description. Reserve startup instructions for guidance needed across tasks.

For automatic skills, omit explicit invocation adapters. For explicit skills, generate the [Codex policy file](../../.agents/skills/deliver/agents/openai.yaml), [Claude entry point](../../.claude/skills/deliver/SKILL.md), [OpenCode policy adapter](../../.opencode/skills/deliver/SKILL.md), and [OpenCode slash command](../../.opencode/commands/deliver.md) via `ws skills new`, then validate with `ws skills check`. Keep client-specific fields and model IDs out of canonical front matter. Clients without discovery can read the shared file directly on request.

## Reviewing context growth

Compare `ws doctor` before and after changes. The initial six skills have 571 description characters and 4,427 body characters. AGENTS.md and the required preferences total 4,937 characters. These are normalized source sizes. Bodies load on demand. Client overhead, plugins, system skills and other instructions are excluded. Check the active client's skill list separately when discovery changes.

Revisit placement if a skill fires unexpectedly, discovery drops entries or startup text grows substantially. Keep counts informational because client budgets and tokenization vary.

See [Codex skill policy](https://learn.chatgpt.com/docs/build-skills) and [Claude Code invocation controls](https://code.claude.com/docs/en/skills).
