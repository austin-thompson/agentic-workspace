"""Verify offline, provider-agnostic quota-aware pool routing."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from pool_routing import select_pool


def test_quota_aware_pool_routing() -> None:
    pools = [
        {
            "id": "pool-a",
            "family": "family-alpha",
            "headroom_pct": 45,
            "available": True,
        },
        {
            "id": "pool-b",
            "family": "family-beta",
            "headroom_pct": 85,
            "available": True,
        },
        {
            "id": "pool-c",
            "family": "family-gamma",
            "headroom_pct": 10,
            "available": True,
        },
        {
            "id": "pool-d",
            "family": "family-delta",
            "headroom_pct": 95,
            "available": False,
        },
    ]

    # Builder selects highest-headroom available pool above threshold.
    builder = select_pool(pools, role="builder")
    assert builder["selected"] == "pool-b" and builder["mode"] == "primary"

    # Adversary excludes builder's family and picks highest-headroom alternate family.
    adv = select_pool(pools, role="adversary", exclude_family="family-beta")
    assert adv["selected"] == "pool-a" and adv["cross_family"] is True
    assert adv["mode"] == "cross-family"

    # Fallback to isolated same-pool session when alternate families lack headroom.
    single_family = [
        {
            "id": "pool-b",
            "family": "family-beta",
            "headroom_pct": 85,
            "available": True,
        },
        {
            "id": "pool-c",
            "family": "family-gamma",
            "headroom_pct": 5,
            "available": True,
        },
    ]
    fallback = select_pool(
        single_family, role="adversary", exclude_family="family-beta"
    )
    assert fallback["selected"] == "pool-b" and fallback["cross_family"] is False
    assert fallback["mode"] == "isolated-same-pool"

    # Stop cleanly when all pools are below minimum headroom or unavailable.
    exhausted = [
        {
            "id": "pool-a",
            "family": "family-alpha",
            "headroom_pct": 10,
            "available": True,
        },
        {
            "id": "pool-b",
            "family": "family-beta",
            "headroom_pct": 90,
            "available": False,
        },
    ]
    stopped = select_pool(exhausted, role="triage", min_headroom_pct=20)
    assert stopped["selected"] is None and stopped["mode"] == "stop-no-headroom"


if __name__ == "__main__":
    test_quota_aware_pool_routing()
    print("PASS quota-aware provider-agnostic pool routing", flush=True)
