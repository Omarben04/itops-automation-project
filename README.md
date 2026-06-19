# IT Ops Automation Toolkit

A modular automation toolkit for IT Operations, built around a single idea:

> **monitoring detects an issue → a Jira ticket is opened → the ticket is auto-enriched with device data from Intune/Jamf → safe issues are auto-remediated → every action is logged.**

It connects the tools a modern IT Ops team actually runs — **Jira, Microsoft Intune, Jamf Pro, Azure, Active Directory, and the monitoring/EDR/NDR stack** — into one coherent, auditable workflow.

Built as a proof-of-concept in a personal homelab (see [Projet Solea](#about--projet-solea)) to explore the real patterns and constraints of IT support automation.

> ⚠️ **Runs offline.** Everything ships with a `DRY_RUN` mode and mock data, so you can clone and run the full pipeline **without any credentials**. No live system is ever touched unless you explicitly set `DRY_RUN=false`.

---

## Quick start

```bash
git clone https://github.com/omarben04/itops-automation.git
cd itops-automation
pip install -r requirements.txt

# Run the flagship module against mock data — no credentials needed:
python -m src.main module1 --once

# Unified device lookup for one user across Intune + Jamf:
python -m src.main lookup --user bob@example.com

# Classify a ticket:
python -m src.main triage --summary "FileVault not compliant after update"
```

Run the tests:

```bash
pytest -q
```

---

## Modules

| # | Module | What it does | Status |
|---|--------|--------------|--------|
| **1** | **Jira Ticketing** | Auto-triage (category + priority), auto-enrichment with cross-platform device data, safe auto-remediation, write-back to Jira | ✅ **Complete & runnable** |
| 2 | MDM (Intune + Jamf) | Unified device lookup; fleet-wide compliance-drift detection that feeds Module 1 | ✅ Functional |
| 3 | Azure Backup | Backup-as-code: versioned, immutable config snapshots to Azure Blob (ransomware-resistant) | ✅ Functional |
| 4 | Active Directory | Joiner/Mover/Leaver lifecycle driven by an RBAC department matrix | ✅ Functional |
| 5 | Monitoring & Alerting | Normalise + dedupe alerts from Zabbix / Wazuh / Defender / NDR → auto-create Jira tickets (closes the loop to Module 1) | ✅ Functional |

---

## Module 1 — the flagship

The headline feature is **auto-enrichment**. On almost every endpoint ticket, a
technician manually opens the Intune or Jamf console to check the device state.
Module 1 does it automatically: it looks the reporter up across **both**
platforms and posts a single consolidated snapshot as a Jira comment.

Example comment posted automatically on a ticket:

```
🔎 Auto-enrichment — devices for bob@example.com

• BOB-LAPTOP-01 (Intune) — Dell Latitude 7440 / Windows 11 23H2
    Compliant: ❌  Encrypted: ✅  Last sync: 2026-06-19T07:12:00Z
```

Pipeline per ticket:

```
        ┌─────────┐   ┌────────────┐   ┌──────────────┐   ┌──────────────┐
Jira →  │ triage  │ → │ enrichment │ → │  Jira fields │ → │ remediation  │ → Jira
        │ cat/pri │   │ Intune+Jamf│   │ pri + labels │   │ (safe only)  │
        └─────────┘   └────────────┘   └──────────────┘   └──────────────┘
```

**Auto-remediation is deliberately conservative** — only idempotent,
non-destructive actions (e.g. forcing a device check-in) run automatically.
Anything risky stays human-in-the-loop. Narrow scope first, build trust, widen
later.

---

## Architecture

```
src/
├── core/              config loader · logging · HTTP with retry/backoff
├── connectors/        jira_client · intune_client (Graph) · jamf_client
├── module1_ticketing/ triage · enrichment · remediation · processor
├── module2_mdm/       compliance drift detection
├── module3_backup/    azure backup-as-code
├── module4_ad/        AD joiner/mover/leaver
├── module5_monitoring/alert aggregator
└── main.py            CLI entrypoint
```

Design principles:
- **Connectors are isolated** — one failing platform never breaks a run.
- **Secrets only from environment variables**, never in code (`.env.example`).
- **Everything is logged** — runs are auditable, important in a regulated
  (healthcare / genomics) context. Logs are structured for ingestion into a
  SIEM such as Wazuh.

---

## Going live

1. Copy `.env.example` → `.env` and fill in your credentials.
2. Set `DRY_RUN=false`.
3. Required scopes:
   - **Jira:** API token for a service account.
   - **Intune:** Azure AD app registration with
     `DeviceManagementManagedDevices.Read.All` (+ `ReadWrite.All` for remediation).
   - **Jamf:** an API Role/Client with read inventory + management framework redeploy.

---

## Roadmap

- [ ] Webhook trigger for real-time processing (replace polling)
- [ ] Pluggable ML classifier behind the triage interface
- [ ] Teams / email notifications on auto-remediation
- [ ] Per-action metrics → Grafana dashboard

---

## About — Projet Solea

This toolkit extends **Projet Solea**, my homelab: a hybrid infrastructure on a
Dell PowerEdge T340 running Proxmox VE (30+ VMs), pfSense, IPSec VPN, VLAN
segmentation, OSPF, **Zabbix**, **Wazuh SIEM**, and Asterisk VoIP. Modules 2 and
5 reuse that monitoring stack directly.

---

*Built by Omar — student in Networks & Cybersecurity. Feedback welcome.*
