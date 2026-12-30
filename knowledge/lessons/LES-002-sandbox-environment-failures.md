# Separate sandbox failures from code defects

2026-12-29 · [Knowledge index](../index.md) · Observed during a workspace and `repo/switchboard` audit on Windows.

**Symptom.** `python scripts/ws.py check --project switchboard` failed at `cargo clippy` because `link.exe` exited with `0xc0000142` while building a proc-macro crate. The type and test stages never ran, and the audit first reported the result as a project finding. In the same session, `git switch -c` failed with `Permission denied` on `.git/refs/heads/*.lock`.

**Cause.** The agent's default command sandbox blocks some Windows process start-up (DLL initialization for the MSVC linker) and writes under `.git/`. The code and toolchain were healthy. Outside the sandbox, all five switchboard stages passed and the branch was created normally.

**Repeatable check.** When a native toolchain or Git command fails with an environment-shaped error, rerun only that command outside the sandbox (with approval) before reporting it. Examples include process start-up codes such as `0xc0000142`, `Permission denied` or `EPERM` on paths the command owns, or a linker or loader that fails before compiling project code. Report it as environmental if it passes there. Report it as a defect only if it still fails, and note which stages were left unverified.
