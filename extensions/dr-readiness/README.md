# Multi-region DR readiness validator (offline prototype)

This extension is an AI-assisted prototype prepared for the repository owner's
review. It is separate from the imported [SUSE upstream
project](https://github.com/SUSE/ha-sap-terraform-deployments).
No upstream source, license, Terraform module, or authorship is changed. The
extension is offered under GPL-3.0-or-later (see the repository LICENSE).
It is not a production deployment, evaluated publication, or claim of the
repository owner's authorship or independent contribution.

The Terraform project's infrastructure abstractions configure cloud resources.
This independent, standard-library Python CLI consumes a normalized synthetic
JSON topology instead and aggregates declared evidence for a candidate
cross-region recovery plan. It performs no cloud API, network, SSH, database,
fencing, or failover operations. It does not run or parse Terraform.

| Check | PASS | BLOCKED | UNKNOWN |
|---|---|---|---|
| Region and fault-domain separation | Distinct identifiers | Identical identifiers | Missing/non-string identifiers |
| RTO and RPO objectives | Nonnegative finite values | — | Missing/malformed target |
| Replication | Healthy, fresh observation | Fresh degraded/stopped state | Unknown/stale observations |
| Lag and exercise RTO/RPO | Numeric observed value at or below target | Fresh numeric observation exceeds target | Missing/invalid value, target or freshness |
| Five explicit readiness gates | Each is true | Any explicitly false | Missing or non-boolean |

An observed timestamp must fall within the inclusive 24 hours before the
specified reference time (not in the future); this is an illustrative policy,
not an SAP HANA product guarantee. Seconds are the unit for targets and
observations. Replication lag is a preliminary screening metric, not a
measurement of durable data loss. Exercise RPO should represent separately
captured recovery evidence. Values supplied here are entirely synthetic.

The result has a verdict, individual checks with a state and a reason,
and a scope notice. One explicit blocked check overrides unknown checks;
unknown checks override all-pass. A READY verdict confirms only that the
supplied data passed these rules. It never authorizes failover. Gate
attestations are supplied booleans, not independently validated evidence.
Missing or malformed inputs are conservatively UNKNOWN, and malformed
top-level JSON produces an unknown result with an error.

## Run locally (Python 3.8+)

From the repository root:
    
    python extensions/dr-readiness/validator.py extensions/dr-readiness/examples/ready.json --as-of 2026-01-01T10:00:00Z
    python extensions/dr-readiness/validator.py extensions/dr-readiness/examples/blocked.json --as-of 2026-01-01T10:00:00Z
    python extensions/dr-readiness/validator.py extensions/dr-readiness/examples/unknown.json --as-of 2026-01-01T10:00:00Z
    python -m unittest discover -s extensions/dr-readiness/tests -v

Exit codes: 0 READY, 1 BLOCKED, 2 UNKNOWN. The three fixtures respectively
represent complete synthetic evidence, duplicated region plus excessive
lag, and stale replication plus missing backup-restore attestation.

## Reproducible test evidence

Actual local run of the unittest command returned 7 passing test methods,
including the three CLI fixtures, invalid numeric types, stale/future evidence,
the precedence of explicit blockers, excessive RTO, malformed JSON, and
timezone requirement. These are software tests with synthetic inputs only,
not measured cloud recovery times or real HA/DR exercises.

## Limits and next work

Different strings do not prove cloud-region independence or actual fault
isolation. The model has no quorum/fencing telemetry, topology discovery,
authentication, evidence provenance, immutable record storage or live HANA
system replication integration. Before any operational use, a human engineer
must design and review trusted input adapters, provider-specific region and
zone semantics, objective definitions, actual permitted telemetry, evidence
freshness rules, infrastructure dependencies, HANA role and replication
semantics, runbook gates, and controlled recovery exercises. Keep the validator
read-only; authorization and execution belong in separately governed tooling.
