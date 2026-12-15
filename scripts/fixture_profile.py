#!/usr/bin/env python3
"""Resolve the checked-in fixture profile with env > profile > default precedence.

The profile (`tests/fixture-profile.json` by default) records the deterministic
fixture DB path, how many documents per subset to keep, and which canonical
snapshot archive (and hash / verification mode) the fixture is derived from.

Precedence for every key:
    explicit CLI flag (where a script has one)  >  environment variable  >  profile  >  built-in default

Environment overrides:
    C3PA_FIXTURE_PROFILE          profile JSON path (default tests/fixture-profile.json)
    C3PA_DB_PATH                  fixture DB path (env > profile db_path > data/explorer.db)
    C3PA_FIXTURE_DOCS_PER_SUBSET  docs per subset (env > profile docs_per_subset > 5)
    C3PA_FIXTURE_ARCHIVE          snapshot archive path
    C3PA_FIXTURE_ARCHIVE_SHA256   expected archive SHA-256
    C3PA_SNAPSHOT_VERIFY_MODE     head | full

Stdlib only. Usage:
    python scripts/fixture_profile.py --get db_path
    python scripts/fixture_profile.py --print
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PROFILE = os.path.join(ROOT, "tests", "fixture-profile.json")

DEFAULTS = {
    "db_path": "data/explorer.db",
    "docs_per_subset": 5,
    "snapshot.archive": "snapshots/c3pa-db_v0.1_663586da.tar.gz",
    "snapshot.archive_sha256": "",
    "snapshot.verify_mode": "full",
}

PATH_KEYS = ("db_path", "snapshot.archive")

ENV_KEYS = {
    "db_path": "C3PA_DB_PATH",
    "docs_per_subset": "C3PA_FIXTURE_DOCS_PER_SUBSET",
    "snapshot.archive": "C3PA_FIXTURE_ARCHIVE",
    "snapshot.archive_sha256": "C3PA_FIXTURE_ARCHIVE_SHA256",
    "snapshot.verify_mode": "C3PA_SNAPSHOT_VERIFY_MODE",
}


def profile_path():
    raw = os.environ.get("C3PA_FIXTURE_PROFILE") or ""
    if not raw:
        return DEFAULT_PROFILE
    return raw if os.path.isabs(raw) else os.path.join(ROOT, raw)


def _lookup(data, dotted):
    cur = data
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _abs(value):
    value = os.path.expanduser(str(value))
    return value if os.path.isabs(value) else os.path.normpath(os.path.join(ROOT, value))


def load_profile():
    """Load the profile JSON (empty dict when using built-in defaults)."""
    path = profile_path()
    if not os.path.exists(path):
        if os.environ.get("C3PA_FIXTURE_PROFILE"):
            raise SystemExit(f"fixture profile not found: {path}")
        return path, {}
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise SystemExit(f"fixture profile must be a JSON object: {path}")
    version = data.get("schema_version", 1)
    if version != 1:
        raise SystemExit(f"unsupported fixture profile schema_version {version!r} in {path}")
    return path, data


def resolve_profile():
    """Return resolved fixture settings with env > profile > default precedence."""
    path, profile = load_profile()
    out = {}
    for key, default in DEFAULTS.items():
        value = _lookup(profile, key)
        if value is None or value == "":
            value = default
        env_name = ENV_KEYS[key]
        env_value = os.environ.get(env_name)
        if env_value is not None and env_value != "":
            value = env_value
        if key in PATH_KEYS:
            value = _abs(value)
        elif key == "docs_per_subset":
            try:
                value = int(value)
            except (TypeError, ValueError):
                raise SystemExit(f"invalid {env_name}/profile value for {key}: {value!r}")
        out[key] = value
    out["profile_path"] = path
    out["profile_loaded"] = path if os.path.exists(path) else ""
    if out["snapshot.verify_mode"] not in ("head", "full"):
        raise SystemExit(
            "invalid snapshot.verify_mode (expected head or full): "
            f"{out['snapshot.verify_mode']!r}"
        )
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--get", choices=tuple(DEFAULTS) + ("name", "profile_path"),
                    help="print one resolved value")
    ap.add_argument("--print", action="store_true", help="print all resolved values as JSON")
    args = ap.parse_args(argv)
    resolved = resolve_profile()
    _, profile = load_profile()
    resolved["name"] = profile.get("name", "defaults")
    if args.get:
        value = resolved.get(args.get)
        if value is None:
            raise SystemExit(f"unknown profile key: {args.get}")
        print(value)
        return 0
    if args.print or not args.get:
        print(json.dumps(resolved, indent=2, sort_keys=True))
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
