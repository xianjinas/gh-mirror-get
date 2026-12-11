"""Command-line interface for gh-mirror-get."""
from __future__ import annotations

import argparse
import os
import sys
import urllib.parse

from . import __version__, core


def _make_log(quiet):
    if quiet:
        return lambda *a, **k: None
    return lambda *a, **k: print(*a, **k)


def _collect_prefixes(args, defaults):
    prefixes = [] if args.direct_only else list(defaults)
    if args.mirror:
        for m in args.mirror:
            if not m.endswith("/"):
                m = m + "/"
            prefixes.append(m)
    return prefixes


def _dest_for(output, name, multi):
    out = output if output not in (None, "") else "."
    # Directory: multi-asset, current dir, existing dir, trailing separator,
    # or a path with no file extension (the common "just give me a dir" case).
    if (
        multi
        or out in (".", "./")
        or os.path.isdir(out)
        or out.endswith(("/", "\\"))
        or os.path.splitext(out.rstrip("/\\"))[1] == ""
    ):
        os.makedirs(out, exist_ok=True)
        return os.path.join(out, name)
    # Explicit file path: create its parent directory.
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    return out


def _download_release(args, log):
    target = args.target
    if target.count("/") != 1:
        raise SystemExit("target must be owner/repo (e.g. cli/cli)")
    owner, repo = target.split("/")
    if args.tag:
        rel = core.get_release_by_tag(owner, repo, args.tag, args.token)
    else:
        rel = core.get_latest_release(owner, repo, args.token)
    assets = rel.get("assets", [])
    tag = rel.get("tag_name", "?")

    if args.list:
        print("%s/%s  %s  (%d assets)" % (owner, repo, tag, len(assets)))
        for a in assets:
            print("  %-52s %12d  %s" % (a.get("name", ""), a.get("size", 0), a.get("digest") or ""))
        return 0

    picked = core.filter_assets(assets, args.asset)
    if args.asset and not picked:
        raise SystemExit("no asset matched %r" % args.asset)
    if not picked:
        raise SystemExit("release %s has no assets" % tag)

    prefixes = _collect_prefixes(args, core.DEFAULT_MIRRORS)
    multi = len(picked) > 1
    rc = 0
    for a in picked:
        url = a["browser_download_url"]
        expected = None if args.no_verify else core.parse_digest(a.get("digest"))
        dest = _dest_for(args.output, a.get("name", "download.bin"), multi)
        log("[*] %s  (%d bytes)  %s" % (a.get("name"), a.get("size", 0), tag))
        ranked = core.pick_mirrors(url, prefixes, timeout=args.timeout, log=log)
        if not ranked:
            log("  !! no mirror reachable")
            rc = 1
            continue
        ok = False
        for pref, _lat in ranked:
            try:
                info = core.download(url, pref, dest, expected=expected, log=log)
                log("[ok] %s  verified=%s" % (info["path"], info["verified"]))
                ok = True
                break
            except Exception as e:  # noqa: BLE001
                log("  mirror failed (%s): %s" % (pref or "direct", e))
        if not ok:
            rc = 1
    return rc


def _download_url(args, log):
    url = args.target
    name = os.path.basename(urllib.parse.urlparse(url).path) or "download.bin"
    dest = _dest_for(args.output, name, False)
    prefixes = _collect_prefixes(args, core.DEFAULT_MIRRORS)
    ranked = core.pick_mirrors(url, prefixes, timeout=args.timeout, log=log)
    if not ranked:
        raise SystemExit("no mirror reachable for %s" % url)
    for pref, _lat in ranked:
        try:
            info = core.download(url, pref, dest, expected=None, log=log)
            log("[ok] %s  (%d bytes)" % (info["path"], info["bytes"]))
            return 0
        except Exception as e:  # noqa: BLE001
            log("  mirror failed (%s): %s" % (pref or "direct", e))
    return 1


def build_parser():
    p = argparse.ArgumentParser(
        prog="gh-mirror-get",
        description="Download GitHub release assets via the fastest mirror, with SHA256 verification.",
    )
    p.add_argument("target", help="owner/repo (release mode) or a URL (with --url)")
    p.add_argument("--url", action="store_true", help="treat target as a direct URL to mirror-download")
    p.add_argument("--tag", help="release tag (default: latest)")
    p.add_argument("--asset", help="fnmatch glob to select asset name, e.g. '*win64*.zip'")
    p.add_argument("--list", action="store_true", help="list release assets and exit")
    p.add_argument("-o", "--output", default=".", help="output dir, or file path for a single asset")
    p.add_argument("--mirror", action="append", help="extra mirror prefix (repeatable)")
    p.add_argument("--direct-only", action="store_true", help="only try direct GitHub (no mirrors)")
    p.add_argument("--no-verify", action="store_true", help="skip SHA256 digest verification")
    p.add_argument("--timeout", type=int, default=5, help="per-mirror probe timeout seconds (default 5)")
    p.add_argument("--token", default=os.environ.get("GITHUB_TOKEN"), help="GitHub token (default: $GITHUB_TOKEN)")
    p.add_argument("-q", "--quiet", action="store_true", help="less output")
    p.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    log = _make_log(args.quiet)
    try:
        if args.url:
            return _download_url(args, log)
        return _download_release(args, log)
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    except SystemExit:
        raise
    except Exception as e:  # noqa: BLE001
        print("error: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
