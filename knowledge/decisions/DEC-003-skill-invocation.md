# When should a skill run automatically?

Accepted 2026-12-24 · [Knowledge index](../index.md)

Allow automatic selection for focused guidance that helps with the current request. Require explicit invocation when a skill starts a separate workflow, expands scope or depends on the user's timing. If a mistaken activation would be costly, default to explicit. Invocation never grants permission for external changes.

- Automatic where discovered — code-review, research and session-handoff.
- Explicit — autopsy, critique, deliver, diagnose, project-bootstrap, recall, repo-audit, simplify and workspace-audit. Use `$deliver` in Codex or `/deliver` in Claude Code, substituting the skill name.

## Adding a skill

Keep one source in `.agents/skills/<name>/SKILL.md`. Give it a concise trigger description. Keep routine instructions together and link lengthy optional procedures where needed. Reserve startup instructions for guidance needed across tasks.

For automatic skills, omit invocation flags. For explicit skills, follow the [Codex policy file](../../.agents/skills/deliver/agents/openai.yaml) and [Claude entry point](../../.claude/skills/deliver/SKILL.md). Keep Claude-specific fields out of shared front matter. Update the expected groups in [verification](../../tests/integration/verify.py). Clients without discovery can read the shared file directly on request.

## Reviewing context growth

Compare `ws doctor` before and after changes. The initial six skills have 571 description characters and 4,427 body characters. AGENTS.md and the required preferences total 4,937 characters. These are normalized source sizes. Bodies load on demand. Client overhead, plugins, system skills and other instructions are excluded. Check the active client's skill list separately when discovery changes.

Revisit placement if a skill fires unexpectedly, discovery drops entries or startup text grows substantially. Keep counts informational because client budgets and tokenization vary.

See [Codex skill policy](https://learn.chatgpt.com/docs/build-skills) and [Claude Code invocation controls](https://code.claude.com/docs/en/skills).
