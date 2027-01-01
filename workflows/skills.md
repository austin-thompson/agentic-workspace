# Authoring and registering workspace skills

Keep every workspace skill tool-agnostic with one canonical definition, one central registration record, and thin client-specific adapters.

## Architecture

- **Canonical skill (`.agents/skills/<name>/SKILL.md`):** Single source of instructions. Frontmatter contains only lowercase kebab-case `name` and a concise single-line `description` (no provider names, model IDs, personal paths, or client-specific flags). Must remain usable by any agent that can read Markdown.
- **Registry ([config/skills.json](../config/skills.json)):** Declares each skill's `invocation` (`explicit` | `automatic`), `access` (`read-only` | `read-write`), `execution` (`current` | `background`), optional provider-neutral `role`, and workspace OpenCode commands (`commands`).
- **Thin client adapters (explicit skills only):**
  - Codex: `.agents/skills/<name>/agents/openai.yaml` (`allow_implicit_invocation: false`)
  - Claude Code: `.claude/skills/<name>/SKILL.md` (`disable-model-invocation: true`)
  - OpenCode skill policy: `.opencode/skills/<name>/SKILL.md` (`metadata.opencode/autoinvoke: false`)
  - OpenCode command: `.opencode/commands/<cmd>.md` (explicitly loads `<skill>` via the `skill` tool with `.agents/skills/<skill>/SKILL.md` fallback and `$ARGUMENTS`)

Declaring `access: "read-only"` documents workspace policy; actual enforcement depends on client/agent permissions (see [parallel review](parallel-review.md)).

## Lifecycle for adding a skill

1. Decide whether invocation is `explicit` or `automatic` per [DEC-003](../knowledge/decisions/DEC-003-skill-invocation.md), whether it needs `read-write` access, and whether it runs in the `current` session or a `background` provider-neutral role.
2. Scaffold the canonical skill, registry entry and required adapters without overwriting existing files:
   ```bash
   ws skills new my-skill --explicit --read-only --current --description "Short trigger description"
   # Or for a background specialist role:
   ws skills new my-check --explicit --read-only --background --role specialist --description "Short trigger description"
   ```
3. Write concise, tool-agnostic instructions in `.agents/skills/<name>/SKILL.md`.
4. Add the skill name to [DEC-003](../knowledge/decisions/DEC-003-skill-invocation.md) and update docs if user-facing.
5. Validate offline and review context growth:
   ```bash
   ws skills
   ws skills check
   ws doctor
   ```

## Invocation across clients

| Client | Explicit skill | Notes |
| --- | --- | --- |
| OpenCode | `/<name>` or `@<name>` | `.opencode/skills/` hides explicit skills from auto-invocation; `.opencode/commands/` provides slash commands |
| Claude Code | `/<name>` | `.claude/skills/` sets `disable-model-invocation: true` |
| Codex | `$<name>` | `.agents/skills/<name>/agents/openai.yaml` sets `allow_implicit_invocation: false` |
| Other clients | Read `.agents/skills/<name>/SKILL.md` | Canonical Markdown requires no harness plugins |
