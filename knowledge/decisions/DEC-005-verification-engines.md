# Decision — User-selectable verification engines

2027-01-02 · Accepted · [Knowledge index](../index.md) · [Workspace roadmap](../../planning/roadmap.md) · [Shallow dependencies](../preferences/PREF-002-shallow-dependencies.md)

## Context and constraints

`agentic-workspace` currently executes project checks via its native Python orchestration layer reading [config/checks.json](../../config/checks.json) (`ws lint`, `ws types`, `ws test`, `ws check`). Separately, the registered `hobglobin` repository provides a standalone local verification engine written in Blood offering bounded parallel execution, diagnostic normalization, fingerprinted caching, architectural rules and shadow-mode evaluation.

During the `v0.6.0` T5 live validation pilot (`scripts/hobglobin_pilot.py`), generating standalone `hobglobin.pilot.toml` files already introduced configuration drift relative to `config/checks.json` (for example, omitting `shellcheck`, test-directory `mypy` and the full integration suite). At the same time, Hobglobin is pre-1.0 (`Blood 0.0.30`), requires optional native toolchain setup, and relies on independent Python verification harnesses to validate its own correctness.

Constraints:
- Preserve zero-extra-install usability for users running only Git + Python 3.10+.
- Maintain strict repository boundaries: Hobglobin owns the standalone verification engine; `agentic-workspace` owns engine selection, adapter translation, verification policy and user preferences. Neither repository may require the other to function independently.
- Never allow engine selection or fallback behavior to weaken merge guards (`ws guard --merge`) or conceal failing checks.

## Options and trade-offs

1. **Replace the Python verification runner with Hobglobin:** Simplifies to one runner, but breaks minimal Python-only setups, couples workspace reliability to a pre-alpha Blood toolchain and removes our independent baseline for verifying Hobglobin itself.
2. **Keep Hobglobin completely separate from `ws`:** Preserves isolation, but forces users and agents to maintain duplicate check definitions (`config/checks.json` vs `hobglobin.toml`) and manually coordinate verification receipts.
3. **User-selectable verification engines over a single check definition (chosen):** Keep native Python permanently as the dependable baseline, make Hobglobin an optional local accelerator, translate `config/checks.json` into generated Hobglobin config on demand, and keep policy/receipts engine-independent.

## Decision and rationale

Adopt **user-selectable verification engines** in `agentic-workspace` with the following permanent principles:

1. **Permanent native Python support:** Native Python verification (`native`) remains supported indefinitely and stays the default until Hobglobin demonstrates sustained zero-regression live reliability. Independent Python regression harnesses (including Hobglobin's T1–T4 suites) remain mandatory.
2. **Optional Hobglobin accelerator:** Hobglobin remains an independent, optional local installation. Initial supported modes are `native`, `hobglobin` (explicitly required), and `shadow` (runs both for comparative verification). Automatic selection (`auto`) is deferred until live T5 evidence justifies it.
3. **Single source of truth for workspace checks:** [config/checks.json](../../config/checks.json) remains the canonical workspace check definition. The workspace Hobglobin adapter translates `config/checks.json` into generated Hobglobin TOML so both engines execute identical check requirements without drift. Standalone Hobglobin retains its own native `hobglobin.toml` contract.
4. **Engine-independent policy and receipts:** Required checks, delivery gates and `ws guard --merge` stay independent of the selected engine. Verification receipts record engine name, version, exact Git revision and execution scope (`full`, `cached`, `affected`, `shadow`). Cached and skipped checks retain explicit status and are never reported as freshly passed.
5. **Explicit failure and fallback semantics:** A failing check under Hobglobin must never silently fall back to `native` or mask the failure. When `--engine hobglobin` is explicitly requested and Hobglobin is unavailable, fail explicitly rather than silently switching engines.
6. **No generic plugin framework yet:** Two concrete implementations (`native` and `hobglobin`) are sufficient; defer any generalized backend plugin API until a real third engine justifies it.

## Consequences, verification and revisit trigger

- **Implementation sequence (tracked in `tasks/P10-001.md`–`P10-003.md`):**
  1. Configuration parity between `config/checks.json` and generated Hobglobin TOML (`P10-001`).
  2. `native`, `hobglobin` and `shadow` execution modes in `ws` (`P10-002`).
  3. Persistent machine-local verification engine preference (planned configuration subcommand), engine-aware verification receipts and documentation (`P10-003`).
- **Verification:** Cross-engine parity tests on passing and seeded-failing fixtures, receipt validation in `ws guard --merge`, and T5 live workflow observations fed back into Hobglobin's `v0.7.0` scope.
- **Revisit trigger:** Revisit enabling `auto` mode during Hobglobin `v0.9.0` once explicit `hobglobin` and `shadow` runs accumulate sustained zero-regression live evidence, or revisit Hobglobin integration if Blood toolchain maintenance becomes unsustainable.
