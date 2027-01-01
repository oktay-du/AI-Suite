"""Offline checks for the local network boundary and the reviewed surfaces."""

import ast
import unittest
from pathlib import Path
from urllib.request import Request

import suite_transport as net

BASE = Path(__file__).resolve().parents[1]


class Transport(unittest.TestCase):
    def test_private_services(self):
        self.assertTrue(net.check("http://127.0.0.1:8091/health"))
        for url in (
            "file:///etc/hosts",
            "ftp://localhost:80/a",
            "https://example.org",
            "http://localhost@outside.invalid:80",
            "http://127.0.0.1:8091\\other",
        ):
            with self.assertRaises((PermissionError, ValueError)):
                net.check(url)
        self.assertIsNone(
            net.Redirect(False).redirect_request(
                Request("http://localhost:8091/"),
                None,
                302,
                "",
                {},
                "https://github.com/",
            )
        )

    def test_public_downloads(self):
        for url in (
            "http://github.com/a",
            "https://unapproved.invalid",
            "https://github.com@outside.invalid",
            "https://github.com:1000/",
        ):
            with self.assertRaises((PermissionError, ValueError)):
                net.check(url, True)
        request = Request(
            "https://civitai.com/a",
            headers={"Authorization": "Bearer example", "Cookie": "sample"},
        )
        redirect = net.Redirect(True)
        follow = redirect.redirect_request(
            request, None, 302, "", {}, "https://cdn.civitai.com/file"
        )
        self.assertNotIn("Authorization", follow.headers)
        self.assertNotIn("Cookie", follow.headers)
        with self.assertRaises(PermissionError):
            redirect.redirect_request(
                request, None, 302, "", {}, "http://127.0.0.1:8888/"
            )

    def test_no_pillow_math(self):
        # Track direct use of the affected Pillow API until a patched pin is available.
        for path in [*BASE.glob("*.py"), *(BASE / "qwen4-stack").glob("*.py")]:
            for n in ast.walk(ast.parse(path.read_bytes())):
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    names = [a.name for a in n.names] + [getattr(n, "module", "") or ""]
                    self.assertTrue(
                        all(
                            v.split(".")[-1] not in {"ImageMath", "_imagingmath"}
                            for v in names
                        ),
                        path.name,
                    )
                if isinstance(n, ast.Attribute):
                    self.assertNotIn(n.attr, {"ImageMath", "_imagingmath"}, path.name)
