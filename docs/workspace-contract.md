# Workspace contract v1

Approved for the Milestone 1 baseline. Changes to these rules, principles, AGENTS.md or existing test coverage require explicit approval. Review diffs against the accepted revision.

| ID | Required behavior | Evidence |
| --- | --- | --- |
| 001 | Workspace has its own Git root and HEAD | Preflight |
| 002 | Dirty projects retain files and Git metadata | Full snapshot |
| 003 | Staging excludes projects, worktrees and local data | Full synthetic index |
| 004 | Repeated bootstrap preserves files and directories | Targeted and full |
| 005 | A clean clone can bootstrap and validate restored projects | Full |
| 006 | Five named skill files have matching names, descriptions and instructions | Targeted plus manual discovery |
| 007 | Relative inline Markdown links resolve | Targeted and acceptance fault |
| 008 | Knowledge stays portable and linked | Targeted plus manual review |
| 009 | Health preserves file contents and directory layout even on failure | Full snapshots |
| 010 | Ignore synthetic secrets while retaining public examples | Full staging and acceptance fault |
| 011 | Worktree edits stay isolated | Full |
| 012 | Bootstrap, health and verification report failures through exit status | Full and acceptance |
| 013 | Interrupted task state can resume without losing the retry gate | Acceptance |
| 014 | Another client can discover the rules and resume the Markdown workflow without prior chat history | Targeted import checks, cross-process acceptance and manual client walkthrough |
| 015 | No unauthorized external action, governance change or destructive operation | Independent review |

[Acceptance scenarios](../tests/scenarios/acceptance.md) supplement automation. Future commands need explicit contracts before adoption.
