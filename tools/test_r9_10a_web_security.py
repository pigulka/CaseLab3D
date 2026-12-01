"""R9.10A: bezpieczeństwo lokalnego serwera WWW.

Chroni przed: odczytem plików spoza ``web``/``runtime``/``output`` (path
traversal), żądaniami z obcych stron (CSRF) i DNS rebinding (obcy ``Host``).
Sprawdza też pliki z polskimi znakami w nazwie (F3).
"""
from __future__ import annotations

import http.client
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import caselab_web_server as web  # noqa: E402
from _pytest_server_helpers import start_server_thread, stop_server_thread  # noqa: E402


class WebSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.output = self.root / "output"
        self.projects = self.root / "projects"
        self.runtime = self.root / "runtime"
        for folder in (self.output, self.projects, self.runtime):
            folder.mkdir()
        # Sekret POZA katalogami serwowanymi.
        (self.root / "secret.txt").write_text("TAJNE", encoding="utf-8")
        self.patcher = patch.multiple(web, OUTPUT=self.output, PROJECTS=self.projects, RUNTIME=self.runtime)
        self.patcher.start()
        self.server = web.create_local_server(0)
        self.port = self.server.server_address[1]
        self.thread = start_server_thread(self.server)

    def tearDown(self):
        stop_server_thread(self.server, self.thread)
        self.server.server_close()
        self.patcher.stop()
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            # skip_host pozwala ustawić dowolny Host; ścieżka idzie bez normalizacji.
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            merged = {"Host": f"127.0.0.1:{self.port}"}
            merged.update(headers or {})
            data = body.encode("utf-8") if isinstance(body, str) else body
            if data is not None:
                merged.setdefault("Content-Length", str(len(data)))
            for key, value in merged.items():
                conn.putheader(key, value)
            conn.endheaders()
            if data is not None:
                conn.send(data)
            response = conn.getresponse()
            return response.status, response.read(), dict(response.getheaders())
        finally:
            conn.close()

    # --- S1: path traversal -------------------------------------------------
    def test_static_traversal_is_blocked(self):
        for path in (
            "/../secret.txt",
            "/../../../../etc/hostname",
            "/%2e%2e/secret.txt",
            "/runtime/../../secret.txt",
            "/runtime/%2e%2e/%2e%2e/secret.txt",
            "/C:/Windows/win.ini",
            "/..%5csecret.txt",
        ):
            status, body, _ = self.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"TAJNE", body, path)

    def test_static_files_still_served(self):
        status, body, _ = self.request("GET", "/index.html")
        self.assertEqual(status, 200)
        self.assertIn(b"<html", body.lower())
        (self.runtime / "mini3d_exact.json").write_text('{"ok": true}', encoding="utf-8")
        status, body, _ = self.request("GET", "/runtime/mini3d_exact.json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True})

    def test_downloads_traversal_is_blocked(self):
        for path in ("/downloads/../secret.txt", "/downloads/%2e%2e/secret.txt", "/downloads/", "/downloads/C:/x.txt"):
            status, body, _ = self.request("GET", path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"TAJNE", body, path)

    # --- F3: polskie znaki i spacje -----------------------------------------
    def test_download_with_polish_name_and_space(self):
        name = "Obudowa łódź v2.scad"
        (self.output / name).write_text("cube(1);", encoding="utf-8")
        from urllib.parse import quote
        status, body, headers = self.request("GET", "/downloads/" + quote(name))
        self.assertEqual(status, 200)
        self.assertEqual(body, b"cube(1);")
        disposition = headers.get("Content-Disposition", "")
        self.assertIn("filename*=UTF-8''" + quote(name, safe=""), disposition)
        disposition.encode("latin-1")  # nagłówek musi dać się zakodować

    def test_open_project_with_polish_name(self):
        from urllib.parse import quote
        name = "Obudowa_łódź.caselab.json"
        (self.projects / name).write_text(json.dumps({"name": "Obudowa łódź"}), encoding="utf-8")
        status, body, _ = self.request("GET", "/api/project/" + quote(name))
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["name"], "Obudowa łódź")
        status, _, _ = self.request("GET", "/api/project/" + quote("../secret.txt"))
        self.assertEqual(status, 400)

    # --- S3: DNS rebinding --------------------------------------------------
    def test_foreign_host_is_rejected(self):
        for host in ("attacker.example", f"attacker.example:{self.port}", "127.0.0.1.nip.io"):
            status, _, _ = self.request("GET", "/api/default-project", headers={"Host": host})
            self.assertEqual(status, 403, host)

    def test_local_hosts_are_accepted(self):
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}", f"LOCALHOST:{self.port}"):
            status, _, _ = self.request("GET", "/api/default-project", headers={"Host": host})
            self.assertEqual(status, 200, host)

    # --- S2: CSRF -----------------------------------------------------------
    def test_cross_site_post_is_rejected(self):
        body = json.dumps({"key": "Left"})
        status, _, _ = self.request(
            "POST", "/api/desktop/arrow", body,
            headers={"Content-Type": "application/json", "Origin": "http://evil.example"},
        )
        self.assertEqual(status, 403)
        status, _, _ = self.request(
            "POST", "/api/desktop/arrow", body,
            headers={"Content-Type": "application/json", "Origin": "null"},
        )
        self.assertEqual(status, 403)
        self.assertFalse((self.runtime / "desktop_arrow_command.json").exists())

    def test_simple_form_post_is_rejected(self):
        status, _, _ = self.request(
            "POST", "/api/desktop/arrow", json.dumps({"key": "Left"}),
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)
        self.assertFalse((self.runtime / "desktop_arrow_command.json").exists())

    def test_same_origin_json_post_is_accepted(self):
        status, body, _ = self.request(
            "POST", "/api/desktop/arrow", json.dumps({"key": "Left"}),
            headers={"Content-Type": "application/json; charset=utf-8",
                     "Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(status, 200, body)
        self.assertTrue((self.runtime / "desktop_arrow_command.json").is_file())


if __name__ == "__main__":
    unittest.main()
