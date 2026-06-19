"""Module 4 — Active Directory lifecycle (Joiner / Mover / Leaver).

Turns an approved HR request (e.g. a Jira ticket) into the right AD state:
create the user, place them in the correct RBAC groups for their department,
and on departure disable + archive the account.

Live mode uses LDAP (python-ldap / ldap3) against AD. DRY_RUN simply prints the
planned operations, so the decision logic is fully testable offline.
"""
from typing import Dict, List

from ..core.config import Settings
from ..core.logger import get_logger

log = get_logger("ad")

# Department -> security groups (RBAC matrix). Single source of truth.
DEPT_GROUPS: Dict[str, List[str]] = {
    "Engineering": ["GG_Engineering", "GG_VPN", "GG_GitLab"],
    "Bioinformatics": ["GG_Bioinfo", "GG_HPC", "GG_VPN"],
    "Finance": ["GG_Finance", "GG_ERP"],
    "default": ["GG_AllStaff"],
}


def plan_joiner(first: str, last: str, department: str) -> Dict:
    upn = f"{first.lower()}.{last.lower()}@example.com"
    groups = ["GG_AllStaff"] + DEPT_GROUPS.get(department, DEPT_GROUPS["default"])
    return {
        "action": "create",
        "samAccountName": f"{first[0].lower()}{last.lower()}",
        "userPrincipalName": upn,
        "ou": f"OU={department},OU=Users,DC=example,DC=com",
        "groups": sorted(set(groups)),
    }


def plan_leaver(upn: str) -> Dict:
    return {
        "action": "disable",
        "userPrincipalName": upn,
        "steps": ["disable account", "reset password", "remove from all groups",
                  "move to OU=Disabled", "revoke active sessions"],
    }


def execute(plan: Dict, settings: Settings) -> None:
    if settings.dry_run:
        log.info("[DRY_RUN] AD plan:\n%s",
                 __import__("json").dumps(plan, indent=2))
        return
    # --- live: ldap3 bind + operations ---
    import os
    from ldap3 import Server, Connection, ALL  # noqa: deferred import
    server = Server(os.environ["AD_HOST"], get_info=ALL)
    conn = Connection(server, os.environ["AD_BIND_DN"],
                      os.environ["AD_BIND_PASSWORD"], auto_bind=True)
    log.info("Bound to AD; executing %s for %s",
             plan["action"], plan.get("userPrincipalName"))
    # ... add_user / modify group membership / disable would go here ...
    conn.unbind()
