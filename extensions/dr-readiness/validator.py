#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Readiness assessment for synthetic, normalized disaster-recovery evidence."""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path

GATES = ("fencing_verified", "backup_restore_verified", "failover_runbook_reviewed",
         "network_dns_verified", "dependencies_verified")


def assess(data, as_of):
    """Return conservative readiness with independently reported checks."""
    checks = []

    def record(name, state, reason):
        checks.append({"check": name, "state": state, "reason": reason})

    def section(name):
        value = data.get(name)
        return value if isinstance(value, dict) else {}

    def number(value):
        return ((type(value) is int and value >= 0) or
                (type(value) is float and math.isfinite(value) and value >= 0))

    def fresh(value):
        try:
            stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                return False
            age = (as_of - stamp).total_seconds()
            return 0 <= age <= 86400
        except (AttributeError, TypeError, ValueError):
            return False

    def separation(name, key):
        p, s = source.get(key), standby.get(key)
        if not all(isinstance(x, str) and x.strip() for x in (p, s)):
            record(name, "UNKNOWN", "Both site identifiers are required.")
        elif p.strip().casefold() == s.strip().casefold():
            record(name, "BLOCKED", "Primary and recovery identifiers are identical.")
        else:
            record(name, "PASS", "Primary and recovery identifiers differ; declared evidence only.")

    source, standby = section("primary"), section("recovery")
    separation("region_separation", "region")
    separation("fault_domain_separation", "fault_domain")

    objective, replication, exercise = (section(n) for n in
                                         ("objectives", "replication", "exercise"))
    rto, rpo = objective.get("rto_seconds"), objective.get("rpo_seconds")
    for key, val in (("rto", rto), ("rpo", rpo)):
        record(key + "_objective", "PASS" if number(val) else "UNKNOWN",
               "Declared objective valid." if number(val) else "Nonnegative numeric target required.")

    def bound(name, observed, limit, valid):
        if not valid or not number(observed) or not number(limit):
            record(name, "UNKNOWN", "Fresh, numeric observations and targets required.")
        elif observed > limit:
            record(name, "BLOCKED", f"Observed {observed}s exceeds target {limit}s.")
        else:
            record(name, "PASS", f"Observed {observed}s within target {limit}s.")

    replication_fresh = fresh(replication.get("observed_at"))
    state = replication.get("state")
    if not replication_fresh or state not in ("healthy", "degraded", "stopped"):
        record("replication", "UNKNOWN", "Known state observed within previous 24h required.")
    else:
        record("replication", "PASS" if state == "healthy" else "BLOCKED",
               f"Declared replication state: {state}.")
    bound("replication_lag", replication.get("lag_seconds"), rpo, replication_fresh)

    exercise_fresh = fresh(exercise.get("observed_at"))
    bound("exercise_rto", exercise.get("observed_rto_seconds"), rto, exercise_fresh)
    bound("exercise_rpo", exercise.get("observed_rpo_seconds"), rpo, exercise_fresh)

    gates = section("gates")
    for key in GATES:
        val = gates.get(key)
        if val is True:
            record(key, "PASS", "Explicit synthetic attestation.")
        elif val is False:
            record(key, "BLOCKED", "Explicit failed readiness gate.")
        else:
            record(key, "UNKNOWN", "Boolean attestation required.")

    states = {c["state"] for c in checks}
    verdict = "BLOCKED" if "BLOCKED" in states else "UNKNOWN" if "UNKNOWN" in states else "READY"
    return {"verdict": verdict, "checks": checks,
            "scope": "Synthetic declared evidence only; not authority to initiate failover."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topology", type=Path)
    parser.add_argument("--as-of", required=True, help="Timezone-aware ISO-8601 reference time")
    args = parser.parse_args(argv)
    try:
        as_of = datetime.fromisoformat(args.as_of.replace("Z", "+00:00"))
        if as_of.tzinfo is None:
            raise ValueError("--as-of requires timezone information")
        as_of = as_of.astimezone(timezone.utc)
        data = json.loads(args.topology.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Topology must be a JSON object")
        result = assess(data, as_of)
    except (OSError, ValueError) as error:
        result = {"verdict": "UNKNOWN", "error": str(error)}
    print(json.dumps(result, indent=2, allow_nan=False))
    return {"READY": 0, "BLOCKED": 1, "UNKNOWN": 2}[result["verdict"]]


if __name__ == "__main__":
    raise SystemExit(main())
