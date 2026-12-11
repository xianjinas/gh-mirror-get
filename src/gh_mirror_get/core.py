"""Core logic for gh-mirror-get.

Zero third-party dependencies: standard library only.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request

USER_AGENT = "gh-mirror-get/0.1 (+https://github.com/xianjinas/gh-mirror-get)"
REPO_URL = "https://github.com/xianjinas/gh-mirror-get"

# Mirror prefixes. None == direct (no prefix).
# A prefix is prepended to the original full URL:
#   https://gh-proxy.com/ + https://github.com/o/r/releases/download/t/a
DEFAULT_MIRRORS = [
    None,
    "https://gh-proxy.com/",
    "https://ghfast.top/",
    "https://ghproxy.net/",
]
# Base order used for GitHub API (releases metadata).
API_BASES = [
    None,
    "https://gh-proxy.com/",
    "https://ghfast.top/",
    "https://ghproxy.net/",
]


def mirror_url(prefix, url):
    """Prepend a mirror prefix to an absolute URL (None -> unchanged)."""
    if not prefix:
        return url
    return prefix.rstrip("/") + "/" + url


def _open(url, method="GET", headers=None, timeout=20, data=None):
    h = {"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h, method=method, data=data)
    return urllib.request.urlopen(req, timeout=timeout)


def api_get_json(owner, repo, path, token=None, timeout=20):
    """Fetch JSON from the GitHub REST API, falling back to mirrors.

    A token is only attached on the direct connection so it is never
    forwarded to a third-party mirror.
    """
    orig = "https://api.github.com/repos/%s/%s%s" % (owner, repo, path)
    last = None
    for pref in API_BASES:
        url = mirror_url(pref, orig)
        headers = {}
        if token and pref is None:
            headers["Authorization"] = "Bearer " + token
        try:
            with _open(url, headers=headers, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError("failed to fetch API %s via any endpoint: %s" % (path, last))


def get_latest_release(owner, repo, token=None):
    return api_get_json(owner, repo, "/releases/latest", token)


def get_release_by_tag(owner, repo, tag, token=None):
    return api_get_json(owner, repo, "/releases/tags/" + urllib.parse.quote(tag), token)


def filter_assets(assets, pattern):
    """Return assets whose name matches an fnmatch glob (all if pattern is falsy)."""
    if not pattern:
        return list(assets)
    return [a for a in assets if fnmatch.fnmatch(a.get("name", ""), pattern)]


def sha256_file(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def parse_digest(digest):
    """Turn 'sha256:abcd...' into ('sha256', 'abcd...'). Returns None if empty."""
    if not digest:
        return None
    if ":" in digest:
        algo, val = digest.split(":", 1)
        return algo.lower(), val.lower()
    return "sha256", digest.lower()


def measure(prefix, url, timeout=5):
    """Return latency in seconds if the URL is reachable via prefix, else None."""
    full = mirror_url(prefix, url)
    t0 = time.time()
    try:
        req = urllib.request.Request(
            full,
            headers={"User-Agent": USER_AGENT, "Range": "bytes=0-1023"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read(64)
        return time.time() - t0
    except Exception:  # noqa: BLE001
        return None


def pick_mirrors(url, prefixes, timeout=5, log=None):
    """Probe every prefix, return reachable ones as [(prefix, latency)] fastest first."""
    found = []
    for p in prefixes:
        lat = measure(p, url, timeout)
        name = p or "direct"
        if lat is not None:
            found.append((p, lat))
            if log:
                log("  ok   %-22s %5.0f ms" % (name, lat * 1000))
        else:
            if log:
                log("  fail %s" % name)
    found.sort(key=lambda x: x[1])
    return found


def download(url, prefix, dest, expected=None, resume=True, log=None, chunk=1 << 16):
    """Download url via prefix into dest, resuming .part and verifying SHA256.

    expected: (algo, hexdigest) or None. Returns dict with path/bytes/verified.
    """
    full = mirror_url(prefix, url)
    part = dest + ".part"
    parent = os.path.dirname(os.path.abspath(dest))
    os.makedirs(parent, exist_ok=True)

    headers = {"User-Agent": USER_AGENT}
    pos = 0
    if resume and os.path.exists(part):
        pos = os.path.getsize(part)
        if pos > 0:
            headers["Range"] = "bytes=%d-" % pos
    mode = "ab" if pos > 0 else "wb"

    req = urllib.request.Request(full, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        total = None
        cr = r.headers.get("Content-Range")
        cl = r.headers.get("Content-Length")
        if pos > 0 and getattr(r, "status", 200) == 200:
            pos = 0
            mode = "wb"
        if cr and "/" in cr:
            total = int(cr.rsplit("/", 1)[-1])
        elif cl:
            total = int(cl) + (pos if getattr(r, "status", 200) == 206 else 0)
        with open(part, mode) as f:
            got = pos
            while True:
                block = r.read(chunk)
                if not block:
                    break
                f.write(block)
                got += len(block)
                if log and total:
                    log("  %5.1f%%  %d/%d" % (got * 100.0 / total, got, total), end="\r")
    if log:
        log("")

    verified = None
    if expected:
        algo, want = expected
        h = hashlib.new(algo)
        with open(part, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        got_hex = h.hexdigest()
        verified = got_hex == want
        if not verified:
            raise RuntimeError("checksum mismatch: want %s got %s" % (want, got_hex))

    os.replace(part, dest)
    return {"path": dest, "bytes": os.path.getsize(dest), "verified": verified}
