"""Local single-writer task checkpoints. No commands are executed."""
import argparse
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("task")
parser.add_argument("event", choices=["start","status","verify","fail","review","block","resume","accept"])
parser.add_argument("evidence", nargs="?", default="")
args = parser.parse_args()
if not re.fullmatch(r"P[0-7]-[0-9]{3}", args.task):
    parser.error("Expected P0-001 style task ID")
folder = root / "scratch" / "runs" / args.task
if not folder.resolve().is_relative_to(root) or any(p.is_symlink() for p in (folder, *list(folder.parents)[:2])):
    parser.error("Unsafe checkpoint path")
path = folder / "state.json"
if path.is_symlink():
    parser.error("Unsafe checkpoint file")
try:
    state = json.loads(path.read_text(encoding="utf8")) if path.exists() else {
        "task": args.task, "stage": "ready", "failures": 0, "history": []}
except ValueError:
    parser.error("Invalid checkpoint JSON")
if (not isinstance(state, dict) or state.get("task") != args.task
        or state.get("stage") not in ("ready", "working", "verified", "blocked", "awaiting-acceptance", "accepted")
        or type(state.get("failures")) is not int or state["failures"] < 0
        or not isinstance(state.get("history"), list)):
    parser.error("Invalid checkpoint for " + args.task)
stage = state["stage"]
if args.event != "status":
    if not args.evidence.strip():
        parser.error("Supply a short evidence reference")
    transitions = {
        ("ready","start"): "working",
        ("working","verify"): "verified",
        ("verified","review"): "awaiting-acceptance",
        ("awaiting-acceptance","accept"): "accepted",
        ("blocked","resume"): "working",
    }
    if stage in ("working","verified") and args.event == "fail":
        state["failures"] += 1
        target = "blocked" if state["failures"] >= 3 else "working"
    elif stage in ("working","verified") and args.event == "block":
        target = "blocked"
    else:
        target = transitions.get((stage,args.event))
    if not target:
        parser.error("Invalid transition")
    state["stage"] = target
    state["history"].append([args.event, args.evidence])
    folder.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=folder, delete=False, encoding="utf8") as out:
        tmp = Path(out.name)
        json.dump(state, out, indent=2)
        out.flush()
        os.fsync(out.fileno())
    tmp.replace(path)
print(json.dumps(state))
