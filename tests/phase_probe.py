"""Focused phase-grammar probe invoked by `ws check --changed` for `scripts/task_state.py`."""

import json
import subprocess
import sys
from pathlib import Path

PARSER = "scripts/task_state.py"
TEST = "tests/integration/interoperability.py"
CASES = """
import sys
sys.path.insert(0, 'scripts')
from task_state import PHASE_ID, TASK_ID
for value, expected in [('P12345-987', True), ('P08-001', False)]:
    for pattern in (PHASE_ID, TASK_ID):
        if bool(pattern.fullmatch(value)) != expected:
            sys.exit(value)
"""


def probe(paths, python=sys.executable):
    focused = paths == [PARSER]
    result: dict[str, object] = {
        "check": "phase grammar" if focused else "full",
        "skipped": ["full"] if focused else ["phase probe"],
        "code": None,
    }
    cmd = [python, "-B", "tests/integration/verify.py", "full"]
    if focused:
        for path, marker in [(TEST, "def task_contract("), (PARSER, "_PHASE =")]:
            try:
                lines = Path(path).read_text(encoding="utf-8").splitlines()
                line = next(i for i, s in enumerate(lines, 1) if s.startswith(marker))
            except (OSError, UnicodeError, StopIteration):
                return dict(
                    result, status="failed", path=path, reason="discovery failed"
                )
        cmd = [python, "-B", "-c", CASES]
        result.update(test=TEST, parser=PARSER)
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False)
    except FileNotFoundError:
        return dict(result, status="unavailable", reason="missing executable")
    result.update(
        code=proc.returncode, status="failed" if proc.returncode else "passed"
    )
    if proc.returncode:
        result["reproduce"] = "python -B tests/integration/verify.py full"
        result["reason"] = "Inspect native output locally"
        reasons = {b"P08-001": "accepted P08-001", b"P12345-987": "rejected P12345-987"}
        if focused and proc.stderr.strip() in reasons:
            result.update(
                path=PARSER,
                line=line,
                reason=reasons[proc.stderr.strip()],
                reproduce="python -B tests/phase_probe.py " + PARSER,
            )
    return result


if __name__ == "__main__":
    report = probe(sys.argv[1:])
    print(json.dumps(report))
    sys.exit(report["code"] if report["code"] is not None else 1)
