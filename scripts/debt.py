"""Read only repository-owned dependency exception records."""

import json

from ws_io import require_safe_path, require_schema_v1


def exceptions(root):
    path = require_safe_path(root / "debt.json", "Unsafe exception record")
    data = require_schema_v1(
        json.loads(path.read_text(encoding="utf8")),
        "Invalid debt schema",
        required_field="exceptions",
        field_type=list,
    )
    seen = set()
    for row in data["exceptions"]:
        if (
            not isinstance(row, dict)
            or any(
                not isinstance(row.get(k), str) or not row[k].strip()
                for k in ("id", "owner", "reason", "review")
            )
            or row["id"] in seen
        ):
            raise ValueError("Invalid or duplicate debt exception")
        seen.add(row["id"])
    return data["exceptions"]


def summary(root, projects):
    result = []
    for name in [".", *projects]:
        repo = root / name
        if repo.resolve() != repo or not (repo / ".git").exists():
            result.append({"target": name, "status": "unavailable"})
        elif not (repo / "debt.json").exists():
            result.append({"target": name, "status": "untracked"})
        else:
            rows = exceptions(repo)
            result.append({"target": name, "status": "recorded", "exceptions": rows})
        print(name, result[-1]["status"], len(result[-1].get("exceptions", [])))
    return result
