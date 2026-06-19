"""Centralised, structured logging for the toolkit.

Every action taken by the automation is logged here so that runs are
auditable -- important in a regulated (e.g. genomics / healthcare) context.
"""
import logging
import sys

_CONFIGURED = False


def get_logger(name: str = "itops") -> logging.Logger:
    """Return a module-level logger with a consistent format.

    Logs go to stdout (picked up by Docker / systemd / journald) and can be
    redirected to a SIEM such as Wazuh, which is already part of Projet Solea.
    """
    global _CONFIGURED
    logger = logging.getLogger(name)

    if not _CONFIGURED:
        handler = logging.StreamHandler(sys.stdout)
        fmt = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
        handler.setFormatter(logging.Formatter(fmt, datefmt="%Y-%m-%d %H:%M:%S"))
        root = logging.getLogger("itops")
        root.addHandler(handler)
        root.setLevel(logging.INFO)
        root.propagate = False
        _CONFIGURED = True

    return logger
