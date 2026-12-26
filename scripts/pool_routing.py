"""Provider-agnostic, quota-aware pool routing for workspace role tiers."""

from typing import Any

VALID_ROLES = ("triage", "builder", "adversary")


def select_pool(
    pools: list[dict[str, Any]],
    *,
    role: str,
    exclude_family: str | None = None,
    min_headroom_pct: int = 20,
) -> dict[str, Any]:
    """Select an eligible model pool for a role using offline quota headroom snapshots.

    Never performs network or live provider calls.
    """
    if role not in VALID_ROLES:
        raise ValueError(f"Unsupported role tier: {role!r}")

    eligible: list[dict[str, Any]] = []
    for pool in pools:
        if not pool.get("available", True):
            continue
        headroom = pool.get("headroom_pct")
        if type(headroom) is not int or headroom < min_headroom_pct:
            continue
        tiers = pool.get("roles") or VALID_ROLES
        if role not in tiers:
            continue
        eligible.append(pool)

    if not eligible:
        return {
            "selected": None,
            "mode": "stop-no-headroom",
            "role": role,
            "cross_family": False,
            "reason": f"No eligible pool with >= {min_headroom_pct}% headroom for role {role!r}.",
        }

    # For adversary role, prefer a different model family when available.
    if role == "adversary" and exclude_family:
        cross = [p for p in eligible if p.get("family") != exclude_family]
        if cross:
            best = max(cross, key=lambda p: int(p["headroom_pct"]))
            return {
                "selected": best["id"],
                "family": best.get("family"),
                "headroom_pct": best["headroom_pct"],
                "mode": "cross-family",
                "role": role,
                "cross_family": True,
                "reason": f"Selected cross-family pool {best['id']!r} ({best['headroom_pct']}% headroom).",
            }
        best = max(eligible, key=lambda p: int(p["headroom_pct"]))
        return {
            "selected": best["id"],
            "family": best.get("family"),
            "headroom_pct": best["headroom_pct"],
            "mode": "isolated-same-pool",
            "role": role,
            "cross_family": False,
            "reason": f"No alternate family available; use fresh isolated session on {best['id']!r}.",
        }

    best = max(eligible, key=lambda p: int(p["headroom_pct"]))
    return {
        "selected": best["id"],
        "family": best.get("family"),
        "headroom_pct": best["headroom_pct"],
        "mode": "primary",
        "role": role,
        "cross_family": False,
        "reason": f"Selected pool {best['id']!r} ({best['headroom_pct']}% headroom) for {role!r}.",
    }
