"""Metadata for help, shell completion and agent discovery."""

COMMANDS = {
    "help": ("[TOPIC]", "Show usage or help for a command."),
    "status": ("", "Check workspace and registered clones."),
    "projects": ("", "List registered projects. A star marks the active one."),
    "housekeeping": (
        "[--remote]",
        (
            "Report cleanup candidates without changing files or refs. "
            "Add --remote to compare cached branches with live Git heads."
        ),
    ),
    "doctor": (
        "",
        "Report local tools, check Git, records and Actions offline and run live preflight.",
    ),
    "version": ("", "Print the workspace CLI version."),
    "morning": ("", "Check health and list tasks."),
    "debt": ("", "Summarize repository-owned dependency exceptions."),
    "map": ("[TOPIC]", "Infer local Python imports by module path."),
    "impact": (
        "[--base SHA]",
        "List workspace edits, inferred consumers and selection.",
    ),
    "check": (
        "[--project ID] [--engine native|hobglobin|shadow] | --changed [--base SHA]",
        "Run live preflight and disposable acceptance or one project suite.",
    ),
    **{
        name: (
            "[--project ID] [--engine native|hobglobin|shadow]",
            f"Run {name} checks in the caller repository or selected project.",
        )
        for name in ("lint", "types", "test")
    },
    "handoff": (
        "ID",
        "Read the task, portable handoff, local history and safe next step.",
    ),
    "visibility": (
        "ID",
        "Show a read-only, redacted task progress and blocker summary.",
    ),
    "brief": (
        "[--base REF]",
        "Generate a 1-screen risk-ranked PR Brief for the current branch diff.",
    ),
    "tasks": (
        "[--all]",
        "List active phase and project tasks (add --all for closed tasks).",
    ),
    "add": ('"TITLE"', "Create a shareable Markdown task in the P0 queue."),
    "start": ("ID EVIDENCE", "Begin a ready task with baseline evidence."),
    "blocked": ("ID REASON", "Pause a working or verified task."),
    "done": (
        "ID EVIDENCE",
        "Record passing checks. Independent review is still required.",
    ),
    "task": ("ACTION ...", "Manage tasks and record progress with evidence."),
    "plan": ("ID [ID ...]", "Group selected tasks by stage for today."),
    "recall": ("QUERY", "Search portable knowledge for literal text."),
    "run": ("morning | check | handoff ID", "Run a named routine."),
    "remote": ("ID REVISION", "Read a phase task title at an exact approved HEAD."),
    "combine": (
        "BASE LEFT RIGHT",
        "Test two trusted writer commits in a temporary clone.",
    ),
    "context": ("", "Identify the workspace and caller repository."),
    "commands": ("", "Discover available commands and arguments."),
    "completion": (
        "bash | powershell",
        "Print a shell completion script for this session.",
    ),
    "deliver": ("", "Read the delivery skill without executing it."),
    "skills": (
        "[list | check | new NAME --description TEXT ...]",
        "List registered skills, validate client adapters offline, or scaffold a new skill.",
    ),
    "guard": (
        "[--staged | --delivery | --pr] [--base REF] [--task ID] [--pr-title TEXT] [--pr-body FILE] [--allow-default-branch]",
        "Run deterministic workspace guardrails (skills, checks, Git/branch/PR rules, security, lifecycle, docs, budgets).",
    ),
}

TASK_ACTIONS = "list create show next start fail block resume verify review accept"

SUBCOMMAND_COMPLETIONS: dict[tuple[str, ...], str] = {
    ("task",): TASK_ACTIONS,
    ("tasks",): "--all",
    ("skills",): "list check new",
    (
        "guard",
    ): "--staged --delivery --pr --base --task --branch --pr-title --pr-body --pr-env --allow-default-branch",
    ("run",): "morning check handoff",
    ("completion",): "bash powershell",
    ("check",): "--project --changed --base",
    ("impact",): "--base",
    ("brief",): "--base",
    ("lint", "types", "test"): "--project",
    ("housekeeping",): "--remote",
}


def catalog():
    return [
        {"name": key, "arguments": spec, "description": description}
        for key, (spec, description) in COMMANDS.items()
    ]


def help_text(topic):
    spec, description = COMMANDS[topic]
    text = f"Usage: ws {topic} {spec}\n{description}"
    if topic in {"task", "tasks"}:
        text += """
  ws task list [--all] | create ID TITLE | show ID | next ID
  ws task start|fail|block|resume|verify|review|accept ID EVIDENCE
  ws add "Review docs"    Create a shareable task
  ws handoff OSRS-005     Inspect a project task
  ws start 12 "Baseline checked"    12 means P0-012"""
    return text


def completion(shell):
    names = " ".join(COMMANDS)
    if shell == "bash":
        cases = "\n".join(
            f"            {'|'.join(keys)}) choices='{choices}' ;;"
            for keys, choices in SUBCOMMAND_COMPLETIONS.items()
        )
        return (
            "_workspace_complete() {\n"
            f"    local choices='{names}'\n"
            "    if [[ $COMP_CWORD -gt 1 ]]; then\n"
            '        case "${COMP_WORDS[1]}" in\n'
            f"{cases}\n"
            "            help|--json) ;;\n"
            "            *) return 0 ;;\n"
            "        esac\n"
            "    fi\n"
            '    COMPREPLY=( $(compgen -W "$choices" -- "${COMP_WORDS[COMP_CWORD]}") )\n'
            "}\n"
            "complete -F _workspace_complete ws"
        )
    switches = "\n".join(
        (
            f"        '{keys[0]}' {{ $choices = '{choices}' }}"
            if len(keys) == 1
            else f"        {{ $_ -in {','.join(repr(k) for k in keys)} }} {{ $choices = '{choices}' }}"
        )
        for keys, choices in SUBCOMMAND_COMPLETIONS.items()
    )
    return (
        "Register-ArgumentCompleter -Native -CommandName ws -ScriptBlock {\n"
        "    param($wordToComplete, $commandAst, $cursorPosition)\n"
        f"    $choices = '{names}'\n"
        "    switch ($commandAst.CommandElements[1].Value) {\n"
        f"{switches}\n"
        "    }\n"
        "    $choices.Split(' ') | Where-Object { $_.StartsWith($wordToComplete) }\n"
        "}"
    )
