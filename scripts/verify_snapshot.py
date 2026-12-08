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
"""

import argparse
import hashlib
import io
import json
import os
import sys
import tarfile
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILDS_PATH = os.path.join(ROOT, "snapshots", "builds.json")
if not os.path.exists(BUILDS_PATH):
    BUILDS_PATH = os.path.join(ROOT, "builds.json")
USER_AGENT = "c3pa-explorer-snapshot-verifier/1.0"


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=("head", "full"), default="head")
    ap.add_argument("--builds", default=BUILDS_PATH, help="snapshot registry json")
    ap.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout seconds")
    return ap.parse_args(argv)


def load_entry(path):
    registry = json.load(open(path, encoding="utf-8"))
    builds = registry.get("builds") or []
    if not builds:
        raise SystemExit(f"no builds recorded in {path}")
    return sorted(builds, key=lambda b: b.get("version", ""))[-1]


def request(url, method, timeout):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=timeout)


def check_head(entry, timeout):
    url = entry["url"]
    candidates = candidate_urls(url)
    last_err = None
    for u in candidates:
        print(f"HEAD {u}")
        try:
            with request(u, "HEAD", timeout) as res:
                status = res.status
            if status == 200:
                if u != url:
                    print(f"  HTTP 200 OK (legacy location; recorded URL will be valid after merge): {u}")
                else:
                    print("  HTTP 200 OK")
                return
            last_err = f"canonical URL returned HTTP {status}: {u}"
        except urllib.error.HTTPError as exc:
            last_err = f"canonical URL returned HTTP {exc.code}: {u}"
            if exc.code == 404 and u != candidates[-1]:
                continue
        except urllib.error.URLError as exc:
            last_err = f"could not reach canonical URL {u}: {exc.reason}"
    raise SystemExit(last_err)


def candidate_urls(url):
    candidates = [url]
    if "/main/snapshots/" in url:
        candidates.append(url.replace("/main/snapshots/", "/main/"))
    elif "/main/" in url:
        name = url.rsplit("/main/", 1)[1]
        if "/" not in name:
            candidates.append(url.replace("/main/" + name, "/main/snapshots/" + name))
    return candidates


def check_full(entry, timeout):
    candidates = candidate_urls(entry["url"])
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
                if u != entry["url"]:
                    print(f"  (legacy location; recorded URL will be valid after merge)")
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
            check_head(entry, args.timeout)
        else:
            check_full(entry, args.timeout)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"canonical URL returned HTTP {exc.code}: {entry['url']}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"could not reach canonical URL {entry['url']}: {exc.reason}") from exc
    print(f"OK: {entry['version']} snapshot ({args.mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
