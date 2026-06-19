# Architecture notes

## Data flow (closed loop)

```
Monitoring (Zabbix / Wazuh / Defender / NDR)
        │  Module 5: normalise → dedupe
        ▼
   Jira ticket created
        │  Module 1: triage → enrich (Intune/Jamf) → remediate
        ▼
   Ticket updated + (optionally) auto-resolved
```

## Why DRY_RUN by default
Safety. The toolkit can be cloned, read, and executed by anyone (a reviewer, a
new teammate) with zero risk to production. Live writes require an explicit
`DRY_RUN=false` plus real credentials.

## Extending triage
`src/module1_ticketing/triage.py` exposes a single `classify()` function and a
`TriageResult`. Swap the rule engine for an ML model without touching the rest
of the pipeline — the contract stays the same.

## Security posture
- No secrets in code; all via environment.
- Least-privilege API scopes documented in README.
- Conservative auto-remediation (idempotent, non-destructive only).
- Structured logs suitable for SIEM ingestion (Wazuh).
