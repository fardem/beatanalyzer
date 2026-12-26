"""Starting the server while something already listens on its port (start.bat run twice)."""

import contextlib
import io
import os
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class ServerStartTests(unittest.TestCase):
    def setUp(self):
        self.httpd = server.LocalServer(("127.0.0.1", 0), server.BeatThisRequestHandler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def start(self, port, *args):
        """server.main() on this port: (exit code, output, opened addresses)"""
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"PORT": str(port)}), mock.patch.object(sys, "argv", ["server.py", *args]), \
                mock.patch.object(server.webbrowser, "open") as opened, contextlib.redirect_stdout(out), \
                self.assertRaises(SystemExit) as end:
            server.main()
        return end.exception.code, out.getvalue(), [c.args[0] for c in opened.call_args_list]

    def other_program(self, answer):
        """A port where every request gets these bytes; b"": it never answers."""
        sock = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(sock.close)
        waiting = []

        def serve():
            while True:
                try:
                    conn, _ = sock.accept()
                except OSError:
                    return
                if not answer:
                    waiting.append(conn)
                    continue
                conn.recv(4096)
                conn.sendall(answer)
                conn.close()
        threading.Thread(target=serve, daemon=True).start()
        return sock.getsockname()[1]

    def test_two_servers_never_share_a_port(self):
        self.assertEqual(server.LocalServer.allow_reuse_address, os.name != "nt")   # Windows: it would allow just that
        with self.assertRaises(OSError):
            server.LocalServer(self.httpd.server_address, server.BeatThisRequestHandler)

    def test_second_start_opens_the_running_app(self):
        port = self.httpd.server_port
        code, text, opened = self.start(port, "--open-browser")
        self.assertEqual((code, opened), (0, [f"http://localhost:{port}"]))
        self.assertIn("already running", text)
        self.assertEqual(self.start(port)[2], [])   # without --open-browser only the text

    def test_an_old_version_must_be_closed_first(self):
        body = b'{"beat_this_installed": true, "version": "0.6.1"}'
        code, text, opened = self.start(self.other_program(b"HTTP/1.0 200 OK\r\n\r\n" + body), "--open-browser")
        self.assertEqual((code, opened), (2, []))
        self.assertIn("BeatAnalyzer 0.6.1 is still running", text)

    def test_another_program_on_the_port(self):
        with mock.patch.object(server, "HEALTH_TIMEOUT", 0.3):
            for answer in (b"", b"HTTP/1.0 200 OK\r\n\r\n[1]", b"HTTP/1.0 404 Not Found\r\n\r\n", b"SSH-2.0\r\n"):
                code, text, opened = self.start(self.other_program(answer), "--open-browser")
                self.assertEqual((code, opened), (2, []), answer)
                self.assertIn("Another program uses port", text)


if __name__ == "__main__":
    unittest.main()
