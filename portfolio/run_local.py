#!/usr/bin/env python3
"""Free local runner: sync, rebuild, and copy into a checkout. It never commits or pushes.

    python3 run_local.py --repo PATH            dry run of the sync only
    python3 run_local.py --repo PATH --apply    sync, rebuild ../site, copy into PATH

Exit codes follow sync_public.py: 0 no change, 3 change ready to review, 2 rejected.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import integrate
import sync_public


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)
    code, report = sync_public.run(apply=args.apply)
    print(json.dumps(report, indent=2))  # ASCII, so any console can show it
    if code == 2 or not args.apply:
        return code
    # Copying again after "no change" is harmless and repairs an earlier run that stopped half-way.
    if integrate.main(["--repo", str(args.repo), "--apply"]) != 0:
        return 2
    print(f"\nReview, then publish yourself:\n  git -C {args.repo} status --short\n  git -C {args.repo} diff --stat")
    return code


if __name__ == "__main__":
    sys.exit(main())
