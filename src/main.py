"""IT Ops Automation Toolkit — CLI entrypoint.

Examples
--------
    # Run Module 1 once against mock data (no credentials needed):
    python -m src.main module1 --once

    # Look up a single user's devices across Intune + Jamf:
    python -m src.main lookup --user alice@example.com

Set DRY_RUN=false and the relevant env vars (see .env.example) to run live.
"""
import argparse
import json
import sys

from .core.config import load_settings
from .core.logger import get_logger

log = get_logger("main")


def cmd_module1(args):
    from .module1_ticketing.processor import TicketProcessor
    settings = load_settings()
    proc = TicketProcessor(settings)
    report = proc.run_once()
    print(json.dumps(report, indent=2))


def cmd_lookup(args):
    from .connectors.intune_client import IntuneClient
    from .connectors.jamf_client import JamfClient
    from .module1_ticketing.enrichment import find_user_devices, build_snapshot_comment
    settings = load_settings()
    devices = find_user_devices(args.user, IntuneClient(settings), JamfClient(settings))
    print(build_snapshot_comment(args.user, devices))


def cmd_triage(args):
    from .module1_ticketing.triage import classify
    result = classify(args.summary, args.description or "")
    print(json.dumps(result.__dict__, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="itops", description="IT Ops Automation Toolkit")
    sub = p.add_subparsers(dest="command", required=True)

    m1 = sub.add_parser("module1", help="Run the Jira ticketing automation")
    m1.add_argument("--once", action="store_true", help="Single pass then exit")
    m1.set_defaults(func=cmd_module1)

    lk = sub.add_parser("lookup", help="Unified device lookup for a user")
    lk.add_argument("--user", required=True, help="User email / UPN")
    lk.set_defaults(func=cmd_lookup)

    tr = sub.add_parser("triage", help="Classify a ticket summary")
    tr.add_argument("--summary", required=True)
    tr.add_argument("--description", default="")
    tr.set_defaults(func=cmd_triage)

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    settings = load_settings()
    if settings.dry_run:
        log.info("Running in DRY_RUN mode (mock data, no live writes).")
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
