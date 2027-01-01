"""Security of the local server: requests from other websites, upload names, temp files, size limit."""

import io
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr, redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402


class TestRequestAllowed(unittest.TestCase):
    def test_same_origin_localhost(self):
        self.assertTrue(server.request_allowed("http://localhost:8000", "localhost:8000"))
        self.assertTrue(server.request_allowed("http://127.0.0.1:8000", "127.0.0.1:8000"))
        self.assertTrue(server.request_allowed("http://[::1]:8000", "[::1]:8000"))

    def test_no_origin_is_a_local_tool(self):          # curl, command line, same-origin GET
        self.assertTrue(server.request_allowed(None, "localhost:8000"))
        self.assertTrue(server.request_allowed("", "127.0.0.1:8000"))

    def test_foreign_website_refused(self):
        self.assertFalse(server.request_allowed("https://evil.example", "localhost:8000"))
        self.assertFalse(server.request_allowed("http://localhost:3000", "localhost:8000"))
        self.assertFalse(server.request_allowed("null", "localhost:8000"))

    def test_dns_rebinding_refused(self):              # the Host must be a loopback name
        self.assertFalse(server.request_allowed(None, "evil.example:8000"))
        self.assertFalse(server.request_allowed("http://evil.example:8000", "evil.example:8000"))
        self.assertFalse(server.request_allowed(None, None))


class TestUploadNames(unittest.TestCase):
    def test_display_name_keeps_unicode_and_spaces(self):
        self.assertEqual(server.display_name("Küçük Sevgilim (Remix).mp3"), "Küçük Sevgilim (Remix).mp3")

    def test_display_name_drops_path_parts(self):
        self.assertEqual(server.display_name("..\\..\\Startup\\evil.bat"), "evil.bat")
        self.assertEqual(server.display_name("../../etc/x.wav"), "x.wav")
        self.assertEqual(server.display_name(""), "audio")
        self.assertEqual(server.display_name("a\x00b\n.wav"), "ab.wav")

    def test_temp_path_stays_in_temp_dir_and_is_unique(self):
        a = server.temp_upload_path("..\\..\\evil.bat")
        b = server.temp_upload_path("song.MP3")
        c = server.temp_upload_path("song.mp3")
        try:
            for p in (a, b, c):
                self.assertEqual(os.path.dirname(os.path.abspath(p)), os.path.abspath(server.TEMP_DIR))
            self.assertTrue(b.endswith(".mp3"))
            self.assertNotEqual(b, c)
            self.assertFalse(server.temp_upload_path("x.weird-ext!").endswith("!"))
        finally:
            for p in (a, b, c):
                if os.path.exists(p):
                    os.remove(p)


