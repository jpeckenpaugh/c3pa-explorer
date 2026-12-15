#!/usr/bin/env python3
"""Verify the canonical snapshot URL recorded in builds.json.

Two modes:
  head  - lightweight check that the URL returns HTTP 200 (PR CI).
  full  - download the archive and verify both recorded hashes:
            sha256(downloaded tar.gz) == envelope_hash
            sha256(extracted explorer.db) == db_sha256
          (main pushes, scheduled runs, release checks).

Stdlib only. Usage:
    python scripts/verify_snapshot.py --mode head
    python scripts/verify_snapshot.py --mode full
    python scripts/verify_snapshot.py --mode full --ref <git-sha>

When --ref (or C3PA_SNAPSHOT_REF) is supplied, the raw.githubusercontent.com URL
for that ref is tried first, so CI verifies the exact tested commit rather than
whatever mutable `main` currently points at. If the pinned URL is unavailable
it falls back to the URL recorded in builds.json.

Default mode precedence: --mode > C3PA_SNAPSHOT_VERIFY_MODE > fixture profile
snapshot.verify_mode > head.
"""

import argparse
import hashlib
import io
import json
import os
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDS_PATH = os.path.join(ROOT, "snapshots", "builds.json")
if not os.path.exists(BUILDS_PATH):
    BUILDS_PATH = os.path.join(ROOT, "builds.json")
USER_AGENT = "c3pa-explorer-snapshot-verifier/1.0"


def default_mode():
    env_mode = os.environ.get("C3PA_SNAPSHOT_VERIFY_MODE") or ""
    if env_mode:
        return env_mode
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from fixture_profile import resolve_profile
        return resolve_profile()["snapshot.verify_mode"]
    except SystemExit:
        raise
    except Exception:
        return "head"


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("head", "full"), default=None,
                    help="verification mode (default: env/profile, then head)")
    ap.add_argument("--ref", default=None,
                    help="git ref/SHA to prefer for the raw snapshot URL "
                         "(default: C3PA_SNAPSHOT_REF env)")
    ap.add_argument("--builds", default=BUILDS_PATH, help="snapshot registry json")
    ap.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout seconds")
    args = ap.parse_args(argv)
    if args.mode is None:
        args.mode = default_mode()
    if args.ref is None:
        args.ref = os.environ.get("C3PA_SNAPSHOT_REF") or ""
    return args


def load_entry(path):
    registry = json.load(open(path, encoding="utf-8"))
    builds = registry.get("builds") or []
    if not builds:
        raise SystemExit(f"no builds recorded in {path}")
    return sorted(builds, key=lambda b: b.get("version", ""))[-1]


def request(url, method, timeout):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def check_head(entry, timeout, ref=""):
    url = entry["url"]
    candidates = candidate_urls(url, ref)
    last_err = None
    for u in candidates:
        print(f"HEAD {u}")
        try:
            with request(u, "HEAD", timeout) as res:
                status = res.status
            if status == 200:
                if u == url:
                    print("  HTTP 200 OK")
                elif ref and f"/{ref}/" in u:
                    print(f"  HTTP 200 OK (pinned ref {ref})")
                else:
                    print("  HTTP 200 OK (legacy location; recorded URL will be valid after merge)")
                return
            last_err = f"canonical URL returned HTTP {status}: {u}"
        except urllib.error.HTTPError as exc:
            last_err = f"canonical URL returned HTTP {exc.code}: {u}"
            if exc.code == 404 and u != candidates[-1]:
                continue
        except urllib.error.URLError as exc:
            last_err = f"could not reach canonical URL {u}: {exc.reason}"
    raise SystemExit(last_err)


def candidate_urls(url, ref=""):
    candidates = []
    if ref:
        parsed = urllib.parse.urlparse(url)
        parts = parsed.path.lstrip("/").split("/", 4)
        # raw.githubusercontent.com/<owner>/<repo>/<branch>/<path...>
        if parsed.netloc == "raw.githubusercontent.com" and len(parts) == 5:
            owner, repo, first, remainder = parts[0], parts[1], parts[3], parts[4]
            pinned = f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{first}/{remainder}"
            candidates.append(pinned)
    candidates.append(url)
    if "/main/snapshots/" in url:
        candidates.append(url.replace("/main/snapshots/", "/main/"))
    elif "/main/" in url:
        name = url.rsplit("/main/", 1)[1]
        if "/" not in name:
            candidates.append(url.replace("/main/" + name, "/main/snapshots/" + name))
    # De-duplicate while preserving preference order.
    seen = set()
    return [u for u in candidates if not (u in seen or seen.add(u))]


def check_full(entry, timeout, ref=""):
    candidates = candidate_urls(entry["url"], ref)
    archive = None
    url = candidates[0]
    last_err = None
    for u in candidates:
        print(f"GET  {u}")
        try:
            with request(u, "GET", timeout) as res:
                if res.status != 200:
                    last_err = f"canonical URL returned HTTP {res.status}: {u}"
                    continue
                archive = res.read()
                url = u
                if u == entry["url"]:
                    pass
                elif ref and f"/{ref}/" in u:
                    print(f"  (downloaded pinned ref {ref})")
                else:
                    print("  (legacy location; recorded URL will be valid after merge)")
                break
        except urllib.error.HTTPError as exc:
            last_err = f"canonical URL returned HTTP {exc.code}: {u}"
            if exc.code == 404 and u != candidates[-1]:
                continue
        except urllib.error.URLError as exc:
            last_err = f"could not reach canonical URL {u}: {exc.reason}"
    if archive is None:
        raise SystemExit(last_err)
    envelope = hashlib.sha256(archive).hexdigest()
    print(f"  downloaded {len(archive):,} bytes")
    print(f"  envelope  {envelope}")
    print(f"  recorded  {entry['envelope_hash']}")
    if envelope != entry["envelope_hash"]:
        raise SystemExit("envelope_hash mismatch: downloaded archive does not match builds.json")

    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tf:
        members = [m for m in tf.getmembers() if m.isfile() and m.name.lower().endswith(".db")]
        if len(members) != 1:
            raise SystemExit(f"expected exactly one .db in archive; got {[m.name for m in members]}")
        db_bytes = tf.extractfile(members[0]).read()
    db_sha = hashlib.sha256(db_bytes).hexdigest()
    print(f"  db        {members[0].name} ({len(db_bytes):,} bytes)")
    print(f"  db sha256 {db_sha}")
    print(f"  recorded  {entry['db_sha256']}")
    if db_sha != entry["db_sha256"]:
        raise SystemExit("db_sha256 mismatch: extracted database does not match builds.json")
    if "db_bytes" in entry and len(db_bytes) != entry["db_bytes"]:
        raise SystemExit(
            f"db_bytes mismatch: downloaded {len(db_bytes):,}, recorded {entry['db_bytes']:,}"
        )
    print("  hashes verified")


def main(argv=None):
    args = parse_args(argv)
    entry = load_entry(args.builds)
    try:
        if args.mode == "head":
            check_head(entry, args.timeout, args.ref)
        else:
            check_full(entry, args.timeout, args.ref)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"canonical URL returned HTTP {exc.code}: {entry['url']}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"could not reach canonical URL {entry['url']}: {exc.reason}") from exc
    print(f"OK: {entry['version']} snapshot ({args.mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
