"""Offline unit tests for gh-mirror-get core (no network)."""
import hashlib
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from gh_mirror_get import core  # noqa: E402
from gh_mirror_get.cli import _dest_for  # noqa: E402


class TestCore(unittest.TestCase):
    def test_mirror_url(self):
        self.assertEqual(core.mirror_url(None, "https://x/y"), "https://x/y")
        self.assertEqual(
            core.mirror_url("https://gh-proxy.com/", "https://x/y"),
            "https://gh-proxy.com/https://x/y",
        )

    def test_parse_digest(self):
        self.assertEqual(core.parse_digest("sha256:ABCD"), ("sha256", "abcd"))
        self.assertEqual(core.parse_digest("abcd"), ("sha256", "abcd"))
        self.assertIsNone(core.parse_digest(None))

    def test_filter_assets(self):
        assets = [{"name": "a-win64.zip"}, {"name": "b-linux.tar.gz"}]
        self.assertEqual(len(core.filter_assets(assets, "*win64*")), 1)
        self.assertEqual(len(core.filter_assets(assets, None)), 2)
        self.assertEqual(len(core.filter_assets(assets, "nomatch*")), 0)

    def test_sha256_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(b"hello")
            path = f.name
        try:
            self.assertEqual(core.sha256_file(path), hashlib.sha256(b"hello").hexdigest())
        finally:
            os.unlink(path)

    def test_dest_for(self):
        base = tempfile.mkdtemp()
        # no extension -> treated as a directory, created + joined
        d = os.path.join(base, "downloads")
        self.assertEqual(_dest_for(d, "a.zip", False), os.path.join(d, "a.zip"))
        self.assertTrue(os.path.isdir(d))
        # has extension -> treated as an explicit file path
        f = os.path.join(base, "renamed.bin")
        self.assertEqual(_dest_for(f, "a.zip", False), f)
        # multi-asset always a directory
        m = os.path.join(base, "multi")
        self.assertEqual(_dest_for(m, "b.zip", True), os.path.join(m, "b.zip"))
        self.assertTrue(os.path.isdir(m))
        # current dir
        self.assertEqual(_dest_for(".", "c.zip", False), os.path.join(".", "c.zip"))


if __name__ == "__main__":
    unittest.main()