class TestAnalyzeEndpoint(unittest.TestCase):
    def setUp(self):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.BeatThisRequestHandler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def post(self, filename, origin=None, length=None, path="/api/analyze", content=b"RIFFdata"):
        boundary = "XyZ"
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"audio\"; filename=\"{filename}\"\r\n"
                f"Content-Type: audio/wav\r\n\r\n").encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode()
        headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
        if origin:
            headers["Origin"] = origin
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=body, method="POST", headers=headers)
        if length is not None:
            req.add_unredirected_header("Content-Length", str(length))
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"{}")

    def test_cancelled_in_the_browser_is_one_line_in_the_window(self):
        body = b'--X\r\nContent-Disposition: form-data; filename="a.wav"\r\n\r\nRIFF\r\n--X--\r\n'
        handler = object.__new__(server.BeatThisRequestHandler)
        handler.path, handler.requestline, handler.request_version = "/api/analyze", "POST /api/analyze", "HTTP/1.1"
        handler.client_address = ("127.0.0.1", 1)
        handler.headers = {"Content-Type": "multipart/form-data; boundary=X", "Content-Length": str(len(body))}
        handler.rfile, handler.wfile = io.BytesIO(body), mock.Mock()
        handler.wfile.write.side_effect = BrokenPipeError   # nobody is there any more when the answer is written
        out = io.StringIO()
        with mock.patch.object(server, "analyze_audio_file", return_value={"globalBpm": 120}), \
                redirect_stdout(out), redirect_stderr(out):
            handler.handle_analyze()
        self.assertIn("Cancelled in the browser: a.wav", out.getvalue())
        self.assertNotIn("Traceback", out.getvalue())

    def test_song_name_unchanged(self):
        seen = {}

        def fake(path, name, **kw):
            seen["path"] = path
            return {"metadata": {"fileName": name}, "globalBpm": 120}

        with mock.patch.object(server, "analyze_audio_file", fake, create=True):
            status, data = self.post("Küçük Sevgilim (Remix).wav", origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual(status, 200)
        self.assertEqual(data["metadata"]["fileName"], "Küçük Sevgilim (Remix).wav")
        self.assertEqual(os.path.dirname(seen["path"]), os.path.abspath(server.TEMP_DIR))

    def test_other_website_refused(self):
        for path in ("/api/analyze", "/api/update/apply", "/api/resolve/install", "/api/settings"):
            status, _ = self.post("a.wav", origin="https://evil.example", path=path)
            self.assertEqual(status, 403, path)

    def test_update_answers(self):
        done = {"updated": True, "version": "9.9.9", "message": "m", "copied": ["x"]}
        for result, answer in ((done, (200, {"updated": True, "version": "9.9.9", "message": "m"})),
                               (server.updater.UpdateError("pip", "packages"), (409, {"error": "pip", "code": "packages"})),
                               (server.updater.UpdateError("GitHub"), (409, {"error": "GitHub", "code": ""}))):
            with mock.patch.object(server.updater, "update", side_effect=[result]):
                self.assertEqual(self.post("", origin=f"http://127.0.0.1:{self.port}", path="/api/update/apply"), answer)

    def test_packages_that_failed_are_known_after_reloading_the_page(self):
        self.addCleanup(setattr, server, "PACKAGES_FAILED", False)
        done, failed, busy = {"updated": True, "version": "9", "message": "m"}, *(server.updater.UpdateError("e", c) for c in ("packages", "busy"))
        for result, known in ((failed, True), (busy, True), (done, False)):   # until an update works
            with mock.patch.object(server.updater, "update", side_effect=[result]), \
                    mock.patch.object(server.updater, "check", return_value={"current": "8", "zip": "z"}):
                self.post("", origin=f"http://127.0.0.1:{self.port}", path="/api/update/apply")
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/update/check", timeout=10) as resp:
                    self.assertEqual(json.loads(resp.read()), {"current": "8", "packagesFailed": known})

    def test_a_running_update_is_known_after_reloading_the_page(self):
        # without asking GitHub: the page asks again every few seconds
        with mock.patch.object(server.updater, "busy", True), \
                mock.patch.object(server.updater, "check", side_effect=AssertionError), \
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/update/check", timeout=10) as resp:
            self.assertEqual(json.loads(resp.read()), {"current": server.APP_VERSION, "latest": None, "available": False, "busy": True})

    def test_too_large_refused(self):
        with mock.patch.object(server, "MAX_UPLOAD_BYTES", 10):
            status, data = self.post("a.wav", origin=f"http://127.0.0.1:{self.port}")
        self.assertEqual(status, 413)
        self.assertIn("larger", data.get("error", ""))

    def test_refusal_reaches_the_browser_while_it_still_sends(self):
        # closing with unread data resets the connection: the answer was lost, on Windows even for small requests
        big = bytes(8 << 20)
        with mock.patch.object(server, "MAX_UPLOAD_BYTES", 10):
            status, data = self.post("a.wav", origin=f"http://127.0.0.1:{self.port}", content=big)
        self.assertEqual(status, 413)
        self.assertIn("larger", data.get("error", ""))
        self.assertEqual(self.post("a.wav", origin="https://evil.example", content=big)[0], 403)


if __name__ == "__main__":
    unittest.main()


class TestStaticAndFallback(unittest.TestCase):
    """GET side: files only from dist/, a foreign Host is refused, a short note when the web app is not built."""

    def setUp(self):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.BeatThisRequestHandler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.port = self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def raw_get(self, path, host=None):
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest("GET", path, skip_host=True)
        conn.putheader("Host", host or f"127.0.0.1:{self.port}")
        conn.endheaders()
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, body

    def test_no_file_outside_dist(self):
        status, body = self.raw_get("/../backend/server.py")
        self.assertNotIn(b"BeatThisRequestHandler", body)
        status, body = self.raw_get("/%2e%2e/VERSION")
        self.assertNotEqual(body.strip(), (Path(server.PROJECT_ROOT) / "VERSION").read_bytes().strip())

    def test_network_path_is_never_opened(self):
        # Windows: joined with dist/, "\\\\host\\share" stays a network path. Opening it sends the login name and hash
        # to that host, and any website could ask for it (an <img> has no Origin).
        with mock.patch.object(server.os.path, "realpath", side_effect=AssertionError("opened")):
            for path in ("/%5c%5chost%5cshare%5cx.png", "/%5C%5Chost/x", "/C:/Windows/win.ini", "/a%00b"):
                self.assertEqual(self.raw_get(path)[0], 404, path)

    def test_foreign_host_refused_on_get(self):
        status, _ = self.raw_get("/api/settings", host="evil.example:8000")
        self.assertEqual(status, 403)

    def test_short_note_without_built_web_app(self):
        with mock.patch.object(server, "DIST_DIR", "/nonexistent-dist"):
            status, body = self.raw_get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"npm run build", body)
        self.assertLess(len(body), 3000)
