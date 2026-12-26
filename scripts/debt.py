"""Read only repository-owned dependency exception records."""

import json


def exceptions(root):
    path = root / "debt.json"
    if path.resolve() != path:
        raise ValueError("Unsafe exception record")
    data = json.loads(path.read_text(encoding="utf8"))
    if (
        not isinstance(data, dict)
        or type(data.get("schema")) is not int
        or data["schema"] != 1
        or not isinstance(data.get("exceptions"), list)
    ):
        raise ValueError("Invalid debt schema")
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
