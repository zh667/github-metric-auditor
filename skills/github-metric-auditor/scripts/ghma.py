#!/usr/bin/env python3
"""Self-contained entry point used when the Skill is installed without the package."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from github_metric_auditor.cli import main  # noqa: E402

raise SystemExit(main())
